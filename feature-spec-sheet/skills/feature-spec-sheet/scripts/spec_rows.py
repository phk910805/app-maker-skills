#!/usr/bin/env python3
"""기능명세 md를 시트 "기능명세서"·"변경 이력" 탭 값으로 바꾸고, 빠진 칸을 점검한다.

md에서 읽는 것
  - FR 블록: "### FR-LIB-001 기능 이름" 제목 아래 "- 열 이름: 값" 줄(여러 줄 값은 두 칸 들여 씀)
  - 머리 첫 칸이 "ID"인 표(영역마다 16열 표로 쓴 경우)
  - 머리가 "날짜 | FR ID"로 시작하는 "변경 이력" 표

쓰는 법
  점검만
    python3 spec_rows.py 기능명세.md --check
  배포 때 시트로 옮길 값
    python3 spec_rows.py 기능명세.md --release --json
  사람이 시트에 적은 요청 행(상태 설계)도 함께 쓰려면 그 ID를 더한다
    python3 spec_rows.py 기능명세.md --release --ids FR-GOAL-001 --xlsx 기능명세서.xlsx

--release 일 때 행마다
  쓰기   상태가 배포됨·꺼짐(보류)·뺌인 행과 --ids 로 준 행. md 내용을 시트에 쓴다.
  그대로 상태는 설계·개발 중인데 배포 빌드가 있는 행(배포된 뒤 고치는 중).
         시트의 옛(배포된) 내용을 다음 배포까지 둔다. JSON에는 "그대로 둘 행"으로 ID만 나오고,
         xlsx·CSV는 이전 파일에서 그 행을 가져온다. 이전 파일에 없으면 알린다.
  빼기   배포된 적 없는 설계·개발 중 행.
변경 이력은 배포 빌드가 적힌 줄만 쓴다(--history-all 이면 모두).
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mdtable  # noqa: E402

COLUMNS = ['ID', '영역', '화면', '기능', '요구사항', '세부 규칙', '예외', '경계', '수용 기준',
           '우선순위', '상태', '배포 빌드', '관련 이벤트', 'QA', '근거', '비고']
HISTORY_COLUMNS = ['날짜', 'FR ID', '무엇이', '전', '후', '이유', '근거', '배포 빌드']
STATUSES = ['설계', '개발 중', '배포됨', '꺼짐(보류)', '뺌']
REQUIRED = ['기능', '요구사항', '수용 기준', '우선순위', '상태']
BLOCK_RE = re.compile(r'^#{2,6}\s+(FR-[A-Z0-9]+-\d+)\s*(.*?)\s*$')
KEY_RE = re.compile(r'^[-*]\s+([^:：]+?)\s*[:：]\s?(.*)$')
ID_RE = re.compile(r'^FR-[A-Z0-9]+-\d+$')


def parse_blocks(lines, path):
    rows, cur, key, in_fence = [], None, None, False
    for n, line in enumerate(lines, 1):
        if mdtable.FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = BLOCK_RE.match(line)
        if m:
            cur = {c: '' for c in COLUMNS}
            cur['ID'], cur['기능'], cur['_line'] = m.group(1), m.group(2), n
            rows.append(cur)
            key = None
            continue
        if mdtable.HEADING_RE.match(line):
            cur, key = None, None
            continue
        if cur is None or not line.strip():
            continue
        indented = line.startswith((' ', '\t'))
        km = None if indented else KEY_RE.match(line)
        if km:
            k = km.group(1).strip()
            if k in COLUMNS and k != 'ID':
                key = k
                cur[k] = km.group(2).strip()
            else:
                mdtable.warn(f'{path}:{n}: 모르는 열 이름 "{k}"는 건너뜁니다. 열 이름은 {", ".join(COLUMNS[1:])} 중 하나입니다.')
                key = None
            continue
        if key and indented:
            cur[key] = (cur[key] + '\n' + line.strip()).strip('\n')
            continue
        key = None  # 블록 안의 설명 글은 시트로 가지 않는다
    return rows


def parse_spec_tables(tables, path):
    rows = []
    for t in tables:
        if not t['header'] or t['header'][0] != 'ID':
            continue
        unknown = [h for h in t['header'] if h not in COLUMNS]
        if unknown:
            mdtable.warn(f'{path}:{t["start"]}: 표에 모르는 열 {unknown}이 있어 그 열은 건너뜁니다.')
        for r in t['rows']:
            row = {c: '' for c in COLUMNS}
            for h, v in zip(t['header'], r['cells']):
                if h in COLUMNS:
                    row[h] = v
            row['_line'] = r['line']
            rows.append(row)
    return rows


def parse_history(tables):
    out = []
    for t in tables:
        if t['header'][:2] == HISTORY_COLUMNS[:2]:
            for r in t['rows']:
                row = {h: v for h, v in zip(t['header'], r['cells'])}
                row['_line'] = r['line']
                out.append(row)
    return out


def check(rows, history, path):
    problems = 0
    seen = {}
    for r in rows:
        where = f'{path}:{r["_line"]} {r["ID"]}'
        if r['ID'] in seen:
            mdtable.warn(f'{where}: ID가 {seen[r["ID"]]}줄과 겹칩니다. 시트에서 행을 ID로 찾으므로 하나로 고치세요.')
            problems += 1
        seen.setdefault(r['ID'], r['_line'])
        if not ID_RE.match(r['ID']):
            mdtable.warn(f'{where}: ID 꼴이 FR-영역코드-번호가 아닙니다.')
            problems += 1
        empty = [c for c in REQUIRED if not r[c].strip()]
        if empty:
            mdtable.warn(f'{where}: 빈 칸 {empty}')
            problems += 1
        status = r['상태'].strip()
        if status and not any(status.startswith(s) for s in STATUSES):
            mdtable.warn(f'{where}: 상태 "{status}"는 {STATUSES} 중 하나가 아닙니다.')
            problems += 1
        if status.startswith(('배포됨', '꺼짐(보류)')) and not r['배포 빌드'].strip():
            mdtable.warn(f'{where}: 상태가 {status}인데 배포 빌드가 비었습니다.')
            problems += 1
        if r['우선순위'].strip() and r['우선순위'].strip() not in ('P1', 'P2', 'P3'):
            mdtable.warn(f'{where}: 우선순위는 P1~P3 중 하나입니다.')
            problems += 1
        if r['수용 기준'].strip() and '그러면' not in r['수용 기준']:
            mdtable.warn(f'{where}: 수용 기준에 "주어진 상황 / 할 때 / 그러면" 꼴이 안 보입니다.')
            problems += 1
    last_date = None
    for h in history:
        where = f'{path}:{h["_line"]} 변경 이력'
        fr = mdtable.clean_cell(h.get('FR ID', ''))
        if fr and fr not in seen:
            mdtable.warn(f'{where}: {fr}이 명세에 없습니다.')
            problems += 1
        if not mdtable.clean_cell(h.get('이유', '')):
            mdtable.warn(f'{where}: 이유가 비었습니다. 적지 않고 넘기지 말고 이유를 물어 채우세요.')
            problems += 1
        date = mdtable.clean_cell(h.get('날짜', ''))
        if last_date and date > last_date:
            mdtable.warn(f'{where}: 새 줄이 위로 가야 합니다({date}가 {last_date} 아래에 있음).')
            problems += 1
        last_date = date or last_date
    counts = {}
    for r in rows:
        key = next((s for s in STATUSES if r['상태'].strip().startswith(s)), r['상태'].strip() or '(빈 칸)')
        counts[key] = counts.get(key, 0) + 1
    print(f'FR {len(rows)}개: ' + ', '.join(f'{k} {v}' for k, v in counts.items()), file=sys.stderr)
    changing = [r['ID'] for r in rows
                if r['배포 빌드'].strip() and r['상태'].strip().startswith(('설계', '개발 중'))]
    if changing:
        print(f'배포된 뒤 고치는 중(시트는 다음 배포까지 옛 내용): {", ".join(changing)}', file=sys.stderr)
    print(f'변경 이력 {len(history)}줄, 점검에서 걸린 것 {problems}건', file=sys.stderr)
    return problems


def main(argv=None):
    p = argparse.ArgumentParser(description='기능명세 md를 시트 값으로 바꾸고 점검한다.')
    p.add_argument('md')
    p.add_argument('--check', action='store_true', help='점검만 하고 값은 내지 않는다')
    p.add_argument('--release', action='store_true',
                   help='배포 때: 배포된 행은 쓰고, 배포된 뒤 고치는 중인 행은 시트의 옛 내용을 그대로 둔다')
    p.add_argument('--status', help='--release 대신 직접 거르기: 이 상태로 시작하는 행만 쓴다(쉼표로 여럿)')
    p.add_argument('--ids', help='상태와 상관없이 쓸 ID(쉼표로 여럿). 사람이 시트에 적은 요청 행 등')
    p.add_argument('--tab-name', default='기능명세서')
    p.add_argument('--history-tab-name', default='변경 이력')
    p.add_argument('--history-all', action='store_true', help='배포 빌드가 빈 변경 이력 줄도 넣는다')
    p.add_argument('--no-history', action='store_true', help='변경 이력 탭은 내지 않는다')
    p.add_argument('--raw', action='store_true', help='md 꾸밈을 지우지 않는다')
    mdtable.add_output_args(p)
    a = p.parse_args(argv)

    lines = mdtable.read_lines(a.md)
    tables = mdtable.parse_tables(a.md, lines)
    rows = parse_blocks(lines, a.md) + parse_spec_tables(tables, a.md)
    history = parse_history(tables)
    if not rows:
        mdtable.die('FR 블록("### FR-XXX-001 …")도, 머리 첫 칸이 ID인 표도 찾지 못했습니다.')
    problems = check(rows, history, a.md)
    if a.check:
        sys.exit(1 if problems else 0)

    cell = (lambda v: v) if a.raw else mdtable.clean_cell
    spec = mdtable.make_tab(COLUMNS, [[cell(r[c]) for c in COLUMNS] for r in rows], key=['ID'])
    wanted = None
    if a.release:
        wanted = ['배포됨', '꺼짐(보류)', '뺌']
    elif a.status:
        wanted = [s.strip() for s in a.status.split(',') if s.strip()]
    if wanted is not None:
        extra = {s.strip() for s in (a.ids or '').split(',') if s.strip()}
        out = []
        for _, r in spec['rows']:
            status, build = r[COLUMNS.index('상태')], r[COLUMNS.index('배포 빌드')]
            if r[0] in extra or any(status.startswith(s) for s in wanted):
                out.append(('write', r))
            elif a.release and build.strip():
                out.append(('keep', r))
        spec['rows'] = out
    tabs = {a.tab_name: spec}
    colors = {a.tab_name: '34A853'}
    if not a.no_history and history:
        hist = history if a.history_all else [h for h in history if mdtable.clean_cell(h.get('배포 빌드', ''))]
        tabs[a.history_tab_name] = mdtable.make_tab(
            HISTORY_COLUMNS, [[cell(h.get(c, '')) for c in HISTORY_COLUMNS] for h in hist],
            key=['날짜', 'FR ID', '무엇이'])
        colors[a.history_tab_name] = '34A853'
    mdtable.emit_tabs(tabs, a, colors=mdtable.parse_colors(a.color, colors))


if __name__ == '__main__':
    main()
