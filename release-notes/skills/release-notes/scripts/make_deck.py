#!/usr/bin/env python3
"""릴리즈 노트 덱(.pptx)을 자료 파일에서 통째로 다시 만든다. 파이썬 표준 라이브러리만 쓴다.

자료 파일(releases.json)이 정본이고, 덱은 매번 새로 만드는 판이다.
표지 한 장 + 수정마다 한 장. 새 배포가 위, 한 배포 안에서는 자료 파일에 적힌 차례(사용자에게 큰 것부터)대로.

  python3 make_deck.py release-notes/releases.json --check
      자료만 확인한다.
  python3 make_deck.py release-notes/releases.json --out release-notes/release-notes.pptx
      덱을 만든다. 만든 뒤 zip과 XML 부품이 모두 읽히는지 스스로 확인한다.

자료 파일 꼴:
  {"title": "릴리즈 노트", "app": "책갈피",
   "releases": [
     {"version": "1.3", "build": "15", "date": "2026-04-02",
      "changes": [
        {"title": "연속 독서일", "date": "2026-03-28",
         "why": "...", "what": "...", "how": "...",
         "images": ["img/1.3-15-streak-1.png"]}]}]}
  배포 목록만 있는 JSON 배열도 받는다. 그림(PNG·JPEG) 경로는 자료 파일이 있는 폴더 기준.

종료 코드: 0 성공, 2 자료 문제, 4 지난 배포가 바뀜, 5 만든 파일 확인 실패
"""
from __future__ import annotations

import argparse
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

# 한 장 틀. 인치, 16:9 = 13.333 x 7.5. references/layout.md와 같은 값이다.
EMU = 914400
SLIDE_W, SLIDE_H = 12192000, 6858000  # 13.333 x 7.5인치
HEADER = dict(x=0.6, y=0.5, w=7.4, h=0.5, size=16)   # 배포 표시 "1.3 (15) · 2026-04-02"
TITLE = dict(x=0.6, y=0.95, w=7.4, h=0.9, size=30)   # 수정 제목
ROW_TOPS = (2.0, 3.05, 4.1, 5.15)
ROW_H = 1.05
LABEL = dict(x=0.6, w=1.2, size=14, dy=0.05)
VALUE = dict(x=1.8, w=6.2, size=18)
IMAGES = dict(x=8.4, y=0.6, w=4.333, h=6.3, gap=0.2)
MAX_UNITS = 24        # 값 한 줄에 들어가는 한글 글자 수(18pt, 너비 6.2인치)
MAX_TITLE_UNITS = 16  # 제목 한 줄(30pt, 너비 7.4인치)
MAX_IMAGES = 3

LABELS = ("날짜", "왜", "무엇을", "어떻게")
TEXT_FIELDS = (("why", "왜"), ("what", "무엇을"), ("how", "어떻게"))
RELEASE_REQUIRED = ("version", "build", "date")
CHANGE_REQUIRED = ("title", "date", "why", "what", "how")
COLOR_TEXT = "1F2328"
COLOR_MUTED = "6B7280"
IMAGE_EXT = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
XML_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")


# ---------------------------------------------------------------- 자료 읽기·확인

def units(text: str) -> float:
    """한 줄 길이를 한글 글자 수로 어림한다. 넓은 글자(한글·한자)는 1, 나머지(영문·숫자·빈칸)는 0.55."""
    return sum(1.0 if unicodedata.east_asian_width(c) in ("W", "F") else 0.55 for c in text)


def s(value) -> str:
    return str(value if value is not None else "").strip()


def key(r: dict) -> str:
    return f"{s(r.get('version'))} ({s(r.get('build'))})"


def parse(text: str) -> tuple[dict, list]:
    raw = json.loads(text)
    if isinstance(raw, list):
        return {}, raw
    if isinstance(raw, dict) and isinstance(raw.get("releases"), list):
        return raw, raw["releases"]
    raise ValueError('자료 파일은 배포 목록(배열)이거나 {"releases": [...]} 꼴이어야 합니다.')


def image_path(base: Path, img: str) -> Path:
    p = Path(img)
    return p if p.is_absolute() else base / p


