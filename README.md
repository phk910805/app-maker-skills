# app-maker-skills

혼자나 작은 팀으로 앱을 만들 때, 만들기 전에 무엇을 왜 만들지 맞추고, 기획·QA 문서를 어긋나지 않게 맞추고, 코드를 제대로 리뷰하고, 배포마다 무엇이 나갔는지 남기는 Claude 스킬 여덟 개입니다. 스킬마다 따로 설치할 수 있고, 한 번에 다 설치할 수도 있습니다.

예시는 모두 가상의 독서 기록 앱 "책갈피"로 듭니다.

## 들어 있는 것

| 스킬 | 하는 일 | 이럴 때 부릅니다 |
|---|---|---|
| `prd` | 기능을 만들지 정하기 전에 목표(누가 어떻게 달라지나)·된 사례와 안 된 사례·흐름도·결정 질문·성공 지표를 기능 하나에 md 하나로 씁니다. | "PRD 써줘", "이 기능 만들지 정리해줘" |
| `feature-spec-sheet` | 기능명세서를 요구사항 번호와 수용 기준(주어진 상황/할 때/그러면)으로 쓰고, 배포 때 시트로 옮깁니다. | "기능명세서 써줘", "요구사항 정리해줘" |
| `event-taxonomy-sheet` | 행동 기록 이벤트 이름·프로퍼티 규칙을 정해 텍소노미 시트로 관리합니다. | "이벤트 설계해줘", "텍소노미 정리해줘" |
| `crm-sheet` | CRM 캠페인·세그먼트·규칙·단계를 이벤트 이름으로 설계해 시트로 관리합니다. | "CRM 캠페인 짜줘", "푸시 알림 규칙 정리해줘" |
| `qa-sheet` | QA 항목을 md 정본에 쌓고, 배포 때 테스트 케이스 탭과 빌드별 결과 탭이 있는 QA 시트로 옮깁니다. | "QA 항목 추가해줘", "QA 시트 만들어줘" |
| `screen-flow-map` | 실제 화면 캡처를 선으로 이은 화면 흐름 페이지를 만들고, 빠진 화면을 찾고, 배포 버전마다 굳힙니다. | "화면 흐름 그려줘", "빠진 화면 찾아줘" |
| `fresh-review` | 대화를 모르는 새 리뷰어로 코드를 보고, 근거를 맞춰 보고, 검사를 다시 돌려 🟠 Major 0일 때만 넘기는 리뷰입니다. | "코드 리뷰해줘", "셀프 리뷰", "N번 PR 리뷰" |
| `release-notes` | 배포할 때마다 나간 수정을 한 건씩 왜·무엇을·어떻게·날짜 한 줄과 핵심 스크린샷으로 슬라이드 한 장에 남깁니다. | "릴리즈 노트", "이번 배포 정리", "업데이트 내역 슬라이드" |

## 여러 스킬을 함께 쓴다면

- 순서는 PRD → 기능명세서 → 이벤트 텍소노미 → QA입니다. `prd`의 끝 "넘기기"에 FR·이벤트·QA 후보가 나오고, 만들기로 정하면 `feature-spec-sheet`·`event-taxonomy-sheet`·`qa-sheet`가 그 후보를 각자의 정본으로 옮깁니다. PRD는 만들기 전 문서라 배포 때 옮길 시트가 없습니다.
- 개발하는 동안에는 저장소의 md 문서(또는 자료 파일)가 정본이고, 시트·페이지·슬라이드는 사용자 손에 나간 것만 보여 주는 판입니다.
- 배포 때는 각 스킬에 "배포 때 옮기기" 단계가 있습니다. "이번 배포로 기능명세서·텍소노미·CRM·QA 시트·화면 흐름 맞춰줘"처럼 한 번에 말하면 됩니다.
- `fresh-review`는 코드 쪽, `release-notes`는 배포 기록 쪽입니다. 둘 다 다른 스킬 없이 혼자 써도 됩니다. `fresh-review`의 이름이 `code-review`가 아닌 것은 Claude Code의 기본 명령과 겹치지 않게 하려는 것입니다.

## 설치

### Claude Code (권장, 자동 업데이트)

1. 마켓플레이스를 더합니다.

   ```
   /plugin marketplace add phk910805/app-maker-skills
   ```

