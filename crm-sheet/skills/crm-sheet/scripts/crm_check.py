#!/usr/bin/env python3
"""CRM md를 점검한다: 쓰인 이벤트·프로퍼티가 텍소노미에 있는지, ID끼리 맞물리는지.

이벤트는 `book_added`처럼, 프로퍼티 조건은 `notification_permission=allowed`처럼 백틱 안에 쓴다는 약속을 따른다.

쓰는 법
  쓰인 이벤트 목록과 ID 맞물림만 보기
    python3 crm_check.py crm.md
  텍소노미 md와 대조(이벤트 탭·이벤트 프로퍼티 탭·공통 프로퍼티 탭의 표를 읽는다)
    python3 crm_check.py crm.md --taxonomy 텍소노미.md
  텍소노미가 시트에만 있으면 이름을 직접 준다
    python3 crm_check.py crm.md --events book_added,reading_logged --props notification_permission,campaign_id
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mdtable  # noqa: E402

TABS = {
    'CRM 캠페인': ['ID', '캠페인'],
    'CRM 세그먼트': ['ID', '세그먼트'],
    'CRM 규칙': ['ID', '규칙'],
    'CRM 단계': ['단계', '정의'],
}
SCAN = {
    'CRM 캠페인': ['트리거', '제외', '목표 지표'],
    'CRM 세그먼트': ['조건'],
    'CRM 단계': ['들어오는 조건', '나가는 조건', '목표 지표'],
}
TICK_RE = re.compile(r'`([^`]+)`')
NAME_RE = re.compile(r'^[a-z][a-z0-9_]*$')
BARE_RE = re.compile(r'(?<![\w`])[a-z]+(?:_[a-z0-9]+)+(?![\w`])')


def rows_of(tables, prefix):
    rows = mdtable.collect(tables, prefix, raw=True)
    if rows is None:
        return [], []
    return rows[0], [dict(zip(rows[0], r)) for r in rows[1:]]


def ids_in(text, letter):
    return set(re.findall(rf'\b{letter}\d+\b', mdtable.clean_cell(text)))


def main(argv=None):
    p = argparse.ArgumentParser(description='CRM md의 이벤트 이름과 ID 맞물림을 점검한다.')
    p.add_argument('md')
    p.add_argument('--taxonomy', help='이벤트 텍소노미 md 경로')
    p.add_argument('--events', help='텍소노미 대신 줄 이벤트 이름(쉼표로)')
    p.add_argument('--props', help='텍소노미 대신 줄 프로퍼티 이름(쉼표로)')
    a = p.parse_args(argv)

    tables = mdtable.parse_tables(a.md)
    data = {name: rows_of(tables, prefix)[1] for name, prefix in TABS.items()}
    problems = []
    used = {}  # 이름 → {'kind': 이벤트|프로퍼티, 'where': [..], 'live': 배포된 캠페인에서 쓰였나}

    for tab, cols in SCAN.items():
        for r in data[tab]:
            key = mdtable.clean_cell(r.get('ID') or r.get('단계') or '?')
            live = tab == 'CRM 캠페인' and mdtable.clean_cell(r.get('상태', '')).startswith('배포됨')
            for col in cols:
                cell = r.get(col, '')
                for tok in TICK_RE.findall(cell):
                    tok = tok.strip()
                    kind, name = ('프로퍼티', tok.split('=', 1)[0].strip()) if '=' in tok else ('이벤트', tok)
                    if not NAME_RE.match(name):
                        continue
                    u = used.setdefault(name, {'kind': kind, 'where': [], 'live': False})
                    if key not in u['where']:
                        u['where'].append(key)
                    u['live'] = u['live'] or live
                for bare in BARE_RE.findall(TICK_RE.sub('', cell)):
                    problems.append(f'{tab} {key} "{col}": {bare} — 백틱으로 감싸세요(이벤트 이름인지 점검할 수 있게).')

    # ID 맞물림
    seg_ids = {mdtable.clean_cell(r['ID']) for r in data['CRM 세그먼트']}
    rule_ids = {mdtable.clean_cell(r['ID']) for r in data['CRM 규칙']}
    camp_ids = {mdtable.clean_cell(r['ID']) for r in data['CRM 캠페인']}
    stages = {mdtable.clean_cell(r['단계']) for r in data['CRM 단계']}
    seg_users = {mdtable.clean_cell(r['ID']): ids_in(r.get('쓰는 캠페인', ''), 'C') for r in data['CRM 세그먼트']}
    for r in data['CRM 캠페인']:
        cid = mdtable.clean_cell(r['ID'])
        segs = ids_in(r.get('세그먼트', ''), 'SG') | ids_in(r.get('제외', ''), 'SG')
        for s in sorted(segs):
            if s not in seg_ids:
                problems.append(f'캠페인 {cid}: CRM 세그먼트에 없는 세그먼트 {s}')
            elif cid not in seg_users.get(s, set()):
                problems.append(f'캠페인 {cid}: 세그먼트 {s}를 쓰는데, {s}의 "쓰는 캠페인" 칸에 {cid} 없음')
        for rule in sorted(ids_in(r.get('빈도 제한', ''), 'R')):
            if rule not in rule_ids:
                problems.append(f'캠페인 {cid}: CRM 규칙에 없는 규칙 {rule}')
        stage = mdtable.clean_cell(r.get('단계', ''))
        if stages and stage and stage not in stages:
            problems.append(f'캠페인 {cid}: CRM 단계에 없는 단계 "{stage}"')
    for s, users in seg_users.items():
        for c in sorted(users - camp_ids):
            problems.append(f'세그먼트 {s}: CRM 캠페인에 없는 캠페인 {c}')
    for r in data['CRM 단계']:
        for c in sorted(ids_in(r.get('캠페인', ''), 'C') - camp_ids):
            problems.append(f'단계 {mdtable.clean_cell(r["단계"])}: CRM 캠페인에 없는 캠페인 {c}')

    # 텍소노미 대조
    events, props, status = set(), set(), {}
    if a.taxonomy:
        tt = mdtable.parse_tables(a.taxonomy)
        head, ev_rows = rows_of(tt, ['이벤트', '범주'])
        for r in ev_rows:
            name = mdtable.clean_cell(r['이벤트'])
            events.add(name)
            status[name] = mdtable.clean_cell(r.get('상태', ''))
        props |= {mdtable.clean_cell(r['프로퍼티']) for r in rows_of(tt, ['이벤트', '프로퍼티'])[1]}
        props |= {mdtable.clean_cell(r['프로퍼티']) for r in rows_of(tt, ['프로퍼티', '형'])[1]}
        if not events:
            problems.append(f'{a.taxonomy}에서 머리가 "이벤트 | 범주"로 시작하는 표를 찾지 못했습니다.')
    events |= {x.strip() for x in (a.events or '').split(',') if x.strip()}
    props |= {x.strip() for x in (a.props or '').split(',') if x.strip()}
    checked = bool(events or props)

    print('쓰인 이벤트·프로퍼티:')
    for name in sorted(used, key=lambda n: (used[n]['kind'], n)):
        u = used[name]
        mark = ''
        if checked:
            pool = events if u['kind'] == '이벤트' else props
            if name not in pool:
                mark = '  <- 텍소노미에 없음'
                problems.append(f'{u["kind"]} {name}: 텍소노미에 없음(쓰는 곳 {", ".join(u["where"])}). 텍소노미에 먼저 더하세요.')
            elif u['kind'] == '이벤트' and u['live'] and status.get(name) and not status[name].startswith('배포됨'):
                mark = f'  <- 텍소노미 상태 {status[name]}'
                problems.append(f'이벤트 {name}: 배포된 캠페인이 쓰는데 텍소노미 상태는 {status[name]}')
        print(f'  {u["kind"]} {name}: {", ".join(u["where"])}{mark}')
    if not checked:
        print('텍소노미를 주지 않아 이름이 실제로 있는지는 확인하지 않았습니다(--taxonomy 또는 --events/--props).')
    for msg in problems:
        mdtable.warn(msg)
    print(f'점검에서 걸린 것 {len(problems)}건', file=sys.stderr)
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
