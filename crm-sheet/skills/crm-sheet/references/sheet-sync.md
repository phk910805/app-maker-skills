# 시트에 쓰는 법 (CRM 탭 넷)

시트를 처음 만들거나 배포 때 맞출 때 읽는다. Google 시트 도구로 쓰는 법을 먼저, 도구가 없을 때 xlsx·CSV로 내는 법을 뒤에 적었다.

## Google 시트

도구 이름은 환경마다 조금 다르다. 이름에 `Google_Sheets`가 들어간 도구 가운데 아래 일을 하는 것을 쓴다. 이름만 보이고 바로 쓸 수 없으면 도구 검색으로 먼저 불러온다.

| 할 일 | 흔한 도구 이름 |
|---|---|
| 탭 목록·탭 번호(sheetId) 읽기 | `get_spreadsheet` (fields: `sheets.properties.sheetId`, `sheets.properties.title`) |
| 값 읽기 | `get_values` |
| 값 쓰기 | `update_values` |
| 끝에 줄 붙이기 | `append_values` |
| 탭 만들기, 머리 고정, 굵게, 열 너비, 탭 색 | `update_spreadsheet` (요청 여러 개를 한 번에) |

텍소노미 시트와 같은 파일에 붙일지, 따로 만들지 사용자에게 먼저 묻는다. 새 스프레드시트를 만드는 도구가 없으면 빈 스프레드시트를 하나 만들어 주소를 달라고 한다. 주소의 `/d/`와 `/edit` 사이가 스프레드시트 ID다.

### 범위 쓰는 법

- 탭 이름은 작은따옴표로 감싼다: `'CRM 캠페인'!A1:P`, `'CRM 세그먼트'!A1:E`, `'CRM 규칙'!A1:D`, `'CRM 단계'!A1:F`.
- 읽은 값 배열의 0번이 1행(머리)이다. 배열의 i번째 줄은 시트의 i+1행이다. 끝의 빈 칸은 빠져서 올 수 있으니 짧은 줄은 빈 칸으로 채워 비교한다.

### 처음 만들 때

1. 탭 목록을 읽는다. 같은 이름의 탭이 있으면 만들지 않는다.
2. 탭 넷을 만든다: `update_spreadsheet`에 `{"addSheet": {"properties": {"title": "CRM 캠페인"}}}` 같은 요청 넷.
3. 머리 행을 쓴다.
4. 서식을 맞춘다. 탭마다 아래 요청(sheetId와 열 수는 탭에 맞게. CRM 캠페인은 16열).

```json
[
  {"updateSheetProperties": {
    "properties": {"sheetId": 123,
      "gridProperties": {"frozenRowCount": 1},
      "tabColorStyle": {"rgbColor": {"red": 0.98, "green": 0.55, "blue": 0.0}}},
    "fields": "gridProperties.frozenRowCount,tabColorStyle"}},
  {"repeatCell": {
    "range": {"sheetId": 123, "startRowIndex": 0, "endRowIndex": 1},
    "cell": {"userEnteredFormat": {"textFormat": {"bold": true}}},
    "fields": "userEnteredFormat.textFormat.bold"}},
  {"repeatCell": {
    "range": {"sheetId": 123, "startRowIndex": 1, "startColumnIndex": 0, "endColumnIndex": 16},
    "cell": {"userEnteredFormat": {"wrapStrategy": "WRAP", "verticalAlignment": "TOP"}},
    "fields": "userEnteredFormat.wrapStrategy,userEnteredFormat.verticalAlignment"}},
  {"updateDimensionProperties": {
    "range": {"sheetId": 123, "dimension": "COLUMNS", "startIndex": 0, "endIndex": 1},
    "properties": {"pixelSize": 50}, "fields": "pixelSize"}}
]
```

권하는 너비(픽셀):