def image_size(path: Path) -> tuple[int, int]:
    """PNG·JPEG 머리에서 (가로, 세로) 화소를 읽는다."""
    with open(path, "rb") as f:
        head = f.read(26)
        if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
            return struct.unpack(">II", head[16:24])
        if head[:2] != b"\xff\xd8":
            raise ValueError("PNG도 JPEG도 아닙니다")
        f.seek(2)
        while True:
            b = f.read(1)
            while b and b != b"\xff":
                b = f.read(1)
            while b == b"\xff":
                b = f.read(1)
            if not b:
                break
            marker = b[0]
            if marker in (0x01, *range(0xD0, 0xDA)):
                continue  # 길이 없는 표지
            seg = f.read(2)
            if len(seg) < 2:
                break
            length = struct.unpack(">H", seg)[0]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                data = f.read(5)
                h, w = struct.unpack(">HH", data[1:5])
                return w, h
            f.seek(length - 2, 1)
    raise ValueError("JPEG 크기를 찾지 못했습니다")


def validate(releases: list, base: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not releases:
        errors.append("배포가 하나도 없습니다.")
    seen: set[str] = set()
    prev_date = None
    for i, r in enumerate(releases):
        if not isinstance(r, dict):
            errors.append(f"{i + 1}번째 배포: 객체가 아닙니다.")
            continue
        missing = [k for k in RELEASE_REQUIRED if not s(r.get(k))]
        if missing:
            errors.append(f"{i + 1}번째 배포: 빈 칸 {', '.join(missing)}")
            continue
        name = key(r)
        if name in seen:
            errors.append(f"{name}: 같은 버전·빌드가 두 번 있습니다.")
        seen.add(name)

        rdate = s(r["date"])
        if not DATE_RE.match(rdate):
            errors.append(f"{name}: 배포일은 YYYY-MM-DD 꼴이어야 합니다({rdate}).")
            rdate = None
        else:
            if prev_date and rdate > prev_date:
                errors.append(f"{name}: 새 배포가 위에 와야 합니다({rdate}가 윗줄 {prev_date}보다 늦음).")
            prev_date = rdate

        changes = r.get("changes")
        if not isinstance(changes, list) or not changes:
            errors.append(f"{name}: 수정(changes)이 하나도 없습니다.")
            continue
        titles: set[str] = set()
        for j, c in enumerate(changes):
            if not isinstance(c, dict):
                errors.append(f"{name} {j + 1}번째 수정: 객체가 아닙니다.")
                continue
            missing = [k for k in CHANGE_REQUIRED if not s(c.get(k))]
            if missing:
                errors.append(f"{name} {j + 1}번째 수정: 빈 칸 {', '.join(missing)}")
                continue
            title = s(c["title"])
            where = f"{name} '{title}'"
            if title in titles:
                errors.append(f"{where}: 한 배포 안에 같은 제목이 두 번 있습니다.")
            titles.add(title)
            if units(title) > MAX_TITLE_UNITS:
                errors.append(f"{where}: 제목이 {units(title):.1f}자로 한 줄({MAX_TITLE_UNITS}자)을 넘습니다.")

            cdate = s(c["date"])
            if not DATE_RE.match(cdate):
                errors.append(f"{where}: 날짜는 YYYY-MM-DD 꼴이어야 합니다({cdate}).")
            elif rdate and cdate > rdate:
                errors.append(f"{where}: 수정 날짜 {cdate}가 배포일 {rdate}보다 늦습니다.")

            for field, label in TEXT_FIELDS:
                text = s(c[field])
                if "\n" in text:
                    errors.append(f"{where} {label}: 한 줄이어야 합니다(줄바꿈이 있음).")
                n = units(text)
                if n > MAX_UNITS:
                    errors.append(f'{where} {label}: {n:.1f}자로 한 줄({MAX_UNITS}자)을 넘습니다 — "{text}"')

            images = c.get("images", [])
            if not isinstance(images, list):
                errors.append(f"{where}: images는 배열이어야 합니다.")
                continue
            if not images:
                warnings.append(f"{where}: 그림이 없습니다(1~3장 권장).")
            if len(images) > MAX_IMAGES:
                errors.append(f"{where}: 그림은 {MAX_IMAGES}장까지입니다({len(images)}장).")
            for img in images:
                p = image_path(base, s(img))
                if p.suffix.lower() not in IMAGE_EXT:
                    errors.append(f"{where}: PNG·JPEG만 넣을 수 있습니다 — {img}")
                elif not p.is_file():
                    errors.append(f"{where}: 그림이 없습니다 — {img}")
                else:
                    try:
                        image_size(p)
                    except (OSError, ValueError, struct.error) as e:
                        errors.append(f"{where}: 그림 크기를 읽지 못했습니다({e}) — {img}")
    return errors, warnings


def snapshot(releases: list) -> dict:
    """배포 열쇠 → {"date", "changes": [(제목, (날짜, 왜, 무엇을, 어떻게, 그림들)), ...]}"""
    out = {}
    for r in releases:
        if not isinstance(r, dict):
            continue
        changes = []
        for c in r.get("changes") or []:
            if isinstance(c, dict):
                fields = (s(c.get("date")), s(c.get("why")), s(c.get("what")), s(c.get("how")),
                          tuple(s(x) for x in c.get("images") or []))
                changes.append((s(c.get("title")), fields))
        out[key(r)] = {"date": s(r.get("date")), "changes": changes}
    return out


def changed_past_entries(data: Path, releases: list) -> list[str] | None:
    """git의 마지막 커밋(HEAD)에 있던 배포가 바뀌었는지 본다. git으로 볼 수 없으면 None."""
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=data.resolve().parent,
                             capture_output=True, text=True, check=True).stdout.strip()
        rel = os.path.relpath(data.resolve(), Path(top).resolve())
        old = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=top, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    if old.returncode != 0:
        return None  # 아직 커밋한 적 없는 자료 파일
    try:
        _, old_releases = parse(old.stdout)
    except ValueError:
        return None

    old_releases_all, releases_all = old_releases, releases  # 맨 위를 빼기 전 전체(이름 바뀜 안내에 씀)
    # 맨 위(가장 새) 배포는 "지금 배포"라 출시 전후로 고칠 수 있다(빌드 번호·배포일을 채우고 그림을 더하는 등).
    # 그 위에 새 배포가 올라오는 순간부터 지난 배포가 되어 고정된다. 맨 위는 버전으로 알아본다.
    def ver(r) -> str:
        return s(r.get("version")) if isinstance(r, dict) else ""
    # 같은 버전의 새 빌드가 위에 올라와 옛 맨 위가 아래로 밀렸으면(그 열쇠가 아래에 그대로 있으면) 건너뛰지 않는다.
    pushed_down = old_releases and key(old_releases[0]) in {key(r) for r in releases[1:] if isinstance(r, dict)}
    if (old_releases and releases and ver(old_releases[0]) and ver(old_releases[0]) == ver(releases[0])
            and not pushed_down):
        old_releases, releases = old_releases[1:], releases[1:]

    before, now = snapshot(old_releases), snapshot(releases)
    changes: list[str] = []
    for name, o in before.items():
        n = now.get(name)
        if n is None:
            renamed_top = (old_releases_all and releases_all and key(old_releases_all[0]) == name
                           and key(releases_all[0]) not in before)
            if renamed_top:
                changes.append(f"맨 위 배포 이름이 {name} → {key(releases_all[0])}로 바뀜. 새 배포를 더하려던 거라면 "
                               f"{name}은 그대로 두고 그 위에 새 배포를 따로 더하세요. 이름만 고치려던 거라면 --allow-edit로 다시 돌리세요.")
            else:
                changes.append(f"{name}: 지난 배포가 자료 파일에서 없어졌습니다(지난 기록은 지우지 않습니다).")
            continue
        if o["date"] != n["date"]:
            changes.append(f"{name}: 배포일이 바뀜")
        old_map, new_map = dict(o["changes"]), dict(n["changes"])
        for title, fields in old_map.items():
            if title not in new_map:
                changes.append(f"{name} '{title}': 수정이 없어졌거나 제목이 바뀜")
            elif new_map[title] != fields:
                changes.append(f"{name} '{title}': 내용이 바뀜")
        for title in new_map.keys() - old_map.keys():
            changes.append(f"{name} '{title}': 지난 배포에 수정이 더해짐")
        if set(old_map) == set(new_map) and [t for t, _ in o["changes"]] != [t for t, _ in n["changes"]]:
            changes.append(f"{name}: 수정 차례가 바뀜")
    return changes


