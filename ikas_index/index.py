import hashlib
import json
import math
import os
import re
import sqlite3
import unicodedata
from pathlib import Path

from . import preview, source
from .models import Gateway

STOP = set(
    "qué que cómo como de del en sobre el la los las un una se con para por y o a es dicen dijeron hay me al del vídeo videos vídeos".split()
)


def words(s):
    s = "".join(
        c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)
    )
    return (
        set(re.findall(r"[\w+#]+", s.casefold()))
        - STOP
        - {
            "que",
            "como",
            "donde",
            "cuando",
            "minuto",
            "habla",
            "hablan",
            "explica",
            "explican",
            "video",
            "los",
            "las",
        }
    )


def lines(s):
    return " ".join(s.split())


def group(rows):
    batch = {}
    size = 0
    for i, (_, _, s) in enumerate(rows):
        if batch and size + len(s) > 5500:
            yield batch
            batch, size = {}, 0
        batch[str(i)] = s
        size += len(s) + 10
    if batch:
        yield batch


def valid_rows(values, size):
    if isinstance(values, list):
        for row in values:
            if (
                isinstance(row, list)
                and len(row) == size
                and all(isinstance(v, str) for v in row[:-1])
                and type(row[-1]) in (str, int)
            ):
                yield row


def analyze(g, rows):
    summaries, points, mentions, edges = [], [], set(), set()
    for batch in group(rows):
        if g.chat:
            r = g.generate(
                'Resume los fragmentos numerados. Formato {"summary":"...", "points":["..."], "entities":[["nombre literal","id"]], "relations":[["origen literal","verbo","destino literal","id"]]}. Cada id es la clave del fragmento donde aparecen literalmente sus entidades.',
                batch,
                "analysis",
            )
            summaries.append(lines(r["summary"]))
            if not isinstance(r["points"], list):
                raise ValueError("points debe ser una lista")
            points.extend(lines(p) for p in r["points"] if isinstance(p, str))

            def entity(name, i):
                name = lines(name).casefold()
                if 1 < len(name) <= 90 and name in batch.get(str(i), "").casefold():
                    mentions.add((int(i), name))
                    return name

            for name, i in valid_rows(r.get("entities"), 2):
                entity(name, i)
            for a, v, b, i in valid_rows(r.get("relations"), 4):
                a, b = entity(a, i), entity(b, i)
                if a and b and v.strip():
                    edges.add((int(i), a, lines(v)[:80], b))
        else:
            for i, s in batch.items():
                mentions.update(
                    (int(i), x.casefold()) for x in re.findall(r"\b[A-Z][\w+-]+", s)
                )
    if not g.chat:
        return rows[0][2][:500], [s for _, _, s in rows[1:5]], mentions, edges
    while len(summaries) > 1:
        summaries = [
            g.generate(
                'Sintetiza estos resúmenes sin añadir datos. Formato {"summary":"..."}',
                summaries[i : i + 5],
            )["summary"]
            for i in range(0, len(summaries), 5)
        ]
    return summaries[0], points, mentions, edges