2. 설치합니다. Claude Code는 한 번에 플러그인 하나씩 설치합니다.

   | 원하는 것 | 명령 |
   |---|---|
   | 전부 한 번에 | `/plugin install all@app-maker-skills` |
   | 하나만 | `/plugin install fresh-review@app-maker-skills` (여러 개면 한 줄씩) |

   [공식 문서](https://code.claude.com/docs/en/plugins/dependencies.md)에 따르면 묶음과 낱개를 겹쳐 설치해도 같은 스킬이 두 번 깔리지 않고, 이미 있는 것은 건너뜁니다.

3. 자동 업데이트를 한 번 켭니다: `/plugin` → Marketplaces → app-maker-skills → 자동 업데이트 켜기.
   - 직접 더한 마켓플레이스는 자동 업데이트가 기본으로 꺼져 있습니다.
   - [공식 문서](https://code.claude.com/docs/en/plugins/loading.md)에 따르면 켜 두면 세션의 첫 메시지 뒤 10분쯤에 새 판을 확인하고, 새 판이 있으면 "Plugin updated … Run /reload-plugins to apply"를 보입니다.
   - 새 판은 `/reload-plugins`를 치거나 Claude Code를 다시 켤 때 적용됩니다.

손으로 업데이트하려면 `/plugin marketplace update app-maker-skills`를 칩니다. 이 저장소는 버전 번호를 따로 두지 않습니다. 새 커밋이 올라오면 그것이 곧 새 판입니다.

### claude.ai

zip 하나에 스킬 하나입니다. 자동 업데이트는 없습니다.

1. 스킬 zip을 받습니다.
   - 하나씩: `https://github.com/phk910805/app-maker-skills/releases/latest/download/<스킬>.zip` (예: [fresh-review.zip](https://github.com/phk910805/app-maker-skills/releases/latest/download/fresh-review.zip))
   - 전부: [all-skills.zip](https://github.com/phk910805/app-maker-skills/releases/latest/download/all-skills.zip)을 받아 풀면 스킬 zip 여덟이 나옵니다. **풀어서 하나씩 올리세요.** `all-skills.zip`을 그대로 올리면 안 됩니다.
2. claude.ai의 설정 → Skills에서 zip을 올립니다.
3. [CHANGELOG.md](CHANGELOG.md)의 맨 위 항목(날짜나 차례)이 바뀌면 다시 받아 올립니다.

### 폴더 복사

GitHub의 Code → Download ZIP으로 저장소 전체를 받고, 쓰고 싶은 스킬의 `<스킬>/skills/<스킬>/` 폴더를 `~/.claude/skills/`에 복사합니다(한 프로젝트에서만 쓰려면 그 프로젝트의 `.claude/skills/`). 자동 업데이트는 없습니다.

```bash
cp -R fresh-review/skills/fresh-review ~/.claude/skills/
```

## 아티클에서 스킬 하나만 소개할 때

`releases/latest/download/` 링크는 늘 가장 새 판을 가리키므로, 글에 한 번 적어 두면 바꿀 필요가 없습니다. 아래를 복사해 `<스킬>`만 바꿔 쓰세요.

```markdown
**설치**
- Claude Code: `/plugin marketplace add phk910805/app-maker-skills` 뒤 `/plugin install <스킬>@app-maker-skills`
- claude.ai: [<스킬>.zip 받기](https://github.com/phk910805/app-maker-skills/releases/latest/download/<스킬>.zip) → 설정 → Skills에서 올리기
```

| 스킬 | Claude Code | claude.ai |
|---|---|---|
| `prd` | `/plugin install prd@app-maker-skills` | `https://github.com/phk910805/app-maker-skills/releases/latest/download/prd.zip` |
| `feature-spec-sheet` | `/plugin install feature-spec-sheet@app-maker-skills` | `https://github.com/phk910805/app-maker-skills/releases/latest/download/feature-spec-sheet.zip` |
| `event-taxonomy-sheet` | `/plugin install event-taxonomy-sheet@app-maker-skills` | `https://github.com/phk910805/app-maker-skills/releases/latest/download/event-taxonomy-sheet.zip` |
| `crm-sheet` | `/plugin install crm-sheet@app-maker-skills` | `https://github.com/phk910805/app-maker-skills/releases/latest/download/crm-sheet.zip` |
| `qa-sheet` | `/plugin install qa-sheet@app-maker-skills` | `https://github.com/phk910805/app-maker-skills/releases/latest/download/qa-sheet.zip` |
| `screen-flow-map` | `/plugin install screen-flow-map@app-maker-skills` | `https://github.com/phk910805/app-maker-skills/releases/latest/download/screen-flow-map.zip` |
| `fresh-review` | `/plugin install fresh-review@app-maker-skills` | `https://github.com/phk910805/app-maker-skills/releases/latest/download/fresh-review.zip` |
| `release-notes` | `/plugin install release-notes@app-maker-skills` | `https://github.com/phk910805/app-maker-skills/releases/latest/download/release-notes.zip` |

## 저장소 구조

```
.claude-plugin/marketplace.json      마켓플레이스 목록(스킬 여덟 + 묶음 all)
<스킬>/.claude-plugin/plugin.json    플러그인 하나 = 스킬 하나
<스킬>/skills/<스킬>/SKILL.md        스킬 본문. claude.ai zip도 이 폴더를 묶은 것
all/.claude-plugin/plugin.json       스킬 없이 여덟을 딸려 오는 묶음
scripts/build-zips.sh                claude.ai용 zip 만들기
CHANGELOG.md                         바뀐 것과 날짜
```

## 고치는 사람에게

1. 스킬을 고치고 커밋해 올립니다. Claude Code에서 자동 업데이트를 켠 사람은 커밋마다 새 판을 받습니다.
2. [CHANGELOG.md](CHANGELOG.md) 맨 위에 날짜와 바뀐 것을 적습니다.
3. `scripts/build-zips.sh`를 돌리면 `dist/`에 스킬 zip 여덟과 `all-skills.zip`이 생깁니다. 아홉 개를 모두 GitHub Release에 올립니다(예: `gh release create <태그> dist/*.zip`). 파일 이름을 바꾸지 않아야 `releases/latest/download/` 링크가 이어집니다.
4. 올리기 전에 `claude plugin validate .`로 목록과 플러그인을 확인합니다.
