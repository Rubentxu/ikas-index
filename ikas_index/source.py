import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from .encoder import configured


def executable(name):
    bundled = Path(sys.prefix) / "bin" / name
    if name == "yt-dlp" and bundled.is_file():
        return str(bundled)
    return shutil.which(name)


def run(*args):
    if args[0] == "yt-dlp":
        opts = [
            "--compat-options",
            "no-certifi",
            "--extractor-retries",
            "1",
            "--retries",
            "1",
        ]
        if shutil.which("node"):
            opts += ["--js-runtimes", "node"]
        args = [executable("yt-dlp") or args[0], *opts, *args[1:]]
    proc = subprocess.run(args, capture_output=True, text=True, timeout=3600)
    if proc.returncode:
        err = proc.stderr.lower()
        if "sign in to confirm" in err or "inicia sesión para confirmar" in err:
            raise PermissionError("youtube_login_required")
        if "certificate_verify_failed" in err:
            raise RuntimeError("tls_certificate_invalid")
        raise RuntimeError(
            proc.stderr.strip().splitlines()[-1][:500] if err else "download_failed"
        )
    return proc.stdout


def youtube(url):
    u = urlsplit(url)
    if u.scheme != "https" or u.hostname not in {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "youtu.be",
        "music.youtube.com",
    }:
        raise ValueError("Se requiere una URL HTTPS de YouTube")
    return url


def metadata(url, after=None, match=None):
    args = [
        "yt-dlp",
        "--ignore-config",
        "--no-playlist",
        "--skip-download",
        "--dump-json",
    ]
    if after:
        args += ["--dateafter", after]
    if match:
        args += ["--match-filters", match]
    raw = run(*args, "--", youtube(url)).strip()
    if not raw:
        return None
    d = json.loads(raw)
    if not re.fullmatch(r"[\w-]{11}", d["id"], re.ASCII):
        raise ValueError("ID de vídeo inválido")
    return dict(
        id=d["id"],
        title=d["title"],
        channel=d.get("channel") or d.get("uploader") or "?",
        duration=d.get("duration"),
        url="https://www.youtube.com/watch?v=" + d["id"],
    )


def audio(root, info):
    target = root / (info["id"] + ".mp3")
    if not target.is_file() or not target.stat().st_size:
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            run(
                "yt-dlp",
                "--ignore-config",
                "--no-playlist",
                "-f",
                "bestaudio",
                "-x",
                "--audio-format",
                "mp3",
                "-o",
                tmp + "/track.%(ext)s",
                "--",
                info["url"],
            )
            Path(tmp, "track.mp3").replace(target)
    return target


def transcribe(path):
    from faster_whisper import WhisperModel

    model = WhisperModel(
        os.getenv("IK_WHISPER", configured("whisper") or "turbo"),
        device=os.getenv("IK_DEVICE", "cpu"),
        compute_type=os.getenv("IK_COMPUTE", "int8"),
        local_files_only=True,
    )
    segments, _ = model.transcribe(str(path), language=os.getenv("IK_LANG") or None)
    return [(s.start, s.end, s.text.strip()) for s in segments if s.text.strip()]


def parse(path):
    raw = Path(path).read_text(encoding="utf-8-sig").strip()
    if str(path).lower().endswith(".txt"):
        timed = []
        for line in raw.splitlines():
            m = re.fullmatch(
                r"\s*\[?(?:(\d+):)?(\d{1,2}):([0-5]\d)\]?(?:\s+(.*))?\s*", line
            )
            if m:
                h, minute, second, body = m.groups()
                t = int(h or 0) * 3600 + int(minute) * 60 + int(second)
                if timed and t <= timed[-1][0]:
                    raise ValueError("Tiempos sin orden creciente")
                timed.append([t, body or ""])
            elif timed and line.strip():
                timed[-1][1] += " " + line.strip()
        if timed:
            if any(not body.strip() for _, body in timed):
                raise ValueError("Marca sin texto")
            return [
                (t, timed[i + 1][0] if i + 1 < len(timed) else None, body.strip())
                for i, (t, body) in enumerate(timed)
            ]
        return [(None, None, line.strip()) for line in raw.splitlines() if line.strip()]

    def seconds(t):
        h, m, s = t.replace(",", ".").split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)

    out = []
    for block in re.split(r"\n\s*\n", raw):
        lines = block.splitlines()
        if lines and lines[0].isdigit():
            lines.pop(0)
        if not lines or "-->" not in lines[0]:
            raise ValueError("SRT inválido")
        a, b = map(seconds, lines[0].split("-->"))
        if not 0 <= a < b < 1e8 or len(lines) < 2:
            raise ValueError("Intervalo o texto inválido")
        out.append((a, b, " ".join(lines[1:])))
    return out


def captions(info, language):
    """Prueba subtítulos publicados antes de descargar audio."""
    if not re.fullmatch("[a-zA-Z0-9-]{2,20}", language):
        raise ValueError("Idioma inválido")
    with tempfile.TemporaryDirectory() as tmp:
        run(
            "yt-dlp",
            "--ignore-config",
            "--no-playlist",
            "--skip-download",
            "--write-subs",
            "--write-auto-subs",
            "--sub-langs",
            language,
            "--sub-format",
            "json3",
            "-o",
            tmp + "/track.%(ext)s",
            "--",
            info["url"],
        )
        files = list(Path(tmp).glob("*.json3"))
        if not files:
            return []
        out = []
        for event in json.loads(files[0].read_text())["events"]:
            body = "".join(s.get("utf8", "") for s in event.get("segs", [])).strip()
            if body and event.get("dDurationMs", 0) > 0:
                t = event["tStartMs"] / 1000
                out.append((t, t + event["dDurationMs"] / 1000, body))
        return out


def read_document(path):
    path = Path(path).resolve(strict=True)
    ext = path.suffix.lower()
    if ext in (".md", ".pdf"):
        text = (
            run("pdftotext", str(path), "-")
            if ext == ".pdf"
            else path.read_text(encoding="utf-8-sig")
        )
        return [
            (None, None, p[i : i + 1400])
            for p in re.split(r"\n\s*\n", text.strip())
            if p.strip()
            for i in range(0, len(p), 1400)
        ]
    if ext in (".mp3", ".wav", ".m4a", ".opus", ".mp4", ".webm", ".mkv", ".ogg"):
        return transcribe(path)
    if ext == ".vtt":
        raw = path.read_text(encoding="utf-8-sig")
        out = []

        def stamp(t):
            fields = t.split(":")
            return sum(float(f) * 60**i for i, f in enumerate(reversed(fields)))

        for block in re.split(r"\n\s*\n", raw):
            match = re.search(
                r"^([0-9:.]+) --> ([0-9:.]+)[^\n]*\n(.+)", block, re.M | re.S
            )
            if match:
                a, b = map(stamp, match.groups()[:2])
                body = re.sub("<[^>]*>", "", match[3]).strip()
                if body and 0 <= a < b:
                    out.append((a, b, body))
        return out
    return parse(path)
