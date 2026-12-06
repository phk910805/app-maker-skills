# 시트에 쓰는 법 (이벤트 탭 셋)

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

새 스프레드시트를 만드는 도구가 없으면 사용자에게 빈 스프레드시트를 하나 만들어 주소를 달라고 한다. 주소의 `/d/`와 `/edit` 사이가 스프레드시트 ID다. 기능명세서·QA 시트와 같은 파일에 탭으로 더해도 된다.

### 범위 쓰는 법

- 탭 이름은 작은따옴표로 감싼다: `'이벤트'!A1:I`, `'이벤트 프로퍼티'!A1:F`, `'이벤트 공통 프로퍼티'!A1:D`.
- 읽은 값 배열의 0번이 1행(머리)이다. 배열의 i번째 줄은 시트의 i+1행이다. 끝의 빈 칸은 빠져서 올 수 있으니 짧은 줄은 빈 칸으로 채워 비교한다.

### 처음 만들 때

1. 탭 목록을 읽는다. 같은 이름의 탭이 있으면 만들지 않는다. 비슷한 이름(예: "프로퍼티")이 있으면 그것을 쓸지 사용자에게 묻는다.
2. 탭을 만든다: `update_spreadsheet`에 `{"addSheet": {"properties": {"title": "이벤트"}}}` 같은 요청 셋.
3. 머리 행을 쓴다.
4. 서식을 맞춘다. 탭마다 아래 요청(sheetId와 열 수는 탭에 맞게).

```json
[
  {"updateSheetProperties": {
    "properties": {"sheetId": 123,
      "gridProperties": {"frozenRowCount": 1},
      "tabColorStyle": {"rgbColor": {"red": 0.26, "green": 0.52, "blue": 0.96}}},
    "fields": "gridProperties.frozenRowCount,tabColorStyle"}},
  {"repeatCell": {
    "range": {"sheetId": 123, "startRowIndex": 0, "endRowIndex": 1},
    "cell": {"userEnteredFormat": {"textFormat": {"bold": true}}},
    "fields": "userEnteredFormat.textFormat.bold"}},
  {"repeatCell": {
    "range": {"sheetId": 123, "startRowIndex": 1, "startColumnIndex": 0, "endColumnIndex": 9},
    "cell": {"userEnteredFormat": {"wrapStrategy": "WRAP", "verticalAlignment": "TOP"}},
    "fields": "userEnteredFormat.wrapStrategy,userEnteredFormat.verticalAlignment"}},
  {"updateDimensionProperties": {
    "range": {"sheetId": 123, "dimension": "COLUMNS", "startIndex": 0, "endIndex": 1},
    "properties": {"pixelSize": 200}, "fields": "pixelSize"}}
]
```

권하는 너비(픽셀):

- 이벤트: 이벤트 200, 범주 60, 설명 200, 언제 찍히나 260, 프로퍼티 220, 상태 80, 배포 빌드 90, 추가한 날 100, 비고 220
- 이벤트 프로퍼티: 이벤트 200, 프로퍼티 180, 형 60, 필수 60, 허용 값 240, 설명 300
- 이벤트 공통 프로퍼티: 프로퍼티 200, 형 60, 허용 값 200, 설명 360

### 행 쓰기

1. 옮길 값을 뽑는다(SKILL.md "배포 때 맞추기"의 명령).
2. 탭 목록을 다시 읽어 탭 이름과 sheetId를 확인한다.
3. 탭마다 전부 읽는다. 머리 행이 기대한 열 순서와 같은지 본다. 다르면 쓰지 않고 사용자에게 알린다.
4. 키 열로 지도를 만든다: 이벤트 탭은 A열(이벤트), 이벤트 프로퍼티 탭은 A열+B열(이벤트, 프로퍼티), 공통 탭은 A열(프로퍼티) → 행 번호.
5. 바꿀 행마다:
   - 시트에 있는 키면 그 행의 지금 값을 새 값과 견준다. md에 없는 글(사람이 적은 메모, 요청)이 있으면 쓰기 전에 md로 옮기거나 사용자에게 묻는다.
   - 같으면 건너뛴다. 다르면 그 행 범위(예: `'이벤트'!A{행}:I{행}`)에 쓴다.
   - 시트에 없는 키는 모아서 끝에 붙인다.
   - 시트에는 있는데 md 결과에 없는 키는 지우지 않는다. md에서 그 이벤트의 상태가 "뺌"이면 상태 칸만 고치고, md에 아예 없으면 사람이 시트에 적은 요청일 수 있으니 md로 옮길지 묻는다.
6. 같은 범위를 다시 읽어, 쓴 행마다 키 열이 맞는지와 값이 md와 같은지 본다.
7. 날짜·버전처럼 생긴 글이 숫자나 날짜로 바뀌지 않았는지 본다. 바뀌었으면 그 칸만 글자로 다시 쓴다.

"그대로 둘 행"으로 나온 키(배포된 뒤 고치는 중)는 시트의 그 행을 옛 내용 그대로 두고 쓰지도 지우지도 않는다. 시트에 그 키가 아직 없으면(처음 만드는 시트) 배포된 때의 정의를 개발 담당에게 확인해 쓴다.

행이 아주 많아 한 행씩 쓰기 어렵다면 탭 전체를 한 번에 다시 써도 된다. 그때 새로 쓸 표는 쓸 줄은 스크립트 값, 그대로 둘 행과 시트에만 있는 행은 **방금 읽은 시트의 그 행 값 그대로**로 만든다. md 값으로 채우면 배포되지 않은 정의가 올라가거나 배포된 행이 사라진다. 쓴 뒤 다시 읽어 줄 수와 키 열을 견준다.

## Google 시트 도구가 없을 때: xlsx나 CSV

```sh
# xlsx: 탭 셋, 머리 행 굵게·고정, 열 너비, 줄바꿈, 파랑 탭
python3 <이 스킬 폴더>/scripts/mdtable.py 텍소노미.md \
  --tab "이벤트=이벤트,범주" --tab "이벤트 프로퍼티=이벤트,프로퍼티" --tab "이벤트 공통 프로퍼티=프로퍼티,형" \
  --key "이벤트 프로퍼티=이벤트,프로퍼티" --where "상태=배포됨,꺼짐(보류),뺌" --keep-if "배포 빌드" \
  --unreleased "(개발 중)" --link "이벤트 프로퍼티.이벤트=이벤트.이벤트" \
  --xlsx 텍소노미.xlsx \
  --color "이벤트=4285F4" --color "이벤트 프로퍼티=4285F4" --color "이벤트 공통 프로퍼티=4285F4"

# CSV: 같은 거르기에 --xlsx 대신 --csv 폴더
```

- xlsx는 openpyxl이 필요하다. 없으면 스크립트가 멈추고 알려 준다. 사용자에게 "openpyxl을 설치할까요, CSV로 낼까요?"를 묻는다. 묻지 않고 설치하지 않는다.
- 같은 파일(또는 같은 CSV 폴더)에 다시 낼 때 스크립트는 이전 파일과 합친다. 그대로 둘 행은 이전 파일의 옛 내용을 가져오고(없으면 md 내용을 넣고 알린다), 이전 파일에만 있는 행은 지우지 않고 끝에 두고 알린다. xlsx는 주어진 탭만 새로 쓰고 다른 탭은 그대로 둔다.
- 사람이 파일의 칸을 고친 것은 합치기에서 md 값으로 덮인다(쓸 줄). 다시 내기 전에 고친 칸이 있는지 물어 md로 먼저 옮긴다.
- 만든 뒤 파일 경로와 탭마다 몇 줄인지 보고한다.
