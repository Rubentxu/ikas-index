"""Ficha de navegación. Nunca se usa como transcripción."""

import json
import re
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

from .source import youtube


def canonical(url):
    u = urlsplit(youtube(url))
    parts = u.path.strip("/").split("/")
    if u.hostname == "youtu.be":
        key = parts[0]
    elif u.path == "/watch":
        key = parse_qs(u.query).get("v", [""])[0]
    elif len(parts) == 2 and parts[0] in ("live", "embed", "shorts"):
        key = parts[1]
    else:
        key = ""
    if not re.fullmatch("[a-zA-Z0-9_-]{11}", key):
        raise ValueError("Se espera un vídeo individual. Para listas usa sync.")
    return key, "https://www.youtube.com/watch?v=" + key


def chapters(description):
    rows = []
    for line in description.splitlines():
        m = re.fullmatch(r"\s*(?:(\d+):)?(\d{1,2}):([0-5]\d)\s+(.+)", line)
        if not m:
            continue
        h, minute, second, title = m.groups()
        t = int(h or 0) * 3600 + int(minute) * 60 + int(second)
        if rows and t <= rows[-1]["start"]:
            continue
        rows.append(dict(start=t, label=title.strip(), kind="chapter"))
    return rows


def parse_page(url, page):
    key, clean = canonical(url)

    def field(name):
        marker = '"' + name + '":'
        if marker not in page:
            raise ValueError("No se pudo leer la ficha pública de YouTube")
        return json.JSONDecoder().raw_decode(page.split(marker, 1)[1].lstrip())[0]

    if field("currentVideoEndpoint")["watchEndpoint"]["videoId"] != key:
        raise ValueError("La ficha no corresponde al vídeo solicitado")
    primary = field("videoPrimaryInfoRenderer")
    secondary = field("videoSecondaryInfoRenderer")
    title = primary["title"]["runs"][0]["text"]
    channel = secondary["owner"]["videoOwnerRenderer"]["title"]["runs"][0]["text"]
    rows = chapters(secondary.get("attributedDescription", {}).get("content", ""))
    return dict(id=key, url=clean, title=title, channel=channel, chapters=rows)


def fetch(url):
    _, clean = canonical(url)
    with urlopen(
        Request(clean, headers={"Accept-Language": "es-ES,es;q=0.9"}), timeout=20
    ) as r:
        return parse_page(clean, r.read(8000000).decode("utf-8", "replace"))
