"""Instala Ikas Index localmente en un vault de Obsidian de escritorio."""

import argparse
import fcntl
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = Path.home() / ".local/share/ikas-index"
ENGINE = APP / "venv"
FILES = ("main.js", "styles.css", "manifest.json")


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def verify_bundle():
    checksum = ROOT / "SHA256SUMS"
    if not checksum.exists():
        return
    for line in checksum.read_text().splitlines():
        sha, name = line.split("  ", 1)
        p = ROOT / name
        require(
            p.resolve().is_relative_to(ROOT)
            and p.is_file()
            and hashlib.sha256(p.read_bytes()).hexdigest() == sha,
            f"Integridad incorrecta de {name}. Extrae el ZIP en una carpeta nueva.",
        )


def probe(bin_dir, expected=None):
    """Prueba el ejecutable instalado sin crear ni tocar índices del usuario."""
    with tempfile.TemporaryDirectory() as test:
        cmd = bin_dir / "bin/ikas-index"
        require(cmd.is_file(), f"No se encontró {cmd}")
        env = {
            k: v for k, v in os.environ.items() if not k.startswith(("IK_", "PYTHON"))
        }
        result = json.loads(
            subprocess.check_output(
                [cmd, "discover"], cwd=test, env={**env, "IK_HOME": test}
            )
        )
        if expected:
            require(
                result["version"] == expected,
                f"Se esperaba {expected}, se encontró {result['version']}",
            )
        return result["version"]


def stage_engine(version, models=False):
    wheels = ROOT / "wheel"
    wheel = f"ikas_index-{version}-py3-none-any.whl"
    stage = Path(tempfile.mkdtemp(prefix=f"engine-{version}-", dir=APP))
    try:
        subprocess.run([sys.executable, "-m", "venv", stage], check=True)
        with tempfile.TemporaryDirectory() as tmp:
            if not (ROOT / "SHA256SUMS").exists() or not (wheels / wheel).is_file():
                require(
                    not (ROOT / "SHA256SUMS").exists(),
                    "No se encontró el wheel de la distribución",
                )
                wheels = Path(tmp)
                subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "pip",
                        "--isolated",
                        "wheel",
                        "--no-deps",
                        "--no-build-isolation",
                        "--no-index",
                        "-w",
                        tmp,
                        ROOT,
                    ],
                    check=True,
                )
            subprocess.run(
                [
                    stage / "bin/python",
                    "-m",
                    "pip",
                    "--isolated",
                    "install",
                    "--no-index",
                    "--no-deps",
                    wheels / wheel,
                ],
                cwd=tmp,
                check=True,
            )
        if models:
            import runpy

            runpy.run_path(str(ROOT / "scripts/prepare_models.py"))["prepare"](
                stage, version
            )
        probe(stage, version)
        return stage
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def copy_assets(src, dst):
    dst.mkdir(parents=True, exist_ok=True)
    # Primero se copian todos los ficheros. El manifiesto se sustituye el último.
    with tempfile.TemporaryDirectory(dir=dst) as work:
        for name in FILES:
            shutil.copyfile(src / name, Path(work) / name)
        for name in FILES:
            os.replace(Path(work) / name, dst / name)


def plugin_version(folder):
    meta = json.loads((folder / "manifest.json").read_text())
    require(meta["id"] == "ikas-index", "La carpeta pertenece a otro plugin")
    return meta["version"]


def restore(target, snapshot):
    info = json.loads((snapshot / "state.json").read_text())
    require(
        info["target"] == str(target),
        "La copia corresponde a otro vault.",
    )
    require(
        all((target / name).is_file() for name in FILES),
        "Instalación incompleta. Revisa la copia antes de restaurar.",
    )
    if not info["engine"]:
        probe(ENGINE, plugin_version(snapshot / "plugin"))
    copy_assets(target, snapshot / "new-plugin")
    if info["engine"]:
        require(
            ENGINE.is_symlink() and os.readlink(ENGINE) == info["engine"],
            "El motor actual no es el de la última actualización",
        )
        # Conserva el entorno reciente para poder diagnosticar cualquier fallo.
        ENGINE.rename(snapshot / "new-engine")
        try:
            (snapshot / "old-engine").rename(ENGINE)
        except BaseException:
            (snapshot / "new-engine").rename(ENGINE)
            raise
    try:
        copy_assets(snapshot / "plugin", target)
        print("Restaurada versión", probe(ENGINE, plugin_version(target)))
    except BaseException:
        if info["engine"]:
            ENGINE.rename(snapshot / "old-engine")
            (snapshot / "new-engine").rename(ENGINE)
        copy_assets(snapshot / "new-plugin", target)
        raise


