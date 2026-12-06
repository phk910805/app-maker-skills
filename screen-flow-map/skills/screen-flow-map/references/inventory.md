# 전수 목록과 coverage.tsv

"빠진 화면"은 기준이 있어야 찾는다. 기준은 코드에서 뽑은 전수 목록이고, 그 목록이 곧 `coverage.tsv`다. 행 하나 = 앱이 보여 줄 수 있는 것 하나.

## 1. 무엇을 셀까 — 분류와 id 앞 글자

| 앞 글자 | 분류 | 예(책갈피) |
|---|---|---|
| S | 화면(한 화면 전체. 같은 화면의 다른 상태는 소문자 꼬리: `S2b`) | 서재, 책 검색, 책 상세, 설정 |
| M | 시트·모달(화면 위에 올라오는 판) | 정렬 시트, 쪽수 입력 시트 |
| A | 앱이 띄우는 알림창·확인창·메뉴 | "이 책을 지울까요?", 더보기 메뉴 |
| T | 토스트·스낵바 | "서재에 담았어요", "되돌리기" 스낵바 |
| C | 카드·뱃지·배너·줄(상태에 따라 나타나는 화면 조각) | 독서 목표 진행 막대, 새 기능 뱃지 |
| E | 빈 화면 | 빈 서재, 검색 결과 없음 |
| L | 진행·대기 | 불러오는 중, 동기화 중 |
| X | 오류·막힘 안내 | 인터넷 끊김, 결제 실패 |
| PM | OS가 띄우는 권한 창(기능 명세의 우선순위 P1·P2와 헷갈리지 않게 두 글자) | 알림 권한, 카메라 권한(바코드 찍기) |
| O | 앱 밖 화면(스토어 결제창, 공유 시트, 푸시 알림, 위젯) | 구독 결제창, 독서 알림 |

- 번호는 분류 안에서 1부터. **한 번 준 id는 바꾸지 않는다.** QA 항목·명세·페이지 칩이 그 id를 가리킨다. 없어진 것의 id는 비워 두고 다시 쓰지 않는다.
- 여러 화면에 똑같이 뜨는 창·토스트는 대표 하나에만 행을 두고 note에 "다른 화면에서도"라고 적는다.
- 영역 이름을 넣은 번호(예: `LB-01` 서재, `LB-01.1` 서재 위의 시트)를 따로 쓰고 싶으면 열을 하나 더해도 된다(`check.mjs`는 모르는 열을 무시한다). 그때도 한 번 준 번호는 바꾸지 않는다.
- 꺼진 기능, 개발 전용 화면은 넣지 않거나 status `skip`에 까닭을 note로 둔다.

## 2. 코드에서 찾는 곳

화면 파일만 보면 창·토스트·오류 글을 놓친다. 아래를 함께 본다. 검색 결과를 그대로 믿지 말고 열어서 "사용자에게 실제로 보이는가"를 판정한다.

| 무엇 | iOS(SwiftUI·UIKit) | Android(Compose·View) | 웹(React 등) |
|---|---|---|---|
| 화면 | `struct …: View`, 내비게이션 목적지, `UIViewController` | `@Composable fun …Screen`, NavHost 목적지, `Activity`·`Fragment` | 라우트 정의, 페이지 컴포넌트 |
| 시트·모달 | `.sheet(`, `.fullScreenCover(`, `.popover(` | `ModalBottomSheet`, `Dialog(` | `<Dialog`, `<Modal`, `<Drawer` |
| 알림창·메뉴 | `.alert(`, `.confirmationDialog(`, `Menu {`, `UIAlertController` | `AlertDialog(`, `DropdownMenu` | `confirm(`, `<AlertDialog`, `<Menu` |
| 토스트·스낵바 | 직접 만든 토스트 함수·모디파이어 이름으로 | `Toast.makeText`, `Snackbar`, `SnackbarHostState.showSnackbar` | `toast(`, `enqueueSnackbar(` |
| 빈 화면 | `ContentUnavailableView`, `isEmpty` 분기 | `isEmpty()` 분기, 빈 상태 컴포저블 | `length === 0` 분기, `<Empty` |
| 진행 | `ProgressView`, `isLoading` | `CircularProgressIndicator`, `LinearProgressIndicator` | `<Spinner`, `isLoading` |
| 오류 글 | `catch` 뒤 사용자에게 보이는 글, 오류 enum의 설명 | 같음 | 오류 경계, `catch` 뒤 글 |
| 권한 창 | `requestAuthorization`, `Info.plist`의 `…UsageDescription` | `requestPermissions`, `ActivityResultContracts.RequestPermission` | `Notification.requestPermission`, `getUserMedia` |
| 앱 밖 | 결제(`Product.purchase`), 공유(`ShareLink`), 알림 내용, 위젯 | 결제(Billing), 공유 인텐트, 알림 채널, 위젯 | 결제 리디렉트, 웹 푸시 |

