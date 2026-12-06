#!/usr/bin/env bash
# 스킬마다 claude.ai에 올릴 zip을 만든다.
#   dist/<스킬>.zip      — zip 안 맨 위가 <스킬>/ 이고 그 안에 SKILL.md
#   dist/all-skills.zip  — 위 zip들을 한데 담은 묶음(받기 편하게. 풀어서 하나씩 올린다)
# 쓰는 법: scripts/build-zips.sh   (저장소 어디서 불러도 된다. zip 말고 다른 도구는 필요 없다)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST="$ROOT/dist"
export LC_ALL="${LC_ALL:-en_US.UTF-8}"

command -v zip >/dev/null || { echo "zip이 없습니다. 먼저 설치하세요." >&2; exit 1; }

rm -rf "$DIST"
mkdir -p "$DIST"

built=()
warnings=0

for skill_md in "$ROOT"/*/skills/*/SKILL.md; do
  [ -e "$skill_md" ] || continue
  skill_dir="$(dirname "$skill_md")"
  skill="$(basename "$skill_dir")"
  parent="$(dirname "$skill_dir")"

  # 머리말(frontmatter)의 name이 폴더 이름과 같은지, description이 1024자를 넘지 않는지 본다(claude.ai 올리기 조건).
  name="$(sed -n '2,/^---$/{s/^name:[[:space:]]*//p;}' "$skill_md" | head -n 1)"
  desc="$(sed -n '2,/^---$/{s/^description:[[:space:]]*//p;}' "$skill_md" | head -n 1)"
  if [ "$name" != "$skill" ]; then
    echo "경고: $skill — SKILL.md의 name이 '$name'입니다(폴더 이름과 달라요)." >&2
    warnings=$((warnings + 1))
  fi
  desc_len="$(printf '%s' "$desc" | wc -m | tr -d ' ')"
  if [ "$desc_len" -gt 1024 ]; then
    echo "경고: $skill — description이 ${desc_len}자입니다(1024자 넘음)." >&2
    warnings=$((warnings + 1))
  fi

  out="$DIST/$skill.zip"
  (cd "$parent" && zip -q -r -X "$out" "$skill" -x '*.DS_Store' -x '*/.git/*' -x '*/__pycache__/*' -x '*.pyc')
  files="$(zipinfo -1 "$out" | grep -vc '/$' || true)"
  size="$(du -k "$out" | cut -f1)"
  printf '  %-24s 파일 %3s개  %5sKB  description %4s자\n' "$skill.zip" "$files" "$size" "$desc_len"
  built+=("$skill.zip")
done

if [ "${#built[@]}" -eq 0 ]; then
  echo "SKILL.md를 하나도 찾지 못했습니다(*/skills/*/SKILL.md)." >&2
  exit 1
fi

(cd "$DIST" && zip -q -X all-skills.zip "${built[@]}")
printf '  %-24s zip %s개 묶음\n' "all-skills.zip" "${#built[@]}"

echo "만듦: dist/ 에 스킬 zip ${#built[@]}개 + all-skills.zip, 경고 ${warnings}건"