- CRM 캠페인: ID 50, 캠페인 130, 단계 80, 트리거 240, 세그먼트 80, 제외 200, 채널 110, 타이밍 200, 빈도 제한 160, 목표 지표 280, 문구 320, 누르면 160, 상태 80, 배포 빌드 90, 근거 200, 비고 220
- CRM 세그먼트: ID 50, 세그먼트 180, 조건 320, 설명 260, 쓰는 캠페인 110
- CRM 규칙: ID 50, 규칙 320, 이유 320, 적용 160
- CRM 단계: 단계 90, 정의 220, 들어오는 조건 220, 나가는 조건 220, 목표 지표 280, 캠페인 90

### 행 쓰기

1. 옮길 값을 뽑는다(SKILL.md "배포 때 맞추기"의 명령).
2. 탭 목록을 다시 읽어 탭 이름과 sheetId를 확인한다.
3. 탭마다 전부 읽는다. 머리 행이 기대한 열 순서와 같은지 본다. 다르면 쓰지 않고 사용자에게 알린다.
4. 키 열(A열: ID 또는 단계)로 지도를 만든다: 키 → 행 번호.
5. 바꿀 행마다:
   - 시트에 있는 키면 그 행의 지금 값을 새 값과 견준다. md에 없는 글(사람이 적은 메모, 요청)이 있으면 쓰기 전에 md로 옮기거나 사용자에게 묻는다.
   - 같으면 건너뛴다. 다르면 그 행 범위(예: `'CRM 캠페인'!A{행}:P{행}`)에 쓴다.
   - 시트에 없는 키는 모아서 끝에 붙인다.
   - 시트에는 있는데 쓸 줄에 없는 키는 지우지 않는다. "그대로 둘 행"으로 나온 키(배포된 뒤 고치는 중)는 옛 내용 그대로 둔다. md에 아예 없으면 사람이 적은 요청일 수 있으니 md로 옮길지 묻는다.
   - 탭 전체를 한 번에 다시 써야 할 만큼 행이 많으면, 쓸 줄은 스크립트 값, 그대로 둘 행과 시트에만 있는 행은 방금 읽은 시트의 값 그대로로 표를 만들어 쓴다. md 값으로 채우면 아직 안 나간 캠페인 내용이 올라가거나 지금 나가는 캠페인 행이 사라진다.
6. 같은 범위를 다시 읽어, 쓴 행마다 키가 맞는지와 값이 md와 같은지 본다. 문구 칸의 줄바꿈이 살아 있는지도 본다.

## Google 시트 도구가 없을 때: xlsx나 CSV

```sh
python3 <이 스킬 폴더>/scripts/mdtable.py crm.md \
  --tab "CRM 캠페인=ID,캠페인" --tab "CRM 세그먼트=ID,세그먼트" \
  --tab "CRM 규칙=ID,규칙" --tab "CRM 단계=단계,정의" \
  --where "상태=배포됨,꺼짐(보류),뺌" --keep-if "배포 빌드" \
  --xlsx 텍소노미.xlsx \
  --color "CRM 캠페인=FB8C00" --color "CRM 세그먼트=FB8C00" --color "CRM 규칙=FB8C00" --color "CRM 단계=FB8C00"
```

- 텍소노미와 같은 xlsx 파일을 주면 CRM 탭 넷만 새로 쓰고 이벤트 탭은 그대로 둔다. 따로 두려면 다른 파일 이름을 준다.
- CSV는 `--xlsx` 대신 `--csv 폴더`. 탭마다 한 파일.
- xlsx는 openpyxl이 필요하다. 없으면 스크립트가 멈추고 알려 준다. 사용자에게 "openpyxl을 설치할까요, CSV로 낼까요?"를 묻는다. 묻지 않고 설치하지 않는다.
- 같은 파일(또는 같은 CSV 폴더)에 다시 낼 때 스크립트는 이전 파일과 합친다. 그대로 둘 행은 이전 파일의 옛 내용을 가져오고(없으면 md 내용을 넣고 알린다), 이전 파일에만 있는 행은 지우지 않고 끝에 두고 알린다.
- 사람이 파일의 칸을 고친 것은 합치기에서 md 값으로 덮인다(쓸 줄). 다시 내기 전에 고친 칸이 있는지 물어 md로 먼저 옮긴다.
