# 시트에 쓰는 법 (기능명세서·변경 이력)

시트를 처음 만들거나 배포 때 맞출 때 읽는다. Google 시트 도구로 쓰는 법을 먼저, 도구가 없을 때 xlsx·CSV로 내는 법을 뒤에 적었다.

## Google 시트

도구 이름은 환경마다 조금 다르다. 이름에 `Google_Sheets`가 들어간 도구 가운데 아래 일을 하는 것을 쓴다. 도구가 바로 보이지 않고 이름만 있으면 도구 검색으로 먼저 불러온다.

| 할 일 | 흔한 도구 이름 |
|---|---|
| 탭 목록·탭 번호(sheetId) 읽기 | `get_spreadsheet` (fields: `sheets.properties.sheetId`, `sheets.properties.title`) |
| 값 읽기 | `get_values` |
| 값 쓰기 | `update_values` |
| 끝에 줄 붙이기 | `append_values` |
| 탭 만들기, 머리 고정, 굵게, 열 너비, 탭 색, 줄 끼워 넣기 | `update_spreadsheet` (요청 여러 개를 한 번에) |

새 스프레드시트를 만드는 도구가 없으면 사용자에게 빈 스프레드시트를 하나 만들어 주소를 달라고 한다. 주소의 `/d/`와 `/edit` 사이가 스프레드시트 ID다.

### 범위 쓰는 법

- 탭 이름은 작은따옴표로 감싼다: `'기능명세서'!A1:P1`, `'변경 이력'!A2:H`. 띄어쓰기나 괄호가 있으면 따옴표가 없을 때 범위를 못 읽는다.
- 기능명세서 탭은 A~P(16열), 변경 이력 탭은 A~H(8열).
- 읽은 값 배열의 0번이 1행(머리)이다. 배열의 i번째 줄은 시트의 i+1행이다. 끝의 빈 칸은 빠져서 올 수 있으니 짧은 줄은 빈 칸으로 채워 비교한다.

### 처음 만들 때

1. 탭 목록을 읽는다. "기능명세서"·"변경 이력"이 이미 있으면 만들지 않는다. 비슷한 이름(예: "기능 명세")이 있으면 그것을 쓸지 사용자에게 묻는다.
2. 탭을 만든다: `update_spreadsheet`에 `{"addSheet": {"properties": {"title": "기능명세서"}}}`. 답에 나온 sheetId를 적어 두거나 탭 목록을 다시 읽는다.
3. 머리 행을 쓴다: `'기능명세서'!A1:P1`에 열 16개, `'변경 이력'!A1:H1`에 열 8개.
4. 서식을 한 번에 맞춘다(아래 요청 예시. sheetId는 실제 값으로).
5. 값을 쓴다(아래 "행 쓰기").

서식 요청 예시(기능명세서 탭, sheetId 123):

```json
[
  {"updateSheetProperties": {
    "properties": {"sheetId": 123,
      "gridProperties": {"frozenRowCount": 1},
      "tabColorStyle": {"rgbColor": {"red": 0.20, "green": 0.66, "blue": 0.33}}},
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
    "properties": {"pixelSize": 110}, "fields": "pixelSize"}}
]
```

`updateDimensionProperties`는 열마다 하나씩 더한다. 권하는 너비(픽셀):

| 열 | 너비 | 열 | 너비 |
|---|---|---|---|
| ID | 110 | 우선순위 | 70 |
| 영역 | 70 | 상태 | 90 |
| 화면 | 100 | 배포 빌드 | 90 |
| 기능 | 160 | 관련 이벤트 | 180 |
| 요구사항 | 280 | QA | 120 |
| 세부 규칙 | 280 | 근거 | 180 |
| 예외 | 240 | 비고 | 220 |
| 경계 | 240 | | |
| 수용 기준 | 380 | | |

변경 이력 탭: 날짜 100, FR ID 110, 무엇이 200, 전 240, 후 240, 이유 260, 근거 180, 배포 빌드 90.

### 행 쓰기 (기능명세서 탭)

1. 옮길 값을 뽑는다: `python3 <이 스킬 폴더>/scripts/spec_rows.py <md> --release --json`. 사람이 시트에 적은 요청 행을 md 내용으로 쓰려면 `--ids`로 그 ID를 더한다.
   - "기능명세서" 배열은 쓸 행이다.
   - "그대로 둘 행"의 ID는 배포된 뒤 고치는 중인 행이다. 시트의 그 행은 옛(배포된) 내용 그대로 두고 쓰지도 지우지도 않는다. 시트에 그 ID가 아직 없으면(처음 만드는 시트) 변경 이력의 "전" 값으로 배포된 내용을 되살려 한 행을 쓴다.