def install(target, args):
    exists = target.exists()
    pointer = APP / (
        "last-update-" + hashlib.sha256(os.fsencode(target)).hexdigest()[:20]
    )
    if args.rollback:
        require(pointer.is_file(), "No hay una actualización que revertir")
        snap = Path(pointer.read_text())
        require(
            snap.parent == APP and snap.name.startswith("backup-"), "Copia no válida"
        )
        restore(target, snap)
        pointer.unlink()
        return
    if args.check:
        require(
            (target / "manifest.json").is_file(),
            "No se encontró el plugin. Ejecuta install.sh con la ruta de esta bóveda.",
        )
        version = probe(ENGINE, plugin_version(target))
        if version == plugin_version(ROOT / "obsidian"):
            verify_bundle()
            for name in FILES:
                require(
                    (target / name).is_file()
                    and (target / name).read_bytes()
                    == (ROOT / "obsidian" / name).read_bytes(),
                    f"El componente instalado {name} difiere del paquete. Comprueba la versión y reinstala.",
                )
        require(all((target / n).is_file() for n in FILES), "Instalación incompleta")
        print(
            f"Motor {version} y plugin {version} disponibles. Validación de escritorio pendiente."
        )
        return
    verify_bundle()
    version = plugin_version(ROOT / "obsidian")
    require(
        version
        == tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"],
        "Motor y plugin con distintas versiones",
    )
    require(
        exists == args.update,
        "El plugin ya existe. Usa --update."
        if exists
        else "El plugin no está instalado en este vault.",
    )
    if exists:
        old = plugin_version(target)
        require(
            all((target / n).is_file() for n in FILES),
            "Faltan archivos originales. Revisa el vault antes de actualizar.",
        )
        if not args.plugin_only:
            probe(ENGINE, old)
    if args.plugin_only or (not exists and ENGINE.exists()):
        probe(ENGINE, version)
        require(
            not args.models or (ENGINE / "ikas-models/embed/.ready").exists(),
            "Actualiza primero la bóveda original con los modelos activados.",
        )
        stage = None
    else:
        require(
            not ENGINE.is_symlink() or ENGINE.exists(), "El enlace del motor está roto"
        )
        stage = stage_engine(version, args.models)
    backup = None
    if exists:
        backup = Path(tempfile.mkdtemp(prefix="backup-", dir=APP))
        copy_assets(target, backup / "plugin")
        state = {"target": str(target), "engine": str(stage) if stage else None}
        (backup / "state.json").write_text(json.dumps(state))
    try:
        if stage:
            if backup:
                ENGINE.rename(backup / "old-engine")
            ENGINE.symlink_to(stage, target_is_directory=True)
        copy_assets(ROOT / "obsidian", target)
        probe(ENGINE, plugin_version(target))
        if backup:
            temp = backup / "pointer"
            temp.write_text(str(backup))
            temp.replace(pointer)
    except BaseException:
        if stage and ENGINE.is_symlink() and ENGINE.readlink() == stage:
            ENGINE.unlink()
        if backup:
            old = backup / "old-engine"
            if old.exists() or old.is_symlink():
                old.rename(ENGINE)
            copy_assets(backup / "plugin", target)
        elif target.exists():
            for n in FILES:
                (target / n).unlink(missing_ok=True)
        raise
    print(
        f"Ikas Index {version} instalado en {target}. Actívalo en Obsidian. Motor: {ENGINE}/bin/ikas-index"
    )
    if backup:
        print("Copia anterior:", backup, ". Para restaurarla usa --rollback.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vault", type=Path, help="Ruta al vault existente")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--check",
        action="store_true",
        help="Comprobar motor y manifiesto sin abrir Obsidian",
    )
    modes.add_argument(
        "--update",
        action="store_true",
        help="Actualizar y conservar una copia anterior",
    )
    modes.add_argument(
        "--rollback", action="store_true", help="Deshacer la última actualización"
    )
    parser.add_argument(
        "--plugin-only",
        action="store_true",
        help="Utilizar el motor de la misma versión ya instalado",
    )
    parser.add_argument(
        "--models",
        action="store_true",
        help="Descargar dependencias, Whisper Base y MiniLM desde PyPI y Hugging Face",
    )
    args = parser.parse_args()
    require(sys.version_info >= (3, 12), "Se requiere Python 3.12 o posterior")
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE x USING fts5(t)")
    config = args.vault.expanduser().resolve() / ".obsidian"
    require(config.is_dir(), "Indica la ruta de un vault existente con .obsidian")
    dest = config / "plugins" / "ikas-index"
    require(
        not any(
            p.is_symlink()
            for p in (config, dest.parent, dest, *[dest / f for f in FILES])
        ),
        "No se modifican enlaces simbólicos en el vault.",
    )
    APP.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (APP / "install.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        install(dest, args)


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        ValueError,
        KeyError,
        subprocess.CalledProcessError,
        sqlite3.Error,
    ) as e:
        sys.exit(f"Instalación interrumpida: {e}")
