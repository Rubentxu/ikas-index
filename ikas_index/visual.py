"""Capturas puntuales desde un archivo local, exclusivamente por CLI."""

import re
import subprocess
from pathlib import Path

from .library import digest


def frames(index, id, path, limit=6):
    if not 1 <= limit <= 30:
        raise ValueError("limit 1..30")
    video = Path(path).resolve(strict=True)
    if video.suffix.lower() not in (".mp4", ".webm", ".mov", ".mkv"):
        raise ValueError("Vídeo local necesario")
    clues = re.compile(
        r"\b(look at|you can see|notice|before|after|como veis|mira|observa|antes|después|puedes ver)\b",
        re.I,
    )
    targets = [
        r
        for r in index.fragments(id)
        if r["start"] is not None and clues.search(r["body"])
    ]
    folder = (
        index.home
        / "frames"
        / digest(str(video) + str(video.stat().st_mtime_ns) + id)[:20]
    )
    folder.mkdir(parents=True, exist_ok=True)
    result = []
    for r in targets:
        t = r["start"]
        if result and t - result[-1]["start"] < 4:
            continue
        file = folder / f"{r['n']}.jpg"
        if not file.exists():
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-nostdin",
                    "-protocol_whitelist",
                    "file",
                    "-ss",
                    str(t),
                    "-i",
                    str(video),
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=640:-2",
                    "-q:v",
                    "3",
                    "-y",
                    str(file),
                ],
                check=True,
                timeout=60,
            )
        if file.exists() and file.stat().st_size:
            result.append(dict(id=id, n=r["n"], start=t, path=str(file)))
        if len(result) == limit:
            break
    return dict(frames=result, mode="visual_cues", verified=False)