2. 탭 목록을 다시 읽어 탭 이름과 sheetId를 확인한다.
3. `'기능명세서'!A1:P`를 모두 읽는다. 머리 행이 열 16개 순서와 같은지 본다. 다르면(사람이 열을 끼워 넣었으면) 쓰지 않고 사용자에게 알린다.
4. ID 열(A)로 지도를 만든다: ID → 행 번호.
5. 바꿀 행마다:
   - 시트에 있는 ID면 그 행의 지금 값을 새 값과 견준다. md에 없는 글(사람이 적은 메모, 요청)이 있으면 쓰기 전에 md로 옮기거나 사용자에게 묻는다.
   - 같으면 건너뛴다. 다르면 `'기능명세서'!A{행}:P{행}`에 쓴다.
   - 시트에 없는 ID는 모아서 끝에 붙인다(`append_values`, 또는 마지막 행 다음 범위에 `update_values`).
   - 시트에는 있는데 쓸 행에 없는 ID(그대로 둘 행, 사람이 적은 요청 행)는 건드리지 않는다.
6. 같은 범위를 다시 읽어, 쓴 행마다 A열의 ID가 맞는지와 값이 md와 같은지 본다.
7. 날짜·버전처럼 생긴 글이 숫자나 날짜로 바뀌지 않았는지 본다(예: `1.10`이 `1.1`로). 바뀌었으면 그 칸만 글자로 다시 쓴다.

행이 아주 많아 한 행씩 쓰기가 어렵다면 탭 전체를 한 번에 다시 써도 된다. 그때 새로 쓸 표는 이렇게 만든다: 쓸 행은 스크립트 값, 그대로 둘 행과 시트에만 있는 행은 **방금 읽은 시트의 그 행 값 그대로**. md 값으로 채우면 배포되지 않은 내용이 시트에 올라가거나 배포된 행이 사라진다. 쓴 뒤 다시 읽어 줄 수와 ID 열을 견주고, 그대로 둘 행과 요청 행이 옛 값 그대로 남았는지 꼭 본다.

### 행 쓰기 (변경 이력 탭)

변경 이력은 덧붙이기만 한다. 이미 있는 줄은 고치지 않는다.

1. `'변경 이력'!A1:H`를 읽는다.
2. md의 변경 이력 가운데 배포 빌드가 적힌 줄(스크립트가 낸 줄)에서, 시트에 아직 없는 줄을 고른다. 날짜 + FR ID + 무엇이 세 칸이 같으면 같은 줄로 본다.
3. 새 줄이 위로 가야 하므로 머리 행 바로 아래에 그 수만큼 빈 줄을 끼운다: `{"insertDimension": {"range": {"sheetId": 456, "dimension": "ROWS", "startIndex": 1, "endIndex": 1 + 새 줄 수}, "inheritFromBefore": false}}`.
4. `'변경 이력'!A2:H{1 + 새 줄 수}`에 md와 같은 순서(새것이 위)로 쓴다.
5. 다시 읽어 맨 위 줄들이 맞는지, 그 아래 옛 줄이 그대로인지 본다.

## Google 시트 도구가 없을 때: xlsx나 CSV

```sh
# xlsx: 탭마다 시트 하나, 머리 행 굵게·고정, 열 너비, 줄바꿈, 초록 탭
python3 <이 스킬 폴더>/scripts/spec_rows.py 기능명세.md --release --xlsx 기능명세서.xlsx

# CSV: 탭마다 한 파일(엑셀에서 한글이 깨지지 않게 BOM을 붙인다)
python3 <이 스킬 폴더>/scripts/spec_rows.py 기능명세.md --release --csv 내보내기
```

- xlsx는 openpyxl이 필요하다. 없으면 스크립트가 멈추고 알려 준다. 그때는 사용자에게 "openpyxl을 설치할까요, CSV로 낼까요?"를 묻는다. 묻지 않고 설치하지 않는다.
- 같은 파일(또는 같은 CSV 폴더)에 다시 낼 때 스크립트는 이전 파일과 합친다.
  - 그대로 둘 행(배포된 뒤 고치는 중)은 이전 파일의 옛 내용을 가져온다. 이전 파일에 없으면 md의 지금 내용을 넣고 알리므로, 그 행은 변경 이력의 "전" 값으로 되살려 고친다.
  - 이전 파일에만 있는 행(사람이 더한 요청 행 등)은 지우지 않고 끝에 두고 알린다. 알림이 나오면 그 행을 md로 옮길지 본다.
  - xlsx는 기능명세서·변경 이력 두 탭만 새로 쓰고 다른 탭(이벤트, QA 등)은 그대로 둔다.
- 사람이 파일의 칸을 고친 것은 합치기에서 md 값으로 덮인다(쓸 행). 다시 내기 전에 사람이 고친 칸이 있는지 물어 md로 먼저 옮긴다.
- 변경 이력은 기본으로 배포 빌드가 적힌 줄만 나온다. 개발 중인 변경까지 보이고 싶다는 요청이 있을 때만 `--history-all`.
- 만든 뒤 파일 경로와, 탭마다 몇 줄인지 보고한다.
