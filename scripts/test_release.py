#!/usr/bin/env python3
"""Prueba las distribuciones ya construidas con un HOME y dos vaults desechables."""

import argparse
import json
import os
import subprocess
import tempfile
import zipfile
from pathlib import Path


def check(ok, condition):
    if not ok:
        raise RuntimeError(condition)


def run(out, tmp):
    subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=out, check=True)
    (bundle,) = out.glob("Ikas-Index-*.zip")
    (plugin,) = out.glob("ikas-index-obsidian-*.zip")
    with zipfile.ZipFile(plugin) as archive:
        check(
            sorted(archive.namelist())
            == ["ikas-index/" + f for f in ("main.js", "manifest.json", "styles.css")],
            "Contenido del ZIP de plugin inesperado",
        )
    with zipfile.ZipFile(bundle) as archive:
        archive.extractall(tmp)
    base = tmp / "ikas-index"
    home = tmp / "home offline"
    env = dict(
        os.environ, HOME=str(home), PIP_NO_INDEX="1", PIP_CONFIG_FILE="/dev/null"
    )
    vault = home / "Mis notas"
    second = home / "Otro vault"
    for folder in (vault, second):
        (folder / ".obsidian").mkdir(parents=True)
        (folder / "Nota.md").write_text("Apunte local")

    def install(*args, folder=vault, ok=True):
        result = subprocess.run(
            ["bash", base / "install.sh", *args, folder],
            cwd=tmp,
            env=env,
            capture_output=True,
            text=True,
        )
        check((result.returncode == 0) == ok, str((args, result.stdout, result.stderr)))

    install()
    target = vault / ".obsidian/plugins/ikas-index"
    (target / "data.json").write_text('{"keep":true}')
    origin = (home / ".local/share/ikas-index/venv").resolve()
    install("--check")
    clean = (target / "main.js").read_bytes()
    (target / "main.js").write_text("corrupto")
    install("--check", ok=False)
    (target / "main.js").write_bytes(clean)
    install(ok=False)
    install("--plugin-only", folder=second)
    install("--update")
    install("--check")
    check(
        (home / ".local/share/ikas-index/venv").resolve() != origin,
        "No se cambió de entorno",
    )
    install("--rollback")
    install("--check")
    check(
        (home / ".local/share/ikas-index/venv").resolve() == origin,
        "No se restauró el entorno",
    )
    install("--rollback", ok=False)
    (base / "obsidian/main.js").write_text("CORRUPTO")
    install("--update", ok=False)
    check(
        (target / "main.js").read_bytes() == (out / "main.js").read_bytes(),
        "El instalador aceptó un plugin corrupto",
    )
    check(
        json.loads((target / "data.json").read_text())["keep"],
        "Se perdieron preferencias",
    )
    check((vault / "Nota.md").read_text() == "Apunte local", "Cambios en notas")
    print(
        "OK instalación, comprobación, segundo vault, actualización, restauración, integridad y persistencia"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("artifacts", type=Path)
    with tempfile.TemporaryDirectory() as work:
        run(p.parse_args().artifacts.resolve(), Path(work))
