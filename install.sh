#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $# != 1 || "$1" != /* || ! -d "$1/.obsidian" ]]; then
 echo 'Indica la ruta absoluta de un vault existente con .obsidian' >&2
 exit 2
fi
python3 -c 'import sys,sqlite3; assert sys.version_info >= (3,12); sqlite3.connect(":memory:").execute("CREATE VIRTUAL TABLE x USING fts5(t)")'
target="$1/.obsidian/plugins/ikas-index"
if [[ -e "$target" || -L "$target" ]]; then
 echo "Ya existe $target. No se ha modificado." >&2
 exit 1
fi
venv="$HOME/.local/share/ikas-index/venv"
python3 -m venv "$venv"
if [[ -f wheel/ikas_index-0.3.0-py3-none-any.whl ]]; then
 "$venv/bin/python" -m pip install --no-index --force-reinstall wheel/ikas_index-0.3.0-py3-none-any.whl
else
 "$venv/bin/python" -m pip install .
fi
mkdir -p "$1/.obsidian/plugins"
mkdir "$target"
cp obsidian/{manifest.json,main.js,styles.css} "$target/"
echo "Activa Ikas Index en los plugins de la comunidad. Motor en $venv/bin/ikas-index"
