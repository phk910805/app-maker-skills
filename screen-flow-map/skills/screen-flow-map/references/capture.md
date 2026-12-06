# 찍기

원칙은 하나다. **목록을 먼저 만들고, 묶음으로 한 번에 찍는다.**

## 1. 묶음 나누기

`check.mjs`의 "캡처 예정" 목록이 이미 둘로 나뉘어 나온다(`I(…, {device:true})`가 기기 묶음).

| 묶음 | 무엇 | 언제 |
|---|---|---|
| 시뮬레이터 묶음 | 실행 인자·딥 링크·URL로 띄울 수 있는 화면. 시뮬레이터, 에뮬레이터, 브라우저 | 목록이 생기면 바로, 한 번에 |
| 기기 묶음 | OS 권한 창, 스토어 결제창, 푸시 알림, 카메라 같은 하드웨어, 시뮬레이터에서 안 되는 분석 결과 | 기기를 연결할 때 모아서 |

찍을 사람에게 넘기는 목록은 이런 꼴이면 된다.

| 파일 이름 | 화면 | 띄우는 법 | 묶음 |
|---|---|---|---|
| `15-search-empty.jpg` | 책 검색 (결과 없음) | 실행 인자 `-showScreen search -query zzz` | 시뮬레이터 |
| `15-toast-added.jpg` | 토스트 "서재에 담았어요" | `-showToast "서재에 담았어요"` | 시뮬레이터 |
| `15-os-notify-permission.jpg` | 알림 권한 창 | 앱을 지우고 새로 깔고 "시작하기" | 기기 |

## 2. 상태를 바로 띄우는 길(개발 담당)

손으로 눌러 가며 상태를 만들면 느리고 다시 하기 어렵다. 개발 빌드에서만 동작하는 실행 인자나 딥 링크를 만들어 두면 화면 하나가 명령 한 줄이 된다.

- 화면 바로 열기: `-showScreen <이름>`
- 가짜 데이터: `-fakeBooks 20`(무료 한도에 걸린 상태), `-emptyLibrary 1`
- 짧게 떴다 사라지는 것: **글을 받아 바로 띄우는 인자 하나**(`-showToast "<글>"`, `-showError offline`)로 토스트·오류 글 대부분을 찍는다. 사라지지 않게 그 인자일 때는 계속 띄워 두면 찍기 쉽다.
- 진행 중: 일부러 느리게 하는 인자(`-slowNetwork 5`)로 진행 화면이 머물게 한다.
- 가짜 결제·서버: 결제·서버 응답을 흉내 내는 인자로 결과 화면을 띄운다.

인자 목록은 코드 한곳(예: 디버그 라우터의 주석)에 모아 두고, 위 넘김 목록의 "띄우는 법" 열에 그대로 적는다. 출시 빌드에서는 동작하지 않게 막는다.

플랫폼별로 넘기는 법:

- iOS 시뮬레이터: `xcrun simctl launch <기기> <번들 id> -showScreen search`(앱에서는 `ProcessInfo.processInfo.arguments`나 `UserDefaults`로 읽는다). 딥 링크는 `xcrun simctl openurl <기기> "<스킴>://search"`.
- Android: `adb shell am start -n <패키지>/<액티비티> --es showScreen search`(인텐트 extra로 읽는다). 딥 링크는 `adb shell am start -a android.intent.action.VIEW -d "<스킴>://search"`.
- 웹: 주소의 쿼리(`?state=search-empty`)나 라우트. 컴포넌트 카탈로그(스토리북 등)가 이미 있으면 그 상태를 그대로 쓴다.

## 3. 찍는 명령

- iOS 시뮬레이터: `xcrun simctl io <기기> screenshot out.png`
  - 상태 표시줄 고정: `xcrun simctl status_bar <기기> override --time 9:41 --batteryState charged --batteryLevel 100`
  - 다크 모드: `xcrun simctl ui <기기> appearance dark`
  - 권한 창을 다시 띄우려면: `xcrun simctl privacy <기기> reset all <번들 id>`
  - 데모 사진 넣기: `xcrun simctl addmedia <기기> <파일들>`
