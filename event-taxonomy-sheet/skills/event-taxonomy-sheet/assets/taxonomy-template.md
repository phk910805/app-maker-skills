# 이벤트 텍소노미 — 책갈피

> 이 문서가 이벤트 텍소노미의 정본이다. 개발 중 바뀌는 것은 여기에만 적고, 시트 "이벤트"·"이벤트 프로퍼티"·"이벤트 공통 프로퍼티" 탭은 빌드가 나갈 때 한 번에 맞춘다.
> 아래 내용은 독서 기록 앱 "책갈피"를 예로 든 것이다. 예시의 시간표: 1.2 (14) 배포 2026-03-12, 1.3 (15) 배포 2026-04-02, 지금 개발 중인 것은 1.4.

## 쓰는 법

- 일어난 일 하나 = 한 줄. 줄에는 이벤트 이름, 그 이벤트의 프로퍼티, 공통 프로퍼티가 함께 실린다.
- 이벤트 이름은 snake_case `대상_동사과거형`(예: `book_added`). 약어를 쓰지 않는다.
- 프로퍼티 이름은 앱 전체에서 한 가지 뜻만. 같은 개념은 어느 이벤트에서나 같은 이름.
- 허용 값은 닫힌 목록으로 적는다. 자유 글은 받지 않는다.
- 개인정보(이름·이메일·전화번호·정확한 위치·광고 식별자·사용자가 직접 쓴 글)는 넣지 않는다.
- "하루 요약"과 "처음 한 번"은 이벤트로 만들지 않는다. 쌓인 줄에서 나중에 뽑는다.
- 상태: 설계 / 개발 중 / 배포됨 / 꺼짐(보류) / 뺌. 배포된 이벤트를 고치면 "개발 중"으로 돌리고 배포 빌드는 그대로 둔다(시트는 다음 배포까지 옛 내용).
- 아직 안 나간 프로퍼티는 설명 앞에, 아직 안 나간 값은 그 값 끝에 `(개발 중)`을 붙여 두고 배포 때 지운다.

## 이벤트

| 이벤트 | 범주 | 설명 | 언제 찍히나 | 프로퍼티 | 상태 | 배포 빌드 | 추가한 날 | 비고 |
|---|---|---|---|---|---|---|---|---|
| `app_opened` | 시스템 | 앱을 켬 | 앱이 앞으로 올 때마다(처음 켤 때 포함) |  | 배포됨 | 1.2 (14) | 2026-02-20 | 설치 뒤 처음 켠 때는 따로 찍지 않고 설치마다 가장 이른 줄로 뽑는다 |
| `library_viewed` | 화면 | 서재 화면을 봄 | 서재 화면이 나타날 때마다 | book_count_bucket | 배포됨 | 1.2 (14) | 2026-02-20 |  |
| `book_added` | 완료 | 책이 서재에 들어감 | 저장이 성공했을 때(버튼을 누를 때가 아니라) | book_source | 배포됨 | 1.2 (14) | 2026-02-20 |  |
| `reading_logged` | 완료 | 읽은 쪽수를 저장함 | 쪽수 저장이 성공했을 때 | pages_read, is_book_finished | 배포됨 | 1.2 (14) | 2026-02-20 |  |
| `goal_set` | 완료 | 독서 목표를 정하거나 바꿈 | 목표 저장이 성공했을 때 | goal_period, goal_books | 설계 |  | 2026-04-08 | 월간 목표 기능과 함께(1.4) |
| `paywall_viewed` | 화면 | 결제 화면을 봄 | 결제 화면이 나타날 때 | paywall_reason | 배포됨 | 1.2 (14) | 2026-02-20 |  |
| `subscription_purchased` | 완료 | 구독 결제가 끝남 | 스토어가 결제 성공을 알려 줄 때 | product, offer_type, paywall_reason | 배포됨 | 1.2 (14) | 2026-02-20 | 취소·실패는 찍지 않는다 |
| `notification_opened` | 시스템 | 알림을 눌러 앱을 엶 | 알림을 눌러 앱이 열렸을 때 | campaign_id | 개발 중 |  | 2026-04-09 | 알림 캠페인과 함께(1.4) |