# ---------------------------------------------------------------- .pptx 쓰기(OOXML)

NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CT = "application/vnd.openxmlformats-officedocument"
GROUP = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
         '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
         '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')


def emu(inches: float) -> int:
    return int(round(inches * EMU))


def xml_text(text: str) -> str:
    return escape(XML_BAD.sub("", text))


def xml_attr(text: str) -> str:
    return escape(XML_BAD.sub("", text), {'"': "&quot;"})


def rels(items: list[tuple[str, str, str]]) -> str:
    body = "".join(f'<Relationship Id="{rid}" Type="{REL}/{kind}" Target="{xml_attr(target)}"/>'
                   for rid, kind, target in items)
    return f'{DECL}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{body}</Relationships>'


def text_shape(sid: int, name: str, x: float, y: float, w: float, h: float,
               text: str, size: int, bold: bool = False, color: str = COLOR_TEXT) -> str:
    b = ' b="1"' if bold else ""
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{xml_attr(name)}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square" lIns="91440" tIns="45720" rIns="91440" bIns="45720" anchor="t">'
            f'<a:noAutofit/></a:bodyPr><a:lstStyle/>'
            f'<a:p><a:r><a:rPr lang="ko-KR" altLang="en-US" sz="{size * 100}"{b} dirty="0">'
            f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:rPr>'
            f'<a:t>{xml_text(text)}</a:t></a:r></a:p></p:txBody></p:sp>')


