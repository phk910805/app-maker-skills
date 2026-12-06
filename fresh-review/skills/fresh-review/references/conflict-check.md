# 충돌 체크와 PR 코드 검사

PR을 리뷰할 때, PR이 생기거나 바뀔 때, `main`이나 다른 PR이 움직일 때 셋을 본다. 셋 다 작업 폴더의 브랜치를 바꾸지 않고 할 수 있다. `git merge-tree --write-tree`는 git 2.38부터 있다(`git --version`).

`git merge-tree --write-tree A B`는 실제로 합치지 않고 합친 결과(트리)만 만들어 본다. 깨끗이 합쳐지면 종료 코드 0과 트리 번호 한 줄, 부딪히면 종료 코드 1과 부딪힌 파일이 나온다. 폴더의 파일과 브랜치는 건드리지 않는다.

## 1. `origin/main`과 합쳐지는가

```bash
git fetch origin --prune
git merge-tree --write-tree origin/main origin/<브랜치> >/dev/null && echo "깨끗이 합쳐짐" || echo "충돌"
```

부딪힌 파일만 보려면 `git merge-tree --write-tree --name-only origin/main origin/<브랜치>`.

## 2. 열려 있는 다른 PR과 합쳐지는가

```bash
for other in $(gh pr list --state open --json headRefName -q '.[].headRefName'); do
  [ "$other" = "<브랜치>" ] && continue
  git merge-tree --write-tree "origin/<브랜치>" "origin/$other" >/dev/null \
    && echo "$other: 깨끗이 합쳐짐" || echo "$other: 충돌"
done
```

부딪히면 어느 파일의 어느 부분이 부딪히는지와, 두 작업이 같은 곳을 다르게 바꾸려는 것인지(뜻의 충돌) 줄만 겹친 것인지를 알린다. 보통은 나중에 올린 쪽이 맞추자고 권한다. 뜻이 부딪히면 사용자에게 어느 쪽으로 갈지 묻는다.

## 3. 모두 합친 것이 검사를 통과하는가

글자로는 안 부딪혀도 뜻이 부딪힐 수 있다(한 PR이 함수 이름을 바꿨는데 다른 PR이 옛 이름을 부른다). 그래서 열린 PR을 모두 합친 코드로 검사를 돌린다.

`origin/main`에서 시작해 PR 브랜치를 하나씩 `git merge-tree --write-tree`로 합치고, 합친 트리마다 `git commit-tree`로 임시 커밋을 만들어 다음 합치기의 바탕으로 쓴다. 마지막 임시 커밋을 임시 폴더에 풀어 검사를 돌린다. 임시 커밋은 어느 브랜치에도 달리지 않아 폴더와 브랜치에 아무 흔적을 남기지 않는다(나중에 git이 알아서 치운다).

```bash
git fetch origin --prune
base=$(git rev-parse origin/main)
ok=1
# 열린 PR의 브랜치들을 기대는 것부터 적는다.
# 모두 넣으려면: for b in $(gh pr list --state open --json headRefName -q '.[].headRefName'); do
for b in feat/reading-streak fix/book-search; do
  if tree=$(git merge-tree --write-tree "$base" "origin/$b"); then
    base=$(git commit-tree "$tree" -p "$base" -p "origin/$b" -m "충돌 체크: $b")
    echo "합쳐짐: $b"
  else
    echo "충돌: $b"
    git merge-tree --write-tree --name-only "$base" "origin/$b"
    ok=0; break
  fi
done

if [ "$ok" = 1 ]; then
  echo "모두 합친 임시 커밋: $base"
  TMP=$(mktemp -d)
  git archive "$base" | tar -x -C "$TMP"
  (
    cd "$TMP"
    # 그 프로젝트의 검사: 타입 검사, 빌드, 테스트 가운데 되는 것.
    # 조건부 컴파일이 있으면 구성마다. 예: Swift는 출시 구성 한 번, -DDEBUG를 붙여 한 번.
  )
  rm -rf "$TMP"
fi
```

- 중간에 충돌이 나면 거기서 멈춘다. 모두 합친 검사보다 2번(둘끼리의 충돌)을 먼저 푼다.
- 검사는 종료 코드와 오류 수로 본다. "통과했다"는 남의 보고는 같은 커밋에서 다시 돌린다.
- 조건부 컴파일 플래그는 `-DDEBUG`처럼 붙여 쓴다. zsh는 따옴표 없는 변수를 나누지 않아서 `F="-D DEBUG"; swiftc $F …`는 `-D DEBUG` 한 덩어리로 넘어가 플래그 오류가 난다.
- `.gitignore`에 든 파일(설정, 비밀 값, 만들어 쓰는 프로젝트 파일)은 `git archive`에 들어 있지 않다. 검사에 필요하면 그 파일만 임시 폴더에 복사해 넣고, 끝나면 폴더째 지운다.
- 저장소가 크면 코드 폴더만 푼다: `git archive "$base" <코드 폴더들> | tar -x -C "$TMP"`.

## PR 하나의 코드만 검사할 때

리뷰 4단계(검사 다시 돌리기)에서 PR의 코드를 볼 때도 브랜치를 바꾸지 않는다.

```bash
git fetch origin <브랜치>
TMP=$(mktemp -d)
git archive origin/<브랜치> | tar -x -C "$TMP"
( cd "$TMP" && <그 프로젝트의 검사> )
rm -rf "$TMP"
```

## 결과를 적는 곳

PR 본문에 "충돌 체크" 칸이 있으면 거기, 없으면 리뷰 요약에. 프로젝트에 PR 표(진행 문서)가 있으면 거기에도. 언제, 어느 커밋 기준인지 같이 적는다.

```
- `origin/main`(a1b2c3d)과 합쳐지는가: 깨끗이 합쳐짐
- 열려 있는 다른 PR과 합쳐지는가: #12 깨끗이, #14 `ReadingLog.swift`에서 충돌(같은 함수의 다른 줄 — 나중에 올린 #14가 맞추기를 권함)
- 모두 합친 것의 검사: 타입 검사 출시 구성 0, `-DDEBUG` 구성 0 (main + #12 + 이 PR)
```

`main`이나 다른 PR이 움직이면 다시 한다.
