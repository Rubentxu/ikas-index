#!/usr/bin/env python3
"""Asistente para instalar y comprobar Ikas Index en Obsidian de escritorio."""

import json
import shutil
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

ROOT = Path(__file__).resolve().parent
APP = Path.home() / ".local/share/ikas-index"


def vaults():
    found = set()
    for root in (".config", ".var/app/md.obsidian.Obsidian/config"):
        try:
            config = json.loads(
                (Path.home() / root / "obsidian/obsidian.json").read_text()
            )
            for item in config["vaults"].values():
                path = Path(item["path"])
                if (path / ".obsidian").is_dir():
                    found.add(str(path))
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            continue
    return sorted(found)


def find_python():
    for binary in dict.fromkeys((sys.executable, shutil.which("python3"))):
        if (
            binary
            and subprocess.run(
                [
                    binary,
                    "-I",
                    "-c",
                    "import sys, sqlite3, venv, ensurepip; sys.exit(sys.version_info < (3,12))",
                ],
                check=False,
                stderr=subprocess.DEVNULL,
            ).returncode
            == 0
        ):
            return binary
    return None


class Wizard:
    def __init__(self, window):
        self.window = window
        window.title("Ikas Index · Obsidian")
        window.protocol("WM_DELETE_WINDOW", self.close)
        self.process = None
        frame = ttk.Frame(window, padding=24)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Instala Ikas Index", font=("Sans", 19, "bold")).pack(
            anchor="w"
        )
        ttk.Label(
            frame, text="Cierra Obsidian y elige la carpeta donde guardas tus notas."
        ).pack(anchor="w", pady=10)
        choices = vaults()
        self.path = tk.StringVar(value=choices[0] if len(choices) == 1 else "")
        row = ttk.Frame(frame)
        row.pack(fill="x")
        box = ttk.Combobox(row, textvariable=self.path, values=choices, width=48)
        box.pack(side="left", expand=True, fill="x")
        browse = ttk.Button(row, text="Buscar carpeta…", command=self.browse)
        browse.pack(side="right", padx=6)
        self.models = tk.BooleanVar(
            value=(APP / "venv/ikas-models/embed/.ready").exists()
        )
        check = ttk.Checkbutton(
            frame,
            variable=self.models,
            text="Añadir transcripción y búsqueda multilingüe en CPU",
        )
        check.pack(anchor="w", pady=(20, 4))
        ttk.Label(
            frame,
            wraplength=490,
            text="Esta opción descarga 272 MiB de modelos más dependencias desde Hugging Face y PyPI. Sin marcar, instala el modo básico sin conexión para texto y subtítulos. El motor es común a todas las bóvedas.",
        ).pack(anchor="w")
        self.status = tk.StringVar(
            value="El asistente comprobará el motor y el plugin al terminar."
        )
        self.bar = ttk.Progressbar(frame, mode="indeterminate")
        self.bar.pack(fill="x", pady=(22, 8))
        ttk.Label(frame, textvariable=self.status, wraplength=490).pack(anchor="w")
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(20, 0))
        self.controls = [box, browse, check]
        for label, flag in [
            ("Instalar o actualizar", ""),
            ("Comprobar", "--check"),
            ("Restaurar anterior", "--rollback"),
        ]:
            button = ttk.Button(
                actions, text=label, command=lambda f=flag: self.start(f)
            )
            button.pack(side="left", padx=3)
            self.controls.append(button)

    def close(self):
        if self.process is None:
            self.window.destroy()
        else:
            messagebox.showinfo(
                "Instalación en curso", "Espera a que termine antes de cerrar."
            )

    def browse(self):
        path = filedialog.askdirectory(mustexist=True)
        if path:
            self.path.set(path)

    def start(self, flag):
        self.python = find_python()
        if not self.python:
            self.status.set(
                "Falta Python 3.12 o posterior con venv. Instala el paquete python3-venv de tu distribución y vuelve a abrir el asistente."
            )
            return
        self.folder = Path(self.path.get()).expanduser()
        plugin = self.folder / ".obsidian/plugins/ikas-index"
        if not self.path.get() or not (self.folder / ".obsidian").is_dir():
            self.status.set(
                "Elige la carpeta principal de una bóveda que ya hayas abierto en Obsidian."
            )
            return
        if not flag and plugin.exists():
            flag = "--update"
        if flag in ("--update", "--rollback") and not messagebox.askyesno(
            "Cambiar versión",
            "Se cambiará la versión del plugin y puede cambiar el motor compartido. Las notas se conservan. ¿Continuar?",
        ):
            return
        for control in self.controls:
            control.state(["disabled"])
        self.bar.start()
        self.run(flag)

    def run(self, flag):
        import tempfile

        self.flag = flag
        self.log = tempfile.TemporaryFile()
        cmd = [self.python, "-I", ROOT / "scripts/install.py", self.folder]
        if flag:
            cmd.append(flag)
        if self.models.get() and flag in ("", "--update"):
            cmd.append("--models")
        self.status.set(
            "Comprobando la instalación…"
            if flag == "--check"
            else "Preparando el motor y el plugin… Con modelos puede tardar varios minutos."
        )
        self.process = subprocess.Popen(cmd, stdout=self.log, stderr=subprocess.STDOUT)
        self.window.after(180, self.poll)

    def poll(self):
        code = self.process.poll()
        if code is None:
            self.window.after(180, self.poll)
            return
        self.log.seek(0)
        output = self.log.read().decode(errors="replace").strip()
        self.log.close()
        self.process = None
        if code == 0 and self.flag != "--check":
            self.run("--check")
            return
        self.bar.stop()
        for control in self.controls:
            control.state(["!disabled"])
        if code:
            self.status.set(
                "No se pudo completar. "
                + output[-350:]
                + (
                    " Prueba de nuevo sin descargar modelos."
                    if self.models.get()
                    else ""
                )
            )
        else:
            self.status.set(
                "Motor y plugin comprobados. Abre Obsidian → Ajustes → Plugins de la comunidad, activa Ikas Index y abre Conexión."
            )


if __name__ == "__main__":
    root = tk.Tk()
    Wizard(root)
    root.mainloop()