- Android(에뮬레이터·기기): `adb exec-out screencap -p > out.png`
  - 상태 표시줄 고정: 시스템 데모 모드(`adb shell settings put global sysui_demo_allowed 1` 뒤 데모 브로드캐스트)
  - 권한·첫 실행 다시: `adb shell pm clear <패키지>`(앱 데이터가 모두 지워진다)
- 웹: 브라우저 개발자 도구의 화면 캡처(Chrome은 명령 메뉴의 "Capture screenshot"), 또는 프로젝트에 이미 있는 Playwright 같은 도구의 `page.screenshot()`. 창 크기를 늘 같게 둔다.
- iOS 실기기: 기기에서 찍어 옮기거나, 이미 쓰고 있는 기기 조작 도구가 있으면 그것으로. 새 도구를 깔아야 하면 먼저 묻는다.

## 4. 이름과 크기

- 이름: `<빌드>-<화면>.jpg`(예: `15-library-empty.jpg`). 소문자와 하이픈. OS·스토어 화면은 `os-`를 붙이면 묶음을 나누기 쉽다(`15-os-notify-permission.jpg`).
- **새 캡처는 늘 새 이름.** 굳힌 버전이 옛 이름을 가리키고 있을 수 있다. 빌드 번호를 앞에 붙이면 자연히 겹치지 않는다.
- 크기: 페이지 칸 너비의 두 배쯤으로 줄인 JPEG(휴대폰이면 가로 414px 안팎, 품질 80). 원본 PNG를 그대로 두면 페이지가 무거워지고 게시 용량을 금방 채운다.
  - macOS: `sips --resampleWidth 414 -s format jpeg -s formatOptions 80 in.png --out 15-library.jpg`
  - ImageMagick이 이미 있으면: `magick in.png -resize 414x -quality 80 15-library.jpg`
- 기본 한 벌은 라이트 모드·기본 글자 크기로 맞춘다. 다크나 큰 글자를 따로 보여야 하면 다른 이름(`15-library-dark.jpg`)으로 두고 같은 칸의 설명에 적는다.

## 5. 데모 데이터와 개인 정보

- 찍기 전용 데모 기기(시뮬레이터 하나)와 데모 계정, 데모 데이터(책 목록, 사진)를 정해 두고 그것으로만 찍는다. 다시 만들 수 있게 넣는 법을 적어 둔다.
- 개인 기기로 찍어야 하는 기기 묶음은 개인 데이터가 안 보이는 화면만 찍는다(권한 창, 결제창). 알림 배너, 상태 표시줄의 이름, 사진첩이 보이면 쓰지 않는다.
- 찍은 뒤 한 장씩 훑어본다: 이름, 이메일, 전화번호, 사진, 위치, 다른 앱 알림. 하나라도 보이면 다시 찍는다.

## 6. 기기를 부탁할 때

기기 묶음은 사람 손이 든다. 부탁은 **언제·얼마나·왜**를 한 문장에 담는다.

> 내일 오전 중 iPhone을 20분만 연결해 주세요. 권한 창 3장과 결제창 2장은 시뮬레이터에서는 뜨지 않아 기기에서 찍어야 합니다.

끝나면 무엇을 찍었고 무엇이 남았는지(예: "결제창 1장은 테스트 계정 문제로 못 찍음")를 같은 자리에 적는다.

## 7. 찍은 뒤

1. `img/`에 넣는다.
2. 페이지의 `I()`가 그 이름을 가리키는지 본다(앞으로 쓸 이름을 미리 적어 두었다면 그대로 맞는다).
3. 표의 `status`를 `capture`로, `captured_build`를 이번 빌드의 git 태그로, `image`를 새 이름으로 고친다.
4. `check.mjs`를 돌려 "캡처 예정"이 줄었는지, "안 쓰임"이 없는지 본다(안 쓰임이 있으면 대개 이름 오타다).
