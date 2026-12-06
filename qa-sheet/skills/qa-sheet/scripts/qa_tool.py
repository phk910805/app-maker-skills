#!/usr/bin/env python3
"""QA md 문서를 다룬다.

  summary  요약표를 항목 표에서 다시 센다. 문서의 요약표와 다른 칸을 알리고, --write면 바꿔 쓴다.
  sheet    시트 "QA"에 쓸 값을 만든다: "테스트 케이스" 탭, 그리고 --build를 주면 새 빌드 탭.
           --json(기본)은 Google 시트용: 빌드 탭은 번호 열과 수식(영역·확인할 것·중요도)으로.
           --xlsx / --csv는 수식 대신 값으로 채운다. xlsx 파일이 이미 있으면 옛 빌드 탭은 그대로 둔다.
  results  xlsx·CSV 빌드 탭에서 결과가 적힌 줄만 읽는다(Google 시트는 시트 도구로 읽는다).

쓰는 법
  python3 qa_tool.py summary QA.md
  python3 qa_tool.py summary QA.md --write
  python3 qa_tool.py sheet QA.md --build "1.2 (14)" --json
  python3 qa_tool.py sheet QA.md --build "1.2 (14)" --xlsx QA.xlsx
  python3 qa_tool.py results QA.xlsx --build "1.2 (14)"
  python3 qa_tool.py results 폴더 --build "1.2 (14)"      (CSV 폴더)
"""
import argparse
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mdtable  # noqa: E402

SUMMARY_COLS = ['영역', '전체', '제외', '통과', '실패', '조건 대기', '남음']
CASE_COLS = ['번호', '영역', '절', '확인할 것', '통과 기준', '중요도', '쓰임', '관련 기능', '출처']
BUILD_COLS = ['번호', '영역', '확인할 것', '중요도', '결과', '기록']
# 테스트 케이스 탭(A:F)에서 빌드 탭이 가져오는 열: 영역=2, 확인할 것=4, 중요도=6
LOOKUP = {'B2': 2, 'C2': 4, 'D2': 6}
FR_RE = re.compile(r'FR-[A-Z0-9]+-\d+')
NUM_RE = re.compile(r'^(.+)-(\d+)$')


def classify(status):
    s = mdtable.clean_cell(status)
    for key, label in (('제외', '제외'), ('통과', '통과'), ('실패', '실패'),
                       ('조건 대기', '조건 대기'), ('일부 확인', '남음'), ('대기', '남음')):
        if s.startswith(key):
            return label
    return None


def area_of(number):
    m = NUM_RE.match(number)
    return m.group(1) if m else None


def load_items(path):
    lines = mdtable.read_lines(path)
    tables = mdtable.parse_tables(path, lines)
    items, seen = [], {}
    for t in tables:
        h = t['header']
        if not h or h[0] != '번호' or '상태' not in h or '확인할 것' not in h:
            continue
        idx = {name: i for i, name in enumerate(h)}
        for r in t['rows']:
            c = r['cells']

            def get(*names):
                for n in names:
                    if n in idx:
                        return c[idx[n]]
                return ''
            num = mdtable.clean_cell(get('번호'))
            if num in seen:
                mdtable.warn(f'{path}:{r["line"]}: 번호 {num}이(가) {seen[num]}줄과 겹칩니다.')
            seen.setdefault(num, r['line'])
            if area_of(num) is None:
                mdtable.warn(f'{path}:{r["line"]}: 번호 "{num}"이(가) "영역-숫자" 꼴이 아닙니다.')
            items.append({'번호': num, '확인할 것': get('확인할 것'), '통과 기준': get('통과 기준'),
                          '중요도': get('중요도'), '상태': get('상태'), '근거': get('근거', '출처'),
                          '절': t['headings'].get(3, ''), 'line': r['line']})
    return lines, tables, items


def count(items, path):
    order, counts = [], {}
    for it in items:
        a = area_of(it['번호']) or it['번호']
        if a not in counts:
            counts[a] = dict.fromkeys(SUMMARY_COLS[1:], 0)
            order.append(a)
        counts[a]['전체'] += 1
        k = classify(it['상태'])
        if k is None:
            mdtable.warn(f'{path}:{it["line"]}: {it["번호"]}의 상태 "{mdtable.clean_cell(it["상태"])}"를 알 수 없어 "남음"으로 셉니다.')
            k = '남음'
        counts[a][k] += 1
    return order, counts


