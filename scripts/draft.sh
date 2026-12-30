#!/usr/bin/env bash
# Prepara un borrador en GitHub solo al solicitarlo expresamente.
set -euo pipefail
cd "$(dirname "$0")/.."
out="${1:-dist/release}"
version=$(python3 -c 'import json;print(json.load(open("obsidian/manifest.json"))["version"])')
sha=$(git rev-parse HEAD)
test -z "$(git status --porcelain)" || { echo "Hay cambios sin confirmar"; exit 1; }
python3 scripts/test_release.py "$out"
replica=$(mktemp -d)
trap 'rm -rf "$replica"' EXIT
python3 scripts/release.py --out "$replica"
cmp "$out/SHA256SUMS" "$replica/SHA256SUMS"
assets=("$out/Ikas-Index-$version.zip" "$out/ikas-index-obsidian-$version.zip" "$out/ikas_index-$version-py3-none-any.whl" "$out/main.js" "$out/manifest.json" "$out/styles.css" "$out/SHA256SUMS")
printf 'Ikas Index %s · %s\n' "$version" "$sha"
if [[ "${2:-}" == "--draft" ]]; then
  repo=Rubentxu/ikas-index
  test "$(gh api "repos/$repo/commits/main" --jq .sha)" = "$sha" || { echo "HEAD no coincide con main remoto"; exit 1; }
  gh release create "$version" --repo "$repo" --target "$sha" --draft --title "Ikas Index $version" --notes-file docs/RELEASE.md "${assets[@]}"
else
  echo "Validado localmente. No se ha creado una release."
fi
