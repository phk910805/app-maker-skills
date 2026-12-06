#!/usr/bin/env python3
"""md 문서의 표를 읽어 시트에 넣을 값(JSON 2차원 배열·CSV·xlsx)으로 바꾼다.

같은 파일이 feature-spec-sheet, event-taxonomy-sheet, crm-sheet, qa-sheet 스킬에 들어 있다.
표준 라이브러리만 쓴다. xlsx를 쓰고 읽을 때만 openpyxl이 필요하다(없으면 알려 주고 멈춘다).

쓰는 법
  문서 안의 표 목록 보기
    python3 mdtable.py 문서.md --list
  머리 행이 "이벤트, 범주"로 시작하는 표를 모두 모아 "이벤트" 탭 값으로(JSON)
    python3 mdtable.py 문서.md --tab "이벤트=이벤트,범주" --json
  여러 탭을 CSV(탭마다 한 파일)나 xlsx로
    python3 mdtable.py 문서.md --tab "이벤트=이벤트,범주" --tab "이벤트 프로퍼티=이벤트,프로퍼티" --csv 폴더
    python3 mdtable.py 문서.md --tab "이벤트=이벤트,범주" --xlsx 파일.xlsx --color "이벤트=4285F4"
  배포 때(배포된 것만 쓰고, 배포된 뒤 고치는 중인 줄은 시트의 옛 내용을 그대로 둔다)
    python3 mdtable.py 문서.md --tab "이벤트=이벤트,범주" --tab "이벤트 프로퍼티=이벤트,프로퍼티" \\
      --key "이벤트 프로퍼티=이벤트,프로퍼티" \\
      --where "상태=배포됨,꺼짐(보류),뺌" --keep-if "배포 빌드" --unreleased "(개발 중)" \\
      --link "이벤트 프로퍼티.이벤트=이벤트.이벤트" --json

줄마다 셋 중 하나가 된다.
  쓰기   --where를 통과한 줄. md 내용을 시트에 쓴다.
  그대로 --where는 못 통과했지만 --keep-if 열에 값이 있는 줄(배포된 뒤 고치는 중).
         시트의 옛(배포된) 내용을 다음 배포까지 둔다. JSON에는 "그대로 둘 행"으로 키만 나온다.
         xlsx·CSV는 이전 파일에서 그 줄을 가져온다. 이전 파일에 없으면 md 내용을 넣고 알린다.
  빼기   그 밖의 줄.
xlsx·CSV를 다시 만들 때 이전 파일에만 있는 줄(사람이 더한 줄 등)은 지우지 않고 끝에 붙이고 알린다.
xlsx 파일이 이미 있으면 주어진 탭만 새로 쓰고 다른 탭은 그대로 둔다.
"""
import argparse
import csv
import json
import os
import re
import sys
import unicodedata

HEADING_RE = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
FENCE_RE = re.compile(r'^\s*(```|~~~)')
SEP_CELL_RE = re.compile(r'^:?-+:?$')
KEEP_NOTE = '배포된 뒤 고치는 중. 시트의 옛 내용을 다음 배포까지 그대로 둔다(이 키의 행은 쓰지 않는다)'


def warn(msg):
    print(f'알림: {msg}', file=sys.stderr)


def die(msg, code=1):
    print(f'멈춤: {msg}', file=sys.stderr)
    sys.exit(code)


# ---------- md 읽기 ----------