맞춰 보기: 문자열 파일(`Localizable.strings`·`.xcstrings`, `strings.xml`, i18n JSON)의 키 목록을 훑으면 토스트·오류 글처럼 코드 검색에서 놓친 것이 드러난다. 문자열 하나하나가 행이 되는 것은 아니고, "이 글이 뜨는 상태"가 행이다.

행마다 근거로 `code` 열에 그 글이나 분기가 있는 파일을 적는다. 여러 파일이면 쉼표로. 줄 번호(`LibraryScreen.tsx:120`)를 붙여도 `check.mjs`는 떼고 읽는다.

## 3. coverage.tsv 열

탭으로 나눈 글. 머리 줄은 아래 여덟 열을 이 이름 그대로 둔다(순서는 바꿔도 되고 열을 더해도 된다). `#`로 시작하는 줄은 주석.

| 열 | 뜻 | 적는 법 |
|---|---|---|
| `id` | 위 분류의 id | `S2`, `T1`. 겹치면 오류 |
| `name` | 사람이 부르는 이름 | "서재", "토스트 '서재에 담았어요'" |
| `code` | 근거 코드 파일 | 저장소 기준 경로나 파일 이름. 쉼표로 여럿 |
| `status` | 페이지에 어떻게 있나 | 아래 4절 |
| `case` | 이 행이 나오는 페이지 경우 id | `first-run,add-book`. 페이지에 없는 id면 오류 |
| `image` | 페이지가 쓰는 그림 이름(`img/` 아래) | `15-library.jpg`. 상태별로 여럿이면 쉼표로 |
| `captured_build` | 캡처한 빌드의 git 태그·커밋 | `v1.3`. 낡음 판정에 쓴다 |
| `note` | 상태 설명, 코드와 어긋난 곳, 찍는 법 | "상태 b 빈 서재", "기기에서만" |

## 4. status

| 값 | 뜻 | 다음 할 일 |
|---|---|---|
| `capture` | 실제 캡처가 페이지에 있다 | `image` 파일이 `img/`에 있어야 한다(없으면 오류) |
| `drawn` | 그린 화면(`W`·`D`)으로만 있다 | 캡처로 바꾼다 |
| `text` | 선 글, 캡션, 화면 밖 글(`V`)로만 있다 | 캡처로 바꾼다 |
| `none` | 그림이 없다 | `case`가 있으면 "자리 있음"(찍기만), 없으면 "페이지에도 없음"(가지부터) |
| `skip` | 일부러 뺀 것(꺼진 기능, 개발 전용) | note에 까닭 |

끝난 기준: `skip`을 뺀 모든 행이 `capture`. 처음에는 none이 많아도 괜찮다. 숫자가 보여야 줄일 수 있다. 첫 표를 만든 날의 상태별 수를 진행 기록에 남겨 두면 배포마다 얼마나 줄었는지 보인다.

## 5. 낡음

캡처는 맞았어도 그 뒤 코드가 바뀌면 낡는다. `check.mjs`는 `captured_build`가 git 태그·커밋이면 `git log <captured_build>..HEAD -- <code 파일>`로 그 뒤 바뀐 커밋이 있는지 보고 "낡음"으로 알린다. 낡았다고 꼭 다시 찍는 것은 아니다. 열어 보고 글·모양이 그대로면 `captured_build`만 올린다.

`captured_build`가 태그가 아니면(예: "1.3 (15)") 판정 못 함으로 나온다. 빌드마다 git 태그를 다는 습관이 없으면 커밋 해시를 적는다.

## 6. 처음 조사 순서

1. 화면(S)부터 뽑아 영역별로 나눈다.
2. 영역마다 화면 파일과 그 화면이 부르는 파일에서 M·A·T·C·E·L·X를 뽑는다.
3. PM·O는 권한 요청 코드, 결제·공유·알림 코드에서 뽑는다.
4. 문자열 파일로 맞춰 본다.
5. 이미 페이지가 있으면 행마다 페이지에서 찾아 status를 정한다. 없으면 모두 `none`으로 시작한다.
6. `check.mjs`로 상태별 수를 본다. 이 수가 첫 기준선이다.

여럿이 나눠 조사할 때는 "열·id 앞 글자·status 값"을 먼저 정해 주고, 합칠 때 id가 겹치지 않게 영역마다 번호 대역을 나눠 준다(예: 서재 S1~S19, 검색 S20~S39).