def pic_shape(sid: int, name: str, rid: str, x: int, y: int, w: int, h: int) -> str:
    return (f'<p:pic><p:nvPicPr><p:cNvPr id="{sid}" name="{xml_attr(name)}"/>'
            f'<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
            f'<p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
            f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')


def slide_xml(shapes: list[str]) -> str:
    return (f'{DECL}<p:sld {NS}><p:cSld><p:spTree>{GROUP}{"".join(shapes)}</p:spTree></p:cSld>'
            f'<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')


def place_images(sizes: list[tuple[int, int]]) -> list[tuple[int, int, int, int]]:
    """그림들을 같은 높이로 맞춰 그림 칸 안에 나란히 놓는다. 비율은 지킨다. (x, y, w, h) EMU."""
    if not sizes:
        return []
    gap = IMAGES["gap"] * (len(sizes) - 1)
    ratios = [w / h for w, h in sizes]
    height = min(IMAGES["h"], (IMAGES["w"] - gap) / sum(ratios))
    widths = [height * r for r in ratios]
    row_w = sum(widths) + gap
    x = IMAGES["x"] + (IMAGES["w"] - row_w) / 2
    y = IMAGES["y"] + (IMAGES["h"] - height) / 2
    out = []
    for w in widths:
        out.append((emu(x), emu(y), emu(w), emu(height)))
        x += w + IMAGES["gap"]
    return out


THEME = (
    f'{DECL}<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="release-notes">'
    '<a:themeElements><a:clrScheme name="release-notes">'
    '<a:dk1><a:srgbClr val="1F2328"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>'
    '<a:dk2><a:srgbClr val="374151"/></a:dk2><a:lt2><a:srgbClr val="F3F4F6"/></a:lt2>'
    '<a:accent1><a:srgbClr val="2563EB"/></a:accent1><a:accent2><a:srgbClr val="16A34A"/></a:accent2>'
    '<a:accent3><a:srgbClr val="D97706"/></a:accent3><a:accent4><a:srgbClr val="DC2626"/></a:accent4>'
    '<a:accent5><a:srgbClr val="7C3AED"/></a:accent5><a:accent6><a:srgbClr val="0891B2"/></a:accent6>'
    '<a:hlink><a:srgbClr val="2563EB"/></a:hlink><a:folHlink><a:srgbClr val="7C3AED"/></a:folHlink>'
    '</a:clrScheme><a:fontScheme name="release-notes">'
    '<a:majorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>'
    '<a:minorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont>'
    '</a:fontScheme><a:fmtScheme name="release-notes"><a:fillStyleLst>'
    + '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>' * 3 +
    '</a:fillStyleLst><a:lnStyleLst>'
    + "".join(f'<a:ln w="{w}"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>' for w in (6350, 12700, 19050)) +
    '</a:lnStyleLst><a:effectStyleLst>'
    + '<a:effectStyle><a:effectLst/></a:effectStyle>' * 3 +
    '</a:effectStyleLst><a:bgFillStyleLst>'
    + '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>' * 3 +
    '</a:bgFillStyleLst></a:fmtScheme></a:themeElements><a:objectDefaults/><a:extraClrSchemeLst/></a:theme>'
)


def _level_style(size: int, major: bool) -> str:
    kind = "mj" if major else "mn"
    return (f'<a:lvl1pPr><a:defRPr sz="{size}" kern="1200"><a:solidFill><a:schemeClr val="tx1"/></a:solidFill>'
            f'<a:latin typeface="+{kind}-lt"/><a:ea typeface="+{kind}-ea"/><a:cs typeface="+{kind}-cs"/>'
            f'</a:defRPr></a:lvl1pPr>')


MASTER = (
    f'{DECL}<p:sldMaster {NS}><p:cSld><p:bg><p:bgPr><a:solidFill><a:schemeClr val="bg1"/></a:solidFill>'
    f'<a:effectLst/></p:bgPr></p:bg><p:spTree>{GROUP}</p:spTree></p:cSld>'
    '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" '
    'accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
    '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
    f'<p:txStyles><p:titleStyle>{_level_style(4400, True)}</p:titleStyle>'
    f'<p:bodyStyle>{_level_style(1800, False)}</p:bodyStyle>'
    f'<p:otherStyle>{_level_style(1800, False)}</p:otherStyle></p:txStyles></p:sldMaster>'
)

LAYOUT = (
    f'{DECL}<p:sldLayout {NS} type="blank" preserve="1"><p:cSld name="Blank"><p:spTree>{GROUP}</p:spTree></p:cSld>'
    '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
)


def build(meta: dict, releases: list, base: Path, out: Path) -> int:
    total = sum(len(r["changes"]) for r in releases)
    latest = releases[0]
    slides: list[tuple[str, list[tuple[str, str]]]] = []  # (slide xml, [(rId, media 이름)])
    media: dict[str, tuple[str, Path]] = {}               # 그림 경로 → (media 이름, 경로)

    # 표지
    cover = [
        text_shape(2, "cover-title", 0.8, 2.3, 11.7, 1.2, s(meta.get("title")) or "릴리즈 노트", 44, bold=True),
        text_shape(4, "cover-last", 0.8, 4.4, 11.7, 0.6, f"마지막 배포: {key(latest)} · {s(latest['date'])}", 20),
        text_shape(5, "cover-count", 0.8, 5.0, 11.7, 0.6, f"배포 {len(releases)}건 · 수정 {total}건", 16,
                   color=COLOR_MUTED),
    ]
    if s(meta.get("app")):
        cover.insert(1, text_shape(3, "cover-app", 0.8, 3.5, 11.7, 0.7, s(meta["app"]), 24, color=COLOR_MUTED))
    slides.append((slide_xml(cover), []))

    # 수정마다 한 장
    for r in releases:
        marker = f"{key(r)} · {s(r['date'])}"
        for c in r["changes"]:
            shapes = [
                text_shape(2, "release-marker", HEADER["x"], HEADER["y"], HEADER["w"], HEADER["h"], marker,
                           HEADER["size"], color=COLOR_MUTED),
                text_shape(3, "change-title", TITLE["x"], TITLE["y"], TITLE["w"], TITLE["h"], s(c["title"]),
                           TITLE["size"], bold=True),
            ]
            sid = 4
            values = (s(c["date"]), s(c["why"]), s(c["what"]), s(c["how"]))
            for label, value, top in zip(LABELS, values, ROW_TOPS):
                shapes.append(text_shape(sid, f"label-{label}", LABEL["x"], top + LABEL["dy"], LABEL["w"], ROW_H,
                                         label, LABEL["size"], bold=True, color=COLOR_MUTED))
                shapes.append(text_shape(sid + 1, f"value-{label}", VALUE["x"], top, VALUE["w"], ROW_H, value,
                                         VALUE["size"]))
                sid += 2
            paths = [image_path(base, s(img)) for img in c.get("images") or []]
            boxes = place_images([image_size(p) for p in paths])
            slide_media = []
            for i, (p, (x, y, w, h)) in enumerate(zip(paths, boxes)):
                k = str(p.resolve())
                if k not in media:
                    media[k] = (f"image{len(media) + 1}.{IMAGE_EXT[p.suffix.lower()]}", p)
                rid = f"rId{i + 2}"
                slide_media.append((rid, media[k][0]))
                shapes.append(pic_shape(sid, f"change-image-{i + 1}", rid, x, y, w, h))
                sid += 1
            slides.append((slide_xml(shapes), slide_media))

    n = len(slides)
    stamp = f"{s(latest['date'])}T00:00:00Z"
    title = s(meta.get("title")) or "릴리즈 노트"
    parts: dict[str, bytes | str] = {}
    parts["[Content_Types].xml"] = (
        f'{DECL}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/><Default Extension="jpeg" ContentType="image/jpeg"/>'
        f'<Override PartName="/ppt/presentation.xml" ContentType="{CT}.presentationml.presentation.main+xml"/>'
        f'<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="{CT}.presentationml.slideMaster+xml"/>'
        f'<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="{CT}.presentationml.slideLayout+xml"/>'
        f'<Override PartName="/ppt/theme/theme1.xml" ContentType="{CT}.theme+xml"/>'
        f'<Override PartName="/ppt/presProps.xml" ContentType="{CT}.presentationml.presProps+xml"/>'
        f'<Override PartName="/ppt/viewProps.xml" ContentType="{CT}.presentationml.viewProps+xml"/>'
        f'<Override PartName="/ppt/tableStyles.xml" ContentType="{CT}.presentationml.tableStyles+xml"/>'
        + "".join(f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="{CT}.presentationml.slide+xml"/>'
                  for i in range(1, n + 1)) +
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        f'<Override PartName="/docProps/app.xml" ContentType="{CT}.extended-properties+xml"/></Types>'
    )
    parts["_rels/.rels"] = (
        f'{DECL}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{REL}/officeDocument" Target="ppt/presentation.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" '
        'Target="docProps/core.xml"/>'
        f'<Relationship Id="rId3" Type="{REL}/extended-properties" Target="docProps/app.xml"/></Relationships>'
    )
    parts["docProps/core.xml"] = (
        f'{DECL}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f'<dc:title>{xml_text(title)}</dc:title><dc:creator>release-notes</dc:creator>'
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{stamp}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{stamp}</dcterms:modified></cp:coreProperties>'
    )
    parts["docProps/app.xml"] = (
        f'{DECL}<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        f'<Application>release-notes make_deck.py</Application><Slides>{n}</Slides></Properties>'
    )
    parts["ppt/presentation.xml"] = (
        f'{DECL}<p:presentation {NS} saveSubsetFonts="1">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>'
        + "".join(f'<p:sldId id="{255 + i}" r:id="rId{i + 5}"/>' for i in range(1, n + 1)) +
        f'</p:sldIdLst><p:sldSz cx="{SLIDE_W}" cy="{SLIDE_H}"/><p:notesSz cx="6858000" cy="9144000"/>'
        '</p:presentation>'
    )
    parts["ppt/_rels/presentation.xml.rels"] = rels(
        [("rId1", "slideMaster", "slideMasters/slideMaster1.xml"), ("rId2", "theme", "theme/theme1.xml"),
         ("rId3", "presProps", "presProps.xml"), ("rId4", "viewProps", "viewProps.xml"),
         ("rId5", "tableStyles", "tableStyles.xml")]
        + [(f"rId{i + 5}", "slide", f"slides/slide{i}.xml") for i in range(1, n + 1)])
    parts["ppt/presProps.xml"] = f"{DECL}<p:presentationPr {NS}/>"
    parts["ppt/viewProps.xml"] = f"{DECL}<p:viewPr {NS}/>"
    parts["ppt/tableStyles.xml"] = (f'{DECL}<a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                                    'def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>')
    parts["ppt/theme/theme1.xml"] = THEME
    parts["ppt/slideMasters/slideMaster1.xml"] = MASTER
    parts["ppt/slideMasters/_rels/slideMaster1.xml.rels"] = rels(
        [("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml"), ("rId2", "theme", "../theme/theme1.xml")])
    parts["ppt/slideLayouts/slideLayout1.xml"] = LAYOUT
    parts["ppt/slideLayouts/_rels/slideLayout1.xml.rels"] = rels(
        [("rId1", "slideMaster", "../slideMasters/slideMaster1.xml")])
    for i, (xml, slide_media) in enumerate(slides, start=1):
        parts[f"ppt/slides/slide{i}.xml"] = xml
        parts[f"ppt/slides/_rels/slide{i}.xml.rels"] = rels(
            [("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml")]
            + [(rid, "image", f"../media/{name}") for rid, name in slide_media])
    for name, path in media.values():
        parts[f"ppt/media/{name}"] = path.read_bytes()

    y, m, d = (int(v) for v in s(latest["date"]).split("-"))
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".pptx", dir=out.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for name, content in parts.items():
                info = zipfile.ZipInfo(name, date_time=(max(y, 1980), m, d, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, content.encode("utf-8") if isinstance(content, str) else content)
        os.replace(tmp, out)
        mask = os.umask(0)
        os.umask(mask)
        os.chmod(out, 0o666 & ~mask)  # mkstemp의 0600 대신 보통 파일 권한으로
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return n


def verify(path: Path, expected_slides: int) -> list[str]:
    """만든 .pptx를 다시 열어 zip과 XML 부품이 모두 읽히는지, 슬라이드 수가 맞는지 본다."""
    problems = []
    with zipfile.ZipFile(path) as z:
        bad = z.testzip()
        if bad:
            problems.append(f"zip 부품이 깨졌습니다: {bad}")
        names = z.namelist()
        for name in names:
            if name.endswith(".xml") or name.endswith(".rels"):
                try:
                    ElementTree.fromstring(z.read(name))
                except ElementTree.ParseError as e:
                    problems.append(f"{name}: XML을 읽지 못했습니다({e})")
        slides = [n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
        if len(slides) != expected_slides:
            problems.append(f"슬라이드가 {len(slides)}장입니다({expected_slides}장이어야 함).")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="릴리즈 노트 덱을 자료 파일에서 통째로 다시 만든다.")
    ap.add_argument("data", type=Path, help="자료 파일(releases.json)")
    ap.add_argument("--out", type=Path, help="만들 .pptx (기본: 자료 파일 옆 release-notes.pptx)")
    ap.add_argument("--check", action="store_true", help="자료만 확인하고 덱은 만들지 않는다")
    ap.add_argument("--allow-edit", action="store_true",
                    help="지난 배포를 고친 것을 허용한다(사용자가 고치라고 했을 때만)")
    args = ap.parse_args(argv)

    data = args.data
    base = data.resolve().parent
    try:
        meta, releases = parse(data.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"자료 파일을 읽지 못했습니다: {e}", file=sys.stderr)
        return 2

    errors, warnings = validate(releases, base)
    for w in warnings:
        print(f"참고: {w}")
    if errors:
        for e in errors:
            print(f"문제: {e}", file=sys.stderr)
        print(f"자료 문제 {len(errors)}건 — 덱을 만들지 않았습니다.", file=sys.stderr)
        return 2

    changes = changed_past_entries(data, releases)
    if changes is None:
        print("참고: git의 마지막 커밋과 비교하지 못했습니다(아직 커밋 전이거나 git 밖).")
    elif changes and not args.allow_edit:
        for c in changes:
            print(f"문제: {c}", file=sys.stderr)
        print("지난 배포는 그때의 기록이라 고치지 않습니다. 사용자가 고치라고 했으면 --allow-edit로 다시 돌리세요.",
              file=sys.stderr)
        return 4
    elif changes:
        for c in changes:
            print(f"참고(허용함): {c}")

    total = sum(len(r["changes"]) for r in releases)
    latest = releases[0]
    print(f"배포 {len(releases)}건 · 수정 {total}건. 맨 앞 배포: {key(latest)} · {s(latest['date'])}")
    for c in latest["changes"]:
        lengths = " ".join(f"{label} {units(s(c[field])):.1f}" for field, label in TEXT_FIELDS)
        print(f"  - {s(c['title'])} ({s(c['date'])}) — {lengths} / 한 줄 {MAX_UNITS}")

    if args.check:
        print("확인만 했습니다(덱은 만들지 않음).")
        return 0

    out = args.out or base / "release-notes.pptx"
    n = build(meta, releases, base, out)
    problems = verify(out, n)
    if problems:
        for p in problems:
            print(f"문제: {p}", file=sys.stderr)
        return 5
    print(f"만듦: {out} — 표지 1장 + 수정 {total}장 = {n}장 (zip·XML 부품 확인 통과)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
