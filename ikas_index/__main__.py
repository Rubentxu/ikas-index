import argparse
import importlib.util
import json
import sys
from pathlib import Path

from . import Index, server, source


def emit(value):
    print(json.dumps(value, ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(prog="ikas-index")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for cmd in ["doctor", "list", "mcp", "previews"]:
        sub.add_parser(cmd)
    for cmd in ["show", "fragments", "note", "srt", "rebuild"]:
        sub.add_parser(cmd).add_argument("id")
    sub.add_parser("inspect").add_argument("url")
    sub.add_parser("locate").add_argument("question")
    sub.add_parser("graph").add_argument("name")
    for cmd in ["ask", "search"]:
        p = sub.add_parser(cmd)
        p.add_argument("question")
        p.add_argument("-k", type=int, default=6)
    p = sub.add_parser("load")
    p.add_argument("path")
    p.add_argument("--title")
    p.add_argument("--url")
    p.add_argument("--channel", default="Local")
    for cmd in ["ingest", "sync"]:
        p = sub.add_parser(cmd)
        p.add_argument("url" if cmd == "ingest" else "file")
        p.add_argument("--after")
        p.add_argument("--match")
        if cmd == "sync":
            p.add_argument("--limit", type=int, default=10)
    frames = sub.add_parser("frames")
    frames.add_argument("id")
    frames.add_argument("path")
    frames.add_argument("--limit", type=int, default=6)
    sub.add_parser("discover")
    sub.add_parser("call").add_argument("operation")
    args = vars(parser.parse_args())
    cmd = args.pop("cmd")
    index = Index()
    if cmd == "frames":
        from .visual import frames

        return emit(frames(index, **args))
    if cmd in ("call", "discover"):
        from .operations import Operations

        ops = Operations(index, "local")
        return emit(
            ops.discover()
            if cmd == "discover"
            else ops.call(args["operation"], json.load(sys.stdin))
        )
    if cmd == "mcp":
        return server.serve(index)
    if cmd == "doctor":
        return emit(
            dict(
                home=str(index.home),
                commands={
                    s: source.executable(s) for s in ["yt-dlp", "ffmpeg", "ffprobe"]
                },
                faster_whisper=bool(importlib.util.find_spec("faster_whisper")),
                chat=index.g.chat,
                embed=index.g.embed,
            )
        )
    if cmd == "sync":
        urls = Path(args.pop("file")).read_text().splitlines()
        limit = args.pop("limit")
        failed = 0
        for url in dict.fromkeys(
            l.strip() for l in urls if l.strip() and not l.strip().startswith("#")
        ):
            try:
                raw = source.run(
                    "yt-dlp",
                    "--ignore-config",
                    "--flat-playlist",
                    "--playlist-end",
                    str(limit),
                    "--print",
                    "id",
                    "--",
                    source.youtube(url),
                )
            except Exception as exc:
                emit(dict(url=url, error=str(exc)))
                failed += 1
                continue
            for key in dict.fromkeys(raw.splitlines()):
                try:
                    if not index.exists(key):
                        result = index.ingest(
                            "https://www.youtube.com/watch?v=" + key, **args
                        )
                        emit(result)
                        failed += int(result["status"] == "preview_only")
                except Exception as exc:
                    emit(dict(id=key, error=str(exc)))
                    failed += 1
        return int(bool(failed))
    result = getattr(index, cmd)(**args)
    if cmd == "ingest" and result["status"] == "preview_only":
        emit(result)
        return 2
    print(result) if cmd in ("note", "srt") else emit(result)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(json.dumps(dict(error=str(exc))), file=sys.stderr)
        sys.exit(1)