def render(order, counts):
    out = ['| ' + ' | '.join(SUMMARY_COLS) + ' |', '|' + '---|' * len(SUMMARY_COLS)]
    total = dict.fromkeys(SUMMARY_COLS[1:], 0)
    for a in order:
        out.append('| ' + ' | '.join([a] + [str(counts[a][k]) for k in SUMMARY_COLS[1:]]) + ' |')
        for k in total:
            total[k] += counts[a][k]
    out.append('| 합계 | ' + ' | '.join(str(total[k]) for k in SUMMARY_COLS[1:]) + ' |')
    return out


def cmd_summary(a):
    lines, tables, items = load_items(a.md)
    if not items:
        mdtable.die('항목 표(머리가 "번호 | 확인할 것 | … | 상태")를 찾지 못했습니다.')
    order, counts = count(items, a.md)
    summary = next((t for t in tables if t['header'] and t['header'][0] == '영역' and '전체' in t['header']), None)
    diffs = []
    if summary:
        old = {}
        for r in summary['rows']:
            row = dict(zip(summary['header'], (mdtable.clean_cell(c) for c in r['cells'])))
            old[row['영역']] = row
        known = [x for x in old if x != '합계' and x in counts]
        for x in old:
            if x != '합계' and x not in counts:
                mdtable.warn(f'요약표의 영역 "{x}"에 해당하는 항목이 없어 뺍니다.')
        order = known + [x for x in order if x not in known]
        new_rows = render(order, counts)[2:]
        for line in new_rows:
            cells = mdtable.split_row(line)
            name = cells[0]
            for col, val in zip(SUMMARY_COLS[1:], cells[1:]):
                was = old.get(name, {}).get(col)
                if was != val:
                    diffs.append(f'{name} {col}: 문서 {was if was is not None else "(없음)"} → 셈 {val}')
    table = render(order, counts)
    print('\n'.join(table))
    if not summary:
        mdtable.warn('문서에 요약표(머리가 "영역 | 전체 | …")가 없습니다. 위 표를 문서에 붙이세요.')
        sys.exit(1)
    if not diffs:
        print('요약표가 항목과 맞습니다.', file=sys.stderr)
        return
    for d in diffs:
        print(f'다름: {d}', file=sys.stderr)
    if a.write:
        new_lines = lines[:summary['start'] - 1] + table + lines[summary['end']:]
        with open(a.md, 'w', encoding='utf-8') as f:
            f.write('\n'.join(new_lines))
        print(f'요약표를 바꿔 썼습니다({summary["start"]}줄). 요약 제목의 날짜도 오늘로 고치세요.', file=sys.stderr)
    else:
        sys.exit(1)


def case_rows(items):
    rows = [CASE_COLS]
    for it in items:
        basis = mdtable.clean_cell(it['근거'])
        rows.append([it['번호'], area_of(it['번호']) or '', mdtable.clean_cell(it['절']),
                     mdtable.clean_cell(it['확인할 것']), mdtable.clean_cell(it['통과 기준']),
                     mdtable.clean_cell(it['중요도']),
                     '제외' if classify(it['상태']) == '제외' else '사용',
                     ', '.join(dict.fromkeys(FR_RE.findall(basis))), basis])
    return rows


def lookup_formula(col_index, cases_tab):
    quoted = "'" + cases_tab.replace("'", "''") + "'"
    return (f'=ARRAYFORMULA(IF(A2:A="", "", IFERROR(VLOOKUP(A2:A, {quoted}!A:F, {col_index}, FALSE), '
            f'"번호 없음")))')


