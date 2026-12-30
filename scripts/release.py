#!/usr/bin/env python3
"""Empaquetado reproducible sin credenciales ni publicación."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ("main.js", "manifest.json", "styles.css")
EPOCH = "1704067200"


def version():
    value = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    for file in ("manifest.json", "package.json", "package-lock.json"):
        if json.loads((ROOT / "obsidian" / file).read_text())["version"] != value:
            raise SystemExit(f"Versión de {file} distinta de {value}")
    return value


def checksum(paths):
    return "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n"
        for name, data in sorted(paths.items())
    )


def archive(dest, files):
    with zipfile.ZipFile(dest, "w") as out:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2024, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (
                0o100755 if name.endswith((".sh", "Instalar.py")) else 0o100644
            ) << 16
            out.writestr(
                info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9
            )


def build_wheel(dest, sources):
    with tempfile.TemporaryDirectory() as work:
        source = Path(work)
        for name, data in sources.items():
            if name == "pyproject.toml" or name.startswith("ikas_index/"):
                (source / name).parent.mkdir(parents=True, exist_ok=True)
                (source / name).write_bytes(data)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "--isolated",
                "wheel",
                "--no-cache-dir",
                "--no-index",
                "--no-build-isolation",
                "--no-deps",
                "-w",
                str(dest),
                ".",
            ],
            cwd=source,
            check=True,
            env={
                **os.environ,
                "SOURCE_DATE_EPOCH": EPOCH,
                "PYTHONHASHSEED": "0",
                "TZ": "UTC",
            },
        )


def collect():
    """Lista cerrada para no distribuir el caché, la base ni medios locales."""
    patterns = (
        "README.md",
        "EVALUACION.md",
        "LICENSE*",
        ".gitignore",
        "pyproject.toml",
        "install.sh",
        "Instalar.py",
        "test*.py",
        "benchmark.py",
        "check_mcp.py",
        "ikas_index/*.py",
        "scripts/*.py",
        "scripts/*.sh",
        "obsidian/*.ts",
        "obsidian/*.cjs",
        "obsidian/package*.json",
        "obsidian/tsconfig.json",
        "docs/*.md",
        "examples/demo.srt",
        "examples/feeds.txt",
        "examples/ikas-index.timer",
        "examples/ikas-index.service",
        "examples/models.env",
        "examples/*.json",
        "evidence/**/*.json",
        "evidence/**/*.md",
        "pilots/*.py",
        "pilots/*.cjs",
        "pilots/*.js",
        "pilots/*.md",
    )
    files = {
        p.relative_to(ROOT).as_posix(): p.read_bytes()
        for pat in patterns
        for p in ROOT.glob(pat)
        if p.is_file() and not p.is_symlink()
    }
    if (ROOT / ".git").exists():
        tracked = set(
            subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
            .decode()
            .split("\0")
        )
        untracked = files.keys() - tracked
        if untracked:
            raise SystemExit(
                "Revisa los archivos sin seguimiento. Añade al índice las fuentes aprobadas o aparta las demás: "
                + str(sorted(untracked))
            )
    return files


def release(out):
    v = version()
    if out.exists() and any(out.iterdir()):
        raise SystemExit("El destino debe estar vacío para evitar mezclar versiones")
    out.mkdir(parents=True, exist_ok=True)
    assets = {name: (ROOT / "obsidian" / name).read_bytes() for name in ASSETS}
    sources = collect()
    sources.update({"obsidian/" + k: v for k, v in assets.items()})
    for path in (
        "scripts/install.py",
        "scripts/release.py",
        "install.sh",
        "Instalar.py",
        "docs/INSTALACION.md",
        "ikas_index/__main__.py",
    ):
        if path not in sources:
            raise SystemExit("Falta " + path)
    build_wheel(out, sources)
    wheel = out / f"ikas_index-{v}-py3-none-any.whl"
    for name, data in assets.items():
        (out / name).write_bytes(data)
    archive(
        out / f"ikas-index-obsidian-{v}.zip",
        {"ikas-index/" + k: v for k, v in assets.items()},
    )
    sources["wheel/" + wheel.name] = wheel.read_bytes()
    sources["SHA256SUMS"] = checksum(sources).encode()
    archive(
        out / f"Ikas-Index-{v}.zip", {"ikas-index/" + k: v for k, v in sources.items()}
    )
    (out / "SHA256SUMS").write_text(
        checksum({p.name: p.read_bytes() for p in out.iterdir()})
    )
    print((out / "SHA256SUMS").read_text())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "dist" / "release")
    release(p.parse_args().out.resolve())
