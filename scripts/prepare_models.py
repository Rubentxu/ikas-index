"""Descargas opcionales en el nuevo entorno antes de activarlo."""

import hashlib
import os
import shutil
import subprocess
from urllib.request import urlopen

FILES = {
    ("embed", "model_quantized.onnx"): (
        "Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/main/onnx/model_quantized.onnx",
        "66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc",
    ),
    ("embed", "tokenizer.json"): (
        "Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/main/tokenizer.json",
        "b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441",
    ),
    ("whisper", "config.json"): (
        "Systran/faster-whisper-base/resolve/main/config.json",
        "56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a",
    ),
    ("whisper", "model.bin"): (
        "Systran/faster-whisper-base/resolve/main/model.bin",
        "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9",
    ),
    ("whisper", "tokenizer.json"): (
        "Systran/faster-whisper-base/resolve/main/tokenizer.json",
        "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    ),
    ("whisper", "vocabulary.txt"): (
        "Systran/faster-whisper-base/resolve/main/vocabulary.txt",
        "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
    ),
}


def prepare(stage, version):
    python = stage / "bin/python"
    subprocess.run(
        [
            python,
            "-I",
            "-m",
            "pip",
            "install",
            "--only-binary=:all:",
            f"ikas-index[audio,semantic]=={version}",
        ],
        check=True,
    )
    for (folder, name), (remote, expected) in FILES.items():
        dest = stage / "ikas-models" / folder / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        print("Descargando", name, flush=True)
        with (
            urlopen("https://huggingface.co/" + remote, timeout=120) as stream,
            dest.open("wb") as out,
        ):
            shutil.copyfileobj(stream, out)
        with dest.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError(
                    f"Ha cambiado {name}. Comprueba si hay una versión más reciente de Ikas Index."
                )
    for name in ("whisper", "embed"):
        (stage / "ikas-models" / name / ".ready").touch()
    subprocess.run(
        [
            python,
            "-I",
            "-c",
            """from ikas_index.models import Gateway
from ikas_index.encoder import configured
from faster_whisper import WhisperModel
WhisperModel(configured('whisper'),device='cpu',compute_type='int8',local_files_only=True)
if len(Gateway().vectors(['prueba'])[0])!=384: raise ValueError('Modelo incompatible')""",
        ],
        check=True,
        env={k: v for k, v in os.environ.items() if not k.startswith("IK_")},
    )