## 이벤트 프로퍼티

| 이벤트 | 프로퍼티 | 형 | 필수 | 허용 값 | 설명 |
|---|---|---|---|---|---|
| `library_viewed` | `book_count_bucket` | 글자 | 필수 | 0, 1-4, 5-19, 20+ | 서재에 든 책 수의 구간. 구간으로 묶어야 비교하기 쉽다 |
| `book_added` | `book_source` | 글자 | 필수 | barcode, search, manual | 어떻게 넣었나: 바코드, 검색, 직접 입력 |
| `reading_logged` | `pages_read` | 수 | 필수 | 0 이상 정수 | 이번 기록으로 늘어난 쪽 수. 지난번보다 작게 적었으면 0 |
| `reading_logged` | `is_book_finished` | 참거짓 | 필수 | true, false | 이 기록으로 마지막 쪽에 닿았나 |
| `goal_set` | `goal_period` | 글자 | 필수 | monthly, yearly(개발 중) | 목표 기간 |
| `goal_set` | `goal_books` | 수 | 필수 | 1~30 정수 | 목표 권수 |
| `paywall_viewed` | `paywall_reason` | 글자 | 필수 | book_limit, goal(개발 중), settings | 결제 화면을 연 까닭: 무료 권수 한도, 목표 기능, 설정에서 직접 |
| `subscription_purchased` | `product` | 글자 | 필수 | monthly, yearly | 산 상품 |
| `subscription_purchased` | `offer_type` | 글자 | 필수 | none, trial, code | 할인 없음, 무료 체험, 할인 코드 |
| `subscription_purchased` | `paywall_reason` | 글자 | 선택 | book_limit, goal(개발 중), settings | 결제 화면에서 샀으면 그 화면을 연 까닭. `paywall_viewed`와 같은 이름·같은 값 |
| `notification_opened` | `campaign_id` | 글자 | 필수 | first_log_nudge, goal_restart | 어느 알림인가. 값은 CRM 캠페인마다 정해 둔 이름 |

## 이벤트 공통 프로퍼티

모든 줄에 앱이 자동으로 붙이는 그 순간의 상태. 이벤트마다 따로 적지 않는다.

| 프로퍼티 | 형 | 허용 값 | 설명 |
|---|---|---|---|
| `install_id` | 글자 | 무작위 UUID | 설치할 때 만든 무작위 번호. 앱을 지우면 새로 만든다. 사람이나 기기를 알아낼 수 없다 |
| `seq` | 수 | 1부터 | 설치마다 하나씩 오르는 순번. 같은 줄이 두 번 와도 거를 수 있고, 시각이 같아도 순서가 남는다 |
| `occurred_at` | 시각 | ISO 8601, 시간대 포함 | 기기에서 일이 일어난 시각 |
| `platform` | 글자 | ios, android | 운영체제 |
| `app_version` | 글자 | 예: 1.2 | 앱 버전 |
| `build` | 글자 | 예: 14 | 빌드 번호 |
| `os_version` | 글자 | 예: 18.2 | 운영체제 버전 |
| `subscription_status` | 글자 | free, monthly, yearly | 그 순간의 구독 상태 |
| `notification_permission` | 글자 | allowed, denied, undecided | 그 순간의 알림 권한 |
| `camera_permission` | 글자 | allowed, denied, undecided | 그 순간의 카메라 권한(바코드 스캔) |

## 이벤트로 만들지 않고 뽑는 것

| 보고 싶은 것 | 뽑는 법 |
|---|---|
| 설치 뒤 처음 켠 시각 | 설치마다 `app_opened`의 가장 이른 `occurred_at` |
| 첫 책을 넣은 시각 | 설치마다 `book_added`의 가장 이른 `occurred_at` |
| 하루에 기록한 쪽 수 | 설치·날짜마다 `reading_logged`의 `pages_read` 합 |
| 결제 화면에서 구독까지 | 같은 설치의 `paywall_viewed` 뒤 `subscription_purchased`, `paywall_reason`별로 |
| 알림을 받고 다시 읽은 비율 | `notification_opened` 뒤 3일 안에 `reading_logged`가 있는 설치 ÷ `notification_opened`가 있는 설치 |