def split_row(line):
    """표 한 줄을 칸으로 나눈다. 칸 안의 \\| 는 나누지 않는다."""
    s = line.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|') and not s.endswith('\\|'):
        s = s[:-1]
    cells, cur, i = [], [], 0
    while i < len(s):
        ch = s[i]
        if ch == '\\' and i + 1 < len(s) and s[i + 1] == '|':
            cur.append('\\|')
            i += 2
            continue
        if ch == '|':
            cells.append(''.join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    cells.append(''.join(cur).strip())
    return cells


def is_separator(line):
    if '-' not in line or not line.strip().startswith('|'):
        return False
    return all(SEP_CELL_RE.match(c.replace(' ', '')) for c in split_row(line))


def clean_cell(text):
    """md 꾸밈을 시트용 글자로: \\| → |, <br> → 줄바꿈, `코드`·**굵게** 표시 지움."""
    t = text.replace('\\|', '|')
    t = re.sub(r'<br\s*/?>', '\n', t, flags=re.I)
    t = re.sub(r'`([^`]*)`', r'\1', t)
    t = t.replace('**', '')
    return t.strip()


def read_lines(path):
    with open(path, encoding='utf-8') as f:
        return f.read().split('\n')


def parse_tables(path, lines=None):
    """문서의 표를 모두 읽는다. 코드 울타리(```) 안의 표는 건너뛴다.

    표마다: start·end(1부터 센 줄 번호, 머리 행~마지막 줄), headings(그 표 위의 제목, 수준별),
    header(꾸밈을 지운 머리 칸), rows([{line, cells}], cells는 md 그대로)
    """
    if lines is None:
        lines = read_lines(path)
    tables, headings, in_fence, i = [], {}, False, 0
    while i < len(lines):
        line = lines[i]
        if FENCE_RE.match(line):
            in_fence = not in_fence
            i += 1
            continue
        if in_fence:
            i += 1
            continue
        m = HEADING_RE.match(line)
        if m:
            level = len(m.group(1))
            headings = {k: v for k, v in headings.items() if k < level}
            headings[level] = m.group(2).strip()
            i += 1
            continue
        if line.strip().startswith('|') and i + 1 < len(lines) and is_separator(lines[i + 1]):
            header = [clean_cell(h) for h in split_row(line)]
            rows, j = [], i + 2
            while j < len(lines) and lines[j].strip().startswith('|'):
                cells = split_row(lines[j])
                if len(cells) > len(header):
                    warn(f'{path}:{j + 1}: 칸이 머리보다 {len(cells) - len(header)}개 많습니다. '
                         '칸 안의 | 를 \\| 로 썼는지 보세요. 넘치는 칸은 버립니다.')
                    cells = cells[:len(header)]
                cells += [''] * (len(header) - len(cells))
                rows.append({'line': j + 1, 'cells': cells})
                j += 1
            tables.append({'start': i + 1, 'end': j, 'headings': dict(headings),
                           'header': header, 'rows': rows})
            i = j
            continue
        i += 1
    return tables


def collect(tables, prefix, raw=False):
    """머리 행이 prefix로 시작하는 표를 모아 [머리, 줄, 줄, …]로. 없으면 None."""
    matched = [t for t in tables if t['header'][:len(prefix)] == prefix]
    if not matched:
        return None
    header = matched[0]['header']
    for t in matched[1:]:
        if t['header'] != header:
            die(f'머리 행이 서로 다른 표를 한 탭으로 모으려 합니다({matched[0]["start"]}줄과 {t["start"]}줄). '
                '열이 어긋난 채 합치지 않으려고 멈춥니다. 두 표의 머리 행을 맞추세요.')
    out = [list(header)]
    for t in matched:
        for r in t['rows']:
            out.append([c if raw else clean_cell(c) for c in r['cells']])
    return out


# ---------- 탭: 머리 + 줄마다 (쓰기|그대로, 줄) ----------

def make_tab(header, rows, kind='write', key=None):
    return {'header': list(header), 'rows': [(kind, list(r)) for r in rows], 'key': key or [header[0]]}


def key_of(tab, row):
    h = tab['header']
    return tuple(row[h.index(c)] if c in h and h.index(c) < len(row) else '' for c in tab['key'])


def passes(header, row, where):
    for col, vals in where:
        if col in header and not any(row[header.index(col)].startswith(v) for v in vals):
            return False
    return True


def classify_rows(tab, where, keep_if=None):
    """--where를 통과하면 쓰기, 못 통과해도 keep_if 열에 값이 있으면 그대로, 아니면 뺀다."""
    h, out = tab['header'], []
    for _, r in tab['rows']:
        if passes(h, r, where):
            out.append(('write', r))
        elif keep_if and keep_if in h and r[h.index(keep_if)].strip():
            out.append(('keep', r))
    tab['rows'] = out


def apply_unreleased(tab, marker):
    """아직 안 나간 것 빼기(쓰기 줄에만). 칸이 marker로 시작하면 그 줄을 빼고,
    쉼표 목록 안에서 marker로 끝나는 값은 그 값만 뺀다(예: "monthly, yearly(개발 중)" → "monthly")."""
    out = []
    for kind, r in tab['rows']:
        if kind != 'write':
            out.append((kind, r))
            continue
        if any(c.startswith(marker) for c in r):
            continue
        new, drop = [], False
        for c in r:
            if marker in c:
                left = [x.strip() for x in c.split(',') if not x.strip().endswith(marker)]
                if not left:
                    drop = True  # 값이 모두 안 나간 것이면 줄째 뺀다
                c = ', '.join(left)
            new.append(c)
        if not drop:
            out.append(('write', new))
    tab['rows'] = out


def apply_link(tabs, spec):
    """--link "탭A.열=탭B.열": 탭A 줄은 그 열 값이 탭B의 쓰기 줄에 있으면 쓰기,
    탭B의 그대로 줄에 있으면 그대로(옛 내용을 둠), 어디에도 없으면 뺀다."""
    if '=' not in spec:
        die(f'--link 값은 "탭.열=탭.열" 꼴이어야 합니다: {spec}')
    left, right = spec.split('=', 1)
    if '.' not in left or '.' not in right:
        die(f'--link 값은 "탭.열=탭.열" 꼴이어야 합니다: {spec}')
    tab_a, col_a = left.strip().rsplit('.', 1)
    tab_b, col_b = right.strip().rsplit('.', 1)
    for tab, col in ((tab_a, col_a), (tab_b, col_b)):
        if tab not in tabs or col not in tabs[tab]['header']:
            die(f'--link: "{tab}" 탭이나 "{col}" 열이 없습니다.')
    ib = tabs[tab_b]['header'].index(col_b)
    write_keys = {r[ib] for k, r in tabs[tab_b]['rows'] if k == 'write'}
    keep_keys = {r[ib] for k, r in tabs[tab_b]['rows'] if k == 'keep'}
    ia = tabs[tab_a]['header'].index(col_a)
    out = []
    for kind, r in tabs[tab_a]['rows']:
        if r[ia] in keep_keys:
            out.append(('keep', r))
        elif r[ia] in write_keys:
            out.append((kind, r))
    tabs[tab_a]['rows'] = out


# ---------- 이전 파일과 합치기 ----------

def read_old_tab(args, name):
    """--xlsx·--csv로 낼 때, 이전에 만든 파일에서 그 탭을 읽는다. 없으면 None."""
    if getattr(args, 'xlsx', None) and os.path.exists(args.xlsx):
        try:
            from openpyxl import load_workbook
        except ImportError:
            die('openpyxl이 없어 xlsx를 읽고 쓸 수 없습니다. --csv 로 탭마다 CSV를 만들거나, '
                '사용자에게 먼저 물은 뒤 `python3 -m pip install openpyxl` 로 설치하세요.', code=3)
        wb = load_workbook(args.xlsx, read_only=True)
        title = safe_sheet_title(name)
        if title not in wb.sheetnames:
            return None
        return [['' if v is None else str(v) for v in r] for r in wb[title].iter_rows(values_only=True)]
    if getattr(args, 'csv', None):
        path = os.path.join(args.csv, safe_filename(name) + '.csv')
        if os.path.exists(path):
            with open(path, encoding='utf-8-sig', newline='') as f:
                return list(csv.reader(f))
    return None


def merge_with_old(tab, old_rows, name):
    """쓰기 줄은 md 내용, 그대로 줄은 이전 파일의 줄, 이전 파일에만 있는 줄은 끝에 붙인다."""
    h = tab['header']
    old = {}
    if old_rows:
        oh = old_rows[0]
        if oh != h:
            warn(f'{name}: 이전 파일의 머리 행이 md와 다릅니다. 옛 줄은 열 이름으로 맞춥니다.')
        for r in old_rows[1:]:
            if not any(c.strip() for c in r):
                continue
            d = dict(zip(oh, r))
            row = [d.get(c, '') for c in h]
            old[key_of(tab, row)] = row
    out, seen = [h], set()
    for kind, r in tab['rows']:
        k = key_of(tab, r)
        seen.add(k)
        if kind == 'keep':
            if k in old:
                out.append(old[k])
            else:
                warn(f'{name}: {" / ".join(k)} — 배포된 뒤 고치는 중인데 이전 파일에 옛 내용이 없어 md의 지금 내용을 넣었습니다. '
                     '변경 이력의 "전" 값으로 배포된 내용을 되살려 고치세요.')
                out.append(r)
        else:
            out.append(r)
    for k, r in old.items():
        if k not in seen:
            warn(f'{name}: {" / ".join(k)} — md에는 없고 이전 파일에만 있는 줄이라 지우지 않고 끝에 두었습니다. md로 옮길지 보세요.')
            out.append(r)
    return out


# ---------- 내보내기 ----------

def display_width(s):
    return sum(2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1 for ch in s)


def column_widths(rows, lo=8, hi=60):
    n = max(len(r) for r in rows)
    out = []
    for i in range(n):
        w = 0
        for r in rows:
            if i < len(r):
                for part in str(r[i]).split('\n'):
                    w = max(w, display_width(part))
        out.append(max(lo, min(hi, w + 2)))
    return out


def safe_filename(name):
    return re.sub(r'[\\/:*?"<>|]', '_', name)


def safe_sheet_title(name):
    return re.sub(r'[\[\]:*?/\\]', '_', name)[:31]


def dumps_tabs(tabs):
    """탭 이름 → 2차원 배열을 줄마다 한 줄로 보이는 JSON으로."""
    parts = []
    for name, value in tabs.items():
        key = json.dumps(name, ensure_ascii=False)
        if isinstance(value, list) and all(isinstance(r, list) for r in value):
            body = ',\n'.join('  ' + json.dumps(r, ensure_ascii=False) for r in value)
            parts.append(f' {key}: [\n{body}\n ]')
        elif isinstance(value, dict):
            body = ',\n'.join(f'  {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}'
                              for k, v in value.items())
            parts.append(f' {key}: {{\n{body}\n }}')
        else:
            parts.append(f' {key}: ' + json.dumps(value, ensure_ascii=False, indent=2))
    return '{\n' + ',\n'.join(parts) + '\n}'


def write_csv(tabs, outdir):
    os.makedirs(outdir, exist_ok=True)
    paths = []
    for name, rows in tabs.items():
        path = os.path.join(outdir, safe_filename(name) + '.csv')
        # utf-8-sig: 엑셀이 한글을 깨뜨리지 않고 연다
        with open(path, 'w', encoding='utf-8-sig', newline='') as f:
            csv.writer(f).writerows(rows)
        paths.append(path)
    return paths


def write_xlsx(tabs, path, colors=None, refuse_existing=(), place_after=None):
    """탭마다 시트 하나. 머리 행 굵게·고정, 열 너비, 줄바꿈, 탭 색.

    파일이 있으면 열어서 주어진 탭만 새로 쓰고 나머지 탭은 둔다.
    refuse_existing에 든 탭이 이미 있으면 아무것도 저장하지 않고 멈춘다(결과가 적힌 탭을 지키려고).
    place_after: {새 탭: 이 탭 바로 뒤에 둔다}
    """
    try:
        from openpyxl import Workbook, load_workbook
        from openpyxl.styles import Alignment, Font
        from openpyxl.utils import get_column_letter
    except ImportError:
        die('openpyxl이 없어 xlsx를 만들 수 없습니다. --csv 로 탭마다 CSV를 만들거나, '
            '사용자에게 먼저 물은 뒤 `python3 -m pip install openpyxl` 로 설치하세요.', code=3)
    colors = colors or {}
    place_after = place_after or {}
    if os.path.exists(path):
        wb = load_workbook(path)
    else:
        wb = Workbook()
        wb.remove(wb.active)
    for name in tabs:
        if safe_sheet_title(name) in wb.sheetnames and name in refuse_existing:
            die(f'"{name}" 탭이 이미 있습니다. 사람이 적은 결과가 있을 수 있어 덮어쓰지 않습니다.')
    for name, rows in tabs.items():
        if not rows:
            continue
        title = safe_sheet_title(name)
        index = None
        if title in wb.sheetnames:
            index = wb.sheetnames.index(title)
            wb.remove(wb[title])
        elif name in place_after and place_after[name] in wb.sheetnames:
            index = wb.sheetnames.index(place_after[name]) + 1
        ws = wb.create_sheet(title=title, index=index)
        for r in rows:
            ws.append(list(r))
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith('='):
                    cell.data_type = 's'  # 글자로 둔다(수식으로 읽히지 않게)
                if cell.row == 1:
                    cell.font = Font(bold=True)
                else:
                    cell.alignment = Alignment(wrap_text=True, vertical='top')
        ws.freeze_panes = 'A2'
        for i, w in enumerate(column_widths(rows), start=1):
            ws.column_dimensions[get_column_letter(i)].width = w
        if name in colors:
            ws.sheet_properties.tabColor = colors[name].lstrip('#').upper()
    wb.save(path)
    return path


def parse_pair(spec, what):
    if '=' not in spec:
        die(f'{what} 값은 "이름=값" 꼴이어야 합니다: {spec}')
    left, right = spec.split('=', 1)
    return left.strip(), [x.strip() for x in right.split(',') if x.strip()]


def parse_colors(specs, defaults=None):
    colors = dict(defaults or {})
    for spec in specs:
        name, vals = parse_pair(spec, '--color')
        if vals:
            colors[name] = vals[0]
    return colors


def emit_tabs(tabs, args, colors=None, extra=None, **xlsx_kw):
    """tabs: {이름: make_tab(...)}. --json / --csv / --xlsx 중 고른 꼴로 낸다(기본 JSON).

    JSON: 탭마다 [머리, 쓰기 줄…], 그리고 그대로 둘 키가 있으면 "그대로 둘 행".
    CSV·xlsx: 이전 파일과 합쳐(그대로 줄은 옛 내용) 탭 전체를 쓴다.
    """
    for name, t in tabs.items():
        w = sum(1 for k, _ in t['rows'] if k == 'write')
        kp = len(t['rows']) - w
        print(f'{name}: 머리 1줄 + 쓸 줄 {w}' + (f', 그대로 둘 줄 {kp}' if kp else ''), file=sys.stderr)
    if getattr(args, 'csv', None) or getattr(args, 'xlsx', None):
        final = {name: merge_with_old(t, read_old_tab(args, name), name) for name, t in tabs.items()}
        if args.csv:
            for p in write_csv(final, args.csv):
                print(p)
        else:
            print(write_xlsx(final, args.xlsx, colors=colors, **xlsx_kw))
        return
    out = {name: [t['header']] + [r for k, r in t['rows'] if k == 'write'] for name, t in tabs.items()}
    keeps = {name: [' / '.join(key_of(t, r)) for k, r in t['rows'] if k == 'keep'] for name, t in tabs.items()}
    keeps = {k: v for k, v in keeps.items() if v}
    if keeps:
        keeps['까닭'] = KEEP_NOTE
        out['그대로 둘 행'] = keeps
    if extra:
        out.update(extra)
    print(dumps_tabs(out))


def add_output_args(p):
    g = p.add_mutually_exclusive_group()
    g.add_argument('--json', action='store_true', help='Google 시트에 쓸 2차원 배열(JSON). 기본값')
    g.add_argument('--csv', metavar='폴더', help='탭마다 CSV 한 파일(폴더에 이전 CSV가 있으면 합친다)')
    g.add_argument('--xlsx', metavar='파일', help='탭마다 시트 하나인 xlsx(openpyxl 필요, 이전 파일이 있으면 합친다)')
    p.add_argument('--color', action='append', default=[], metavar='탭=RRGGBB', help='xlsx 탭 색')


def main(argv=None):
    p = argparse.ArgumentParser(description='md 문서의 표를 시트 값(JSON·CSV·xlsx)으로 바꾼다.')
    p.add_argument('md')
    p.add_argument('--list', action='store_true', help='문서 안의 표 목록을 보인다')
    p.add_argument('--tab', action='append', default=[], metavar='탭=머리1,머리2',
                   help='머리 행이 이 칸들로 시작하는 표를 모아 한 탭으로')
    p.add_argument('--key', action='append', default=[], metavar='탭=열1,열2',
                   help='그 탭에서 줄을 가르는 키 열(기본은 첫 열)')
    p.add_argument('--where', action='append', default=[], metavar='열=값1,값2',
                   help='그 열이 있는 탭에서 값이 이것들 중 하나로 시작하는 줄만 쓴다')
    p.add_argument('--keep-if', metavar='열',
                   help='--where를 못 통과해도 이 열에 값이 있으면 "그대로 둘 행"으로(예: "배포 빌드")')
    p.add_argument('--unreleased', metavar='표시',
                   help='아직 안 나간 것 빼기. 이 표시로 시작하는 칸이 있는 줄을 빼고, '
                        '쉼표 목록 안에서 이 표시로 끝나는 값만 뺀다. 예: "(개발 중)"')
    p.add_argument('--link', action='append', default=[], metavar='탭A.열=탭B.열',
                   help='탭A에서 그 열 값이 탭B에 남은 줄에 있는 것만 남긴다')
    p.add_argument('--raw', action='store_true', help='md 꾸밈(`, **, <br>, \\|)을 지우지 않는다')
    add_output_args(p)
    a = p.parse_args(argv)

    tables = parse_tables(a.md)
    if a.list:
        for n, t in enumerate(tables, 1):
            where = ' > '.join(t['headings'][k] for k in sorted(t['headings'])) or '(제목 없음)'
            print(f'#{n} {t["start"]}~{t["end"]}줄 | {where} | 머리: {", ".join(t["header"])} | {len(t["rows"])}줄')
        return
    if not a.tab:
        die('--tab 이나 --list 를 주세요. 도움말은 --help')
    keys = dict(parse_pair(k, '--key') for k in a.key)
    where = [parse_pair(w, '--where') for w in a.where]
    tabs = {}
    for spec in a.tab:
        name, prefix = parse_pair(spec, '--tab')
        rows = collect(tables, prefix, a.raw)
        if rows is None:
            die(f'머리 행이 "{", ".join(prefix)}"로 시작하는 표가 없습니다. --list 로 표를 확인하세요.')
        tab = make_tab(rows[0], rows[1:], key=keys.get(name))
        classify_rows(tab, where, a.keep_if)
        if a.unreleased:
            apply_unreleased(tab, a.unreleased)
        tabs[name] = tab
    for spec in a.link:
        apply_link(tabs, spec)
    emit_tabs(tabs, a, colors=parse_colors(a.color))


if __name__ == '__main__':
    main()