class Index:
    def __init__(self, home=None):
        self.home = (
            Path(home or os.getenv("IK_HOME", "~/.local/share/ikas-index"))
            .expanduser()
            .resolve()
        )
        self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.aliases = {}
        if os.getenv("IK_GLOSSARY"):
            for name, translation in json.loads(
                Path(os.environ["IK_GLOSSARY"]).read_text()
            ).items():
                for word in words(name):
                    self.aliases[word] = words(translation)
        self.g = Gateway()
        self.db = sqlite3.connect(self.home / "index.db", timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS preview(id TEXT PRIMARY KEY,doc TEXT);
        CREATE TABLE IF NOT EXISTS video(id TEXT PRIMARY KEY,meta TEXT,summary TEXT,points TEXT,chat TEXT,embed TEXT);
        CREATE TABLE IF NOT EXISTS fragment(id TEXT REFERENCES video ON DELETE CASCADE,n INTEGER,start REAL,end REAL,body TEXT,vec TEXT,PRIMARY KEY(id,n));
        CREATE TABLE IF NOT EXISTS mention(id TEXT,n INTEGER,name TEXT,PRIMARY KEY(id,n,name),FOREIGN KEY(id,n) REFERENCES fragment ON DELETE CASCADE);
        CREATE INDEX IF NOT EXISTS names ON mention(name);
        CREATE TABLE IF NOT EXISTS relation(id TEXT,n INTEGER,src TEXT,verb TEXT,dst TEXT,FOREIGN KEY(id,n) REFERENCES fragment ON DELETE CASCADE);
        """)

    def list(self):
        return [
            dict(
                json.loads(r["meta"]),
                summary=r["summary"],
                chat=r["chat"],
                embed=r["embed"],
            )
            for r in self.db.execute("SELECT * FROM video ORDER BY rowid DESC")
        ]

    def show(self, id):
        r = self.db.execute("SELECT * FROM video WHERE id=?", (id,)).fetchone()
        if not r:
            raise ValueError("Vídeo desconocido")
        return dict(
            json.loads(r["meta"]),
            summary=r["summary"],
            points=json.loads(r["points"]),
            chat=r["chat"],
            embed=r["embed"],
            entities=[
                x[0]
                for x in self.db.execute(
                    "SELECT DISTINCT name FROM mention WHERE id=? ORDER BY name", (id,)
                )
            ],
            relations=[
                dict(x)
                for x in self.db.execute("SELECT * FROM relation WHERE id=?", (id,))
            ],
        )

    def inspect(self, url):
        doc = preview.fetch(url)
        with self.db as c:
            c.execute(
                "INSERT OR REPLACE INTO preview VALUES(?,?)",
                (doc["id"], json.dumps(doc)),
            )
        return dict(doc, status="indexed" if self.exists(doc["id"]) else "preview_only")

    def previews(self):
        return [
            dict(
                json.loads(row[0]),
                status="indexed" if self.exists(row[1]) else "preview_only",
            )
            for row in self.db.execute("SELECT doc,id FROM preview")
        ]

    def locate(self, question):
        terms = words(question)
        hits = []
        for doc in self.previews():
            for row in doc["chapters"]:
                score = len(terms & words(row["label"]))
                if score:
                    hits.append(
                        dict(
                            row,
                            id=doc["id"],
                            title=doc["title"],
                            url=doc["url"] + "&t=" + str(row["start"]) + "s",
                            score=score,
                        )
                    )
        return sorted(hits, key=lambda x: -x["score"])[:20]

    def ingest(self, url, after=None, match=None):
        key, url = preview.canonical(url)
        if self.exists(key):
            return {"id": key, "status": "cached"}
        try:
            meta = source.metadata(url, after, match)
        except (PermissionError, FileNotFoundError, RuntimeError) as exc:
            reason = (
                "yt_dlp_missing" if isinstance(exc, FileNotFoundError) else str(exc)
            )
            try:
                doc = self.inspect(url)
            except Exception:
                raise RuntimeError(reason + "; ficha pública no disponible") from exc
            return dict(
                doc,
                reason=reason,
                next_action="Importar SRT con load --url o reintentar ingest",
                filters_verified=False,
            )
        if meta and meta["id"] != key:
            raise ValueError("yt-dlp devolvió otro vídeo")
        if not meta:
            return {"status": "filtered"}
        if self.exists(meta["id"]):
            return {"id": meta["id"], "status": "cached"}
        if os.getenv("IK_SUB_LANG"):
            try:
                rows = source.captions(meta, os.environ["IK_SUB_LANG"])
            except (OSError, ValueError, RuntimeError, KeyError):
                rows = []
            if rows:
                return dict(self._save(meta, rows), via="subtitles")
        path = source.audio(self.home, meta)
        cache = path.with_suffix(".json")
        if cache.exists():
            rows = json.loads(cache.read_text())
        else:
            rows = source.transcribe(path)
            if rows:
                import tempfile

                with tempfile.NamedTemporaryFile(
                    mode="w", dir=self.home, delete=False
                ) as f:
                    json.dump(rows, f)
                Path(f.name).replace(cache)
        return self._save(meta, rows)

    def exists(self, id):
        return bool(self.db.execute("SELECT 1 FROM video WHERE id=?", (id,)).fetchone())

    def load(self, path, title=None, channel="Local", url=None):
        rows = source.read_document(path)
        key = hashlib.sha256(json.dumps([rows, url, channel]).encode()).hexdigest()[:24]
        if url:
            key, url = preview.canonical(url)
            row = self.db.execute(
                "SELECT doc FROM preview WHERE id=?", (key,)
            ).fetchone()
            if row:
                doc = json.loads(row[0])
                title = title or doc["title"]
                if channel == "Local":
                    channel = doc["channel"]
        if self.exists(key):
            prev = [(r["start"], r["end"], r["body"]) for r in self.fragments(key)]
            if prev != [tuple(row) for row in rows]:
                raise ValueError(
                    "Conflicto de contenido para "
                    + key
                    + ". Se conserva la fuente existente. Importa otra versión sin --url para comparar."
                )
            return {"id": key, "status": "cached"}
        return self._save(
            dict(
                id=key,
                title=title or Path(path).stem,
                channel=channel,
                url=source.youtube(url) if url else None,
                duration=None,
            ),
            rows,
        )

    def rebuild(self, id):
        meta = self.show(id)
        rows = [
            tuple(x)
            for x in self.db.execute(
                "SELECT start,end,body FROM fragment WHERE id=? ORDER BY n", (id,)
            )
        ]
        return self._save(
            {k: meta[k] for k in ("id", "title", "channel", "url", "duration")}, rows
        )

    def _save(self, meta, rows):
        if not rows:
            raise ValueError("Transcripción vacía")
        id = meta["id"]
        summary, points, mentions, edges = analyze(self.g, rows)
        vectors = self.g.vectors([s for _, _, s in rows])
        with self.db as c:
            c.execute("DELETE FROM video WHERE id=?", (id,))
            c.execute(
                "INSERT INTO video VALUES(?,?,?,?,?,?)",
                (
                    id,
                    json.dumps(meta),
                    summary,
                    json.dumps(points),
                    self.g.chat,
                    self.g.embed,
                ),
            )
            c.executemany(
                "INSERT INTO fragment VALUES(?,?,?,?,?,?)",
                [
                    (id, i, a, b, s, json.dumps(vectors[i]))
                    for i, (a, b, s) in enumerate(rows)
                ],
            )
            c.executemany(
                "INSERT INTO mention VALUES(?,?,?)", [(id, *m) for m in mentions]
            )
            c.executemany(
                "INSERT INTO relation VALUES(?,?,?,?,?)", [(id, *e) for e in edges]
            )
        return dict(
            status="indexed",
            id=id,
            fragments=len(rows),
            relations=len(edges),
            chat=self.g.chat,
            embed=self.g.embed,
        )

    def fragments(self, id):
        if not self.exists(id):
            raise ValueError("Vídeo desconocido")
        return [
            dict(x)
            for x in self.db.execute(
                "SELECT n,start,end,body FROM fragment WHERE id=? ORDER BY n", (id,)
            )
        ]

    def search(self, question, k=6):
        if not 1 <= k <= 30 or not question.strip():
            raise ValueError("Pregunta vacía o límite fuera de 1..30")
        return self.ranked(question)[:k]

    def ranked(self, question):
        if not question.strip():
            raise ValueError("Pregunta vacía")
        terms = words(question)
        q = self.g.vectors([question])[0]
        scores, refs, matched = {}, {}, {}
        videos = {v["id"]: v for v in self.list()}
        for r in self.db.execute("SELECT * FROM fragment ORDER BY id,n"):
            v = videos[r["id"]]
            key = (r["id"], r["n"])
            tokens = words(r["body"])
            matched[key] = {
                term
                for term in terms
                if term in tokens or self.aliases.get(term, set()) & tokens
            }
            lexical = len(matched[key]) / max(1, len(terms))
            semantic = 0
            if q and v["embed"] == self.g.embed:
                vec = json.loads(r["vec"])
                semantic = math.sumprod(q, vec)
            if lexical or semantic >= (0.45 if self.g.onnx else 0.35):
                # En empates de cobertura prima el pasaje que desarrolla el término.
                repeated = sum(
                    min(
                        2,
                        len(
                            re.findall(
                                r"\b" + re.escape(term) + r"\b", r["body"].casefold()
                            )
                        ),
                    )
                    - 1
                    for term in terms & tokens
                )
                scores[key] = lexical + max(0, semantic) + max(0, repeated) * 0.00001
            url = v["url"]
            if url and r["start"] is not None:
                url += ("&" if "?" in url else "?") + "t=" + str(int(r["start"])) + "s"
            refs[key] = dict(
                id=key[0],
                n=key[1],
                title=v["title"],
                channel=v["channel"],
                start=r["start"],
                end=r["end"],
                quote=r["body"],
                url=url,
            )
        # Premia términos complementarios separados por cortes de subtítulos.
        for key in scores:
            start = refs[key]["start"]
            if start is None or not matched[key]:
                continue
            extra = set()
            for offset in (-1, 1):
                neighbor = (key[0], key[1] + offset)
                other = refs.get(neighbor, {}).get("start")
                if other is not None and abs(other - start) <= 15:
                    extra.update(matched[neighbor] - matched[key])
            scores[key] += min(0.45, len(extra) * 0.25) / max(1, len(terms))
        seeds = sorted(scores, key=scores.get, reverse=True)[:3]
        for key in seeds:
            neighbors = self.db.execute(
                """WITH seed AS (SELECT name FROM mention WHERE id=? AND n=?),
                related AS (SELECT dst AS name FROM relation JOIN seed ON src=seed.name
                            UNION SELECT src FROM relation JOIN seed ON dst=seed.name)
                SELECT DISTINCT m.id,m.n FROM mention m JOIN related USING(name) ORDER BY m.id,m.n LIMIT 50""",
                key,
            )
            for pair in neighbors:
                other = tuple(pair)
                if other not in scores:
                    scores[other] = 0.12
                    refs[other]["via"] = "relation"
            for row in self.db.execute(
                """SELECT DISTINCT b.id,b.n FROM mention a JOIN mention b ON a.name=b.name
                WHERE a.id=? AND a.n=? ORDER BY b.id,b.n LIMIT 50""",
                key,
            ):
                other = tuple(row)
                if other not in scores:
                    scores[other] = 0.1
                    refs[other]["via"] = "shared_entity"
        return [refs[x] for x in sorted(scores, key=scores.get, reverse=True)]

    def ask(self, question, k=6):
        refs = self.search(question, k)
        if not refs:
            hits = self.locate(question)
            return dict(
                mode="navigation_only" if hits else "no_evidence",
                sources=[],
                chapters=hits,
                claims=[],
            )
        if not self.g.chat:
            return dict(mode="extracts", sources=refs)
        r = self.g.generate(
            'Lee los textos en orden. Respeta las negaciones y correcciones. Busca la frase que responde directamente y cópiala antes de interpretar. Formato {"claims":[{"text":"hecho","source":1,"quote":"cita literal"}]}. Si falta evidencia devuelve claims vacío.',
            dict(
                question=question,
                texts={
                    str(i): x["quote"]
                    for i, x in sorted(
                        enumerate(refs, 1), key=lambda p: (p[1]["id"], p[1]["n"])
                    )
                },
            ),
            "claims",
        )
        claims = []
        for claim in r.get("claims") if isinstance(r.get("claims"), list) else []:
            if (
                not isinstance(claim, dict)
                or not all(
                    isinstance(claim.get(k), str) and claim[k].strip()
                    for k in ("text", "quote")
                )
                or not re.fullmatch(r"[1-9][0-9]?", str(claim.get("source")))
            ):
                continue
            n = int(claim["source"])
            quote = claim["quote"].strip()
            if (
                1 <= n <= len(refs)
                and len(quote) >= 3
                and quote in refs[n - 1]["quote"]
            ):
                claims.append(
                    dict(
                        text=refs[n - 1]["quote"],
                        interpretation=claim["text"],
                        verified_interpretation=False,
                        source=n,
                        quote=quote,
                    )
                )
        return dict(mode="cited" if claims else "extracts", claims=claims, sources=refs)

    def translate(self, id, n: int, language="español"):
        if not self.g.chat:
            raise ValueError("Configura IK_CHAT para traducir")
        if not re.fullmatch(r"[a-zA-ZáéíóúñüÁÉÍÓÚÑÜ -]{2,40}", language):
            raise ValueError("Idioma no válido")
        rows = self.fragments(id)
        if not 0 <= n < len(rows):
            raise ValueError("Fragmento desconocido")
        row = rows[n]
        r = self.g.generate(
            'You are a professional translator. Translate the entire source text faithfully into the target language, preserving all nouns, ingredients and proper names. Devuelve {"translation":"..."} sin comentarios.',
            dict(language=language, text=row["body"]),
            "translation",
        )
        if not isinstance(r.get("translation"), str) or not r["translation"].strip():
            raise ValueError("Traducción vacía")
        return dict(
            id=id,
            **row,
            verified_translation=False,
            language=language,
            translation=r["translation"].strip(),
        )

    def graph(self, name):
        name = lines(name).casefold()
        links = [
            dict(x)
            for x in self.db.execute(
                "SELECT * FROM relation WHERE src=? OR dst=? ORDER BY id,n LIMIT 100",
                (name, name),
            )
        ]
        matches = [
            dict(x)
            for x in self.db.execute(
                """SELECT f.id,f.n,f.start,f.body,json_extract(v.meta,'$.channel') channel,
                   json_extract(v.meta,'$.title') title FROM mention m JOIN fragment f USING(id,n)
                   JOIN video v USING(id) WHERE m.name=? ORDER BY f.id,f.n LIMIT 100""",
                (name,),
            )
        ]
        return dict(entity=name, mentions=matches, relations=links)

    def note(self, id):
        v = self.show(id)
        front = {
            k: v[k]
            for k in ("id", "title", "channel", "url", "duration", "chat", "embed")
        }
        header = "\n".join(
            k + ": " + json.dumps(val, ensure_ascii=False) for k, val in front.items()
        )
        topics = " ".join(
            "[[" + name + "]]"
            for name in v["entities"]
            if re.fullmatch(r"[\w .+#-]+", name)
        )
        from .library import safe

        points = "\n".join("- " + safe(p) for p in v["points"])
        return f"---\n{header}\n---\n# {safe(v['title'])}\n\n{safe(v['summary'])}\n\n## Puntos clave\n\n{points}\n\n## Temas\n\n{topics}\n"

    def srt(self, id):
        def stamp(t):
            if t is None:
                raise ValueError(
                    "Faltan tiempos o fin del último segmento. Usa fragments o importa un SRT."
                )
            total, ms = divmod(round(t * 1000), 1000)
            minutes, seconds = divmod(total, 60)
            hours, minutes = divmod(minutes, 60)
            return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"

        rows = self.fragments(id)
        if not rows:
            raise ValueError("Vídeo desconocido")
        return "\n\n".join(
            f"{r['n'] + 1}\n{stamp(r['start'])} --> {stamp(r['end'])}\n{r['body']}"
            for r in rows
        )