def cmd_sheet(a):
    _, _, items = load_items(a.md)
    if not items:
        mdtable.die('항목 표(머리가 "번호 | 확인할 것 | … | 상태")를 찾지 못했습니다.')
    cases = case_rows(items)
    used = [r for r in cases[1:] if r[6] == '사용']
    # 테스트 케이스 탭은 md의 모든 항목을 쓴다. xlsx·CSV는 이전 파일에만 있는 번호를 지우지 않고 끝에 둔다.
    tabs = {a.cases_tab: mdtable.make_tab(cases[0], cases[1:], key=['번호'])}
    colors = {a.cases_tab: '8E24AA'}
    if a.json or not (a.csv or a.xlsx):
        extra = None
        if a.build:
            extra = {'빌드 탭': {
                '탭 이름': a.build,
                '머리 행 (A1:F1)': BUILD_COLS,
                '번호 열 (A2부터)': [[r[0]] for r in used],
                '수식 (값을 쓰지 말 것)': {cell: lookup_formula(i, a.cases_tab) for cell, i in LOOKUP.items()},
            }}
        mdtable.emit_tabs(tabs, a, extra=extra)
        return
    refuse, place = (), {}
    if a.build:
        if a.csv and os.path.exists(os.path.join(a.csv, mdtable.safe_filename(a.build) + '.csv')):
            mdtable.die(f'"{a.build}" 빌드 탭 파일이 이미 있습니다. 사람이 적은 결과가 있을 수 있어 덮어쓰지 않습니다.')
        tabs[a.build] = mdtable.make_tab(BUILD_COLS, [[r[0], r[1], r[3], r[5], '', ''] for r in used], key=['번호'])
        colors[a.build] = '9E9E9E'
        refuse, place = (a.build,), {a.build: a.cases_tab}
    mdtable.emit_tabs(tabs, a, colors=mdtable.parse_colors(a.color, colors),
                      **({'refuse_existing': refuse, 'place_after': place} if a.xlsx else {}))


def cmd_results(a):
    if a.source.endswith('.xlsx'):
        try:
            from openpyxl import load_workbook
        except ImportError:
            mdtable.die('openpyxl이 없어 xlsx를 읽을 수 없습니다. 사용자에게 먼저 물은 뒤 설치하거나, '
                        '그 탭을 CSV로 저장해 달라고 하세요.', code=3)
        wb = load_workbook(a.source, read_only=True, data_only=True)
        title = mdtable.safe_sheet_title(a.build)
        if title not in wb.sheetnames:
            mdtable.die(f'"{a.build}" 탭이 없습니다. 있는 탭: {", ".join(wb.sheetnames)}')
        rows = [['' if v is None else str(v) for v in r] for r in wb[title].iter_rows(values_only=True)]
    else:
        path = a.source
        if os.path.isdir(path):
            path = os.path.join(path, mdtable.safe_filename(a.build) + '.csv')
        with open(path, encoding='utf-8-sig', newline='') as f:
            rows = list(csv.reader(f))
    if not rows:
        mdtable.die('빈 탭입니다.')
    head = rows[0]
    for need in ('번호', '결과', '기록'):
        if need not in head:
            mdtable.die(f'머리 행에 "{need}" 열이 없습니다: {head}')
    i, j, k = head.index('번호'), head.index('결과'), head.index('기록')
    found = [{'번호': r[i], '결과': r[j], '기록': r[k] if k < len(r) else ''}
             for r in rows[1:] if len(r) > j and r[j].strip()]
    print(json.dumps(found, ensure_ascii=False, indent=1))
    print(f'결과가 적힌 줄 {len(found)}개', file=sys.stderr)


def main(argv=None):
    p = argparse.ArgumentParser(description='QA md 문서의 요약표·시트 값·빌드 탭 결과를 다룬다.')
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('summary', help='요약표 다시 세기')
    s.add_argument('md')
    s.add_argument('--write', action='store_true', help='문서의 요약표를 새로 센 값으로 바꿔 쓴다')
    s.set_defaults(func=cmd_summary)
    t = sub.add_parser('sheet', help='테스트 케이스 탭과 새 빌드 탭 값')
    t.add_argument('md')
    t.add_argument('--build', help='새 빌드 탭 이름. 예: "1.2 (14)"')
    t.add_argument('--cases-tab', default='테스트 케이스', help='테스트 케이스 탭 이름(사람이 바꿨으면)')
    mdtable.add_output_args(t)
    t.set_defaults(func=cmd_sheet)
    r = sub.add_parser('results', help='xlsx·CSV 빌드 탭에서 결과가 적힌 줄')
    r.add_argument('source', help='xlsx 파일, CSV 파일, 또는 CSV 폴더')
    r.add_argument('--build', required=True)
    r.set_defaults(func=cmd_results)
    a = p.parse_args(argv)
    a.func(a)


if __name__ == '__main__':
    main()
