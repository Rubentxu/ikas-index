"""Operaciones locales de lectura, revisión y composición."""

import hashlib
import html
import json
import re

from .index import words
from .preview import canonical

SCHEMA = """
CREATE TABLE IF NOT EXISTS reviews(id TEXT,n INTEGER,kind TEXT,value TEXT,PRIMARY KEY(id,n,kind));
CREATE TABLE IF NOT EXISTS watches(question TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS jobs(job TEXT PRIMARY KEY,url TEXT,state TEXT,result TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS notes USING fts5(path UNINDEXED,body,revision UNINDEXED,tokenize='unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS proposals(token TEXT PRIMARY KEY,doc TEXT,state TEXT);
"""


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def safe(s):
    return re.sub(
        r"([\\\[\]<>!*_#`|])", r"\\\1", html.escape(" ".join(s.split()), quote=False)
    )


def citation(ref):
    stamp = ref["start"]
    label = safe(ref["title"])
    if stamp is not None:
        label += f" · {int(stamp) // 60:02}:{int(stamp) % 60:02}"
    if ref["url"]:
        label = f"[{label}]({ref['url']})"
    return f"> {safe(ref['quote'])}\n> — {label} · {ref['id']}#{ref['n']}"


class Library:
    def __init__(self, index):
        self.index = index
        self.db = index.db
        self.db.executescript(SCHEMA)

    def window(self, id: str, n: int, radius: int = 1):
        """Amplía una cita con segmentos vecinos."""
        if not 0 <= radius <= 10:
            raise ValueError("radius 0..10")
        rows = self.db.execute(
            "SELECT n,start,end,body FROM fragment WHERE id=? AND n BETWEEN ? AND ? ORDER BY n",
            (id, n - radius, n + radius),
        ).fetchall()
        if not any(r["n"] == n for r in rows):
            raise ValueError("Segmento desconocido")
        v = self.index.show(id)
        return [
            dict(
                id=id,
                n=r["n"],
                title=v["title"],
                quote=r["body"],
                start=r["start"],
                end=r["end"],
                url=v["url"]
                + (f"&t={int(r['start'])}s" if r["start"] is not None else "")
                if v["url"]
                else None,
            )
            for r in rows
        ]

    def review(self, id: str, n: int, kind: str, value: str = ""):
        """Marca un segmento como seen, saved o hidden. clear retira las marcas."""
        self.window(id, n, 0)
        if kind not in ("seen", "saved", "hidden", "clear"):
            raise ValueError("Marca desconocida")
        with self.db:
            if kind == "clear":
                self.db.execute("DELETE FROM reviews WHERE id=? AND n=?", (id, n))
            else:
                self.db.execute(
                    "INSERT INTO reviews VALUES(?,?,?,?) ON CONFLICT(id,n,kind) DO UPDATE SET value=excluded.value WHERE excluded.value<>''",
                    (id, n, kind, value),
                )
        return dict(id=id, n=n, status=kind)

    def bookmarks(self):
        """Recupera anotaciones y fragmentos guardados."""
        return [
            dict(self.window(r["id"], r["n"], 0)[0], annotation=r["value"])
            for r in self.db.execute(
                "SELECT * FROM reviews WHERE kind='saved' ORDER BY rowid DESC"
            )
        ]

    def playlist(self, question: str, seconds: int = 120, unseen: bool = True):
        """Selecciona pasajes distintos con duración conocida dentro del presupuesto."""
        if not 1 <= seconds <= 86400:
            raise ValueError("seconds 1..86400")
        skip = {
            (r["id"], r["n"])
            for r in self.db.execute(
                "SELECT * FROM reviews WHERE kind='hidden' OR (kind='seen' AND ?)",
                (unseen,),
            )
        }
        used = 0
        clips = []
        known = set()
        for ref in self.index.ranked(question):
            if (
                ref.get("via")
                or (ref["id"], ref["n"]) in skip
                or ref["start"] is None
                or ref["end"] is None
            ):
                continue
            tokens = frozenset(words(ref["quote"]))
            if not tokens or any(
                len(tokens & s) / len(tokens | s) >= 0.85 for s in known
            ):
                continue
            duration = ref["end"] - ref["start"]
            if duration > 0 and used + duration <= seconds:
                clips.append(ref)
                known.add(tokens)
                used += duration
                if len(clips) == 30:
                    break
        return dict(clips=clips, seconds=round(used, 3), budget=seconds)

    def watch(self, question: str, remove: bool = False):
        """Añade o retira una pregunta persistente."""
        if not question.strip():
            raise ValueError("Pregunta vacía")
        with self.db:
            self.db.execute(
                "DELETE FROM watches WHERE question=?"
                if remove
                else "INSERT OR IGNORE INTO watches VALUES(?)",
                (question,),
            )
        return dict(question=question, active=not remove)

    def digest(self):
        """Reevalúa preguntas guardadas contra los pasajes aún sin revisar."""
        from itertools import islice

        skip = set(
            map(
                tuple,
                self.db.execute(
                    "SELECT id,n FROM reviews WHERE kind IN ('seen','hidden')"
                ),
            )
        )

        def fresh(question):
            return (
                r
                for r in self.index.ranked(question)
                if not r.get("via") and (r["id"], r["n"]) not in skip
            )

        return [
            dict(question=q[0], sources=list(islice(fresh(q[0]), 3)))
            for q in self.db.execute("SELECT question FROM watches")
        ]

    def sync_notes(self, updates: list, paths: list):
        """Sincroniza solo el conjunto autorizado del plugin, sin leer rutas locales."""
        if not all(isinstance(p, str) and p.endswith(".md") for p in paths):
            raise ValueError("Rutas Markdown necesarias")
        current = {
            r[0]: r[1] for r in self.db.execute("SELECT path,revision FROM notes")
        }
        removed = set(current) - set(paths)
        changed = 0
        with self.db:
            for p in removed:
                self.db.execute("DELETE FROM notes WHERE path=?", (p,))
            for entry in updates:
                p, body = entry["path"], entry["body"]
                if p not in paths:
                    raise ValueError("Fuera del conjunto autorizado")
                rev = digest(body)
                if current.get(p) == rev:
                    continue
                self.db.execute("DELETE FROM notes WHERE path=?", (p,))
                self.db.execute("INSERT INTO notes VALUES(?,?,?)", (p, body, rev))
                changed += 1
        return dict(changed=changed, removed=len(removed))

    def recall(self, question: str):
        """Busca en las notas autorizadas y en las fuentes, manteniendo su procedencia."""
        terms = sorted(words(question))[:16]
        expr = " OR ".join('"' + s + '"' for s in terms)
        matches = (
            [
                dict(r)
                for r in self.db.execute(
                    "SELECT path,snippet(notes,1,'‹','›',' … ',24) AS excerpt,revision FROM notes WHERE notes MATCH ? ORDER BY rank LIMIT 8",
                    (expr,),
                )
            ]
            if expr
            else []
        )
        return dict(notes=matches, sources=self.index.search(question, 6))

    def propose(self, id: str, n: int):
        """Prepara una cita para revisión humana. No escribe en el vault."""
        ref = self.window(id, n, 0)[0]
        body = citation(ref)
        token = digest(body)
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO proposals VALUES(?,?,'pending')",
                (token, json.dumps(dict(ref=ref, markdown=body))),
            )
        return dict(
            token=token,
            markdown=body,
            status=self.db.execute(
                "SELECT state FROM proposals WHERE token=?", (token,)
            ).fetchone()[0],
        )

    def pending(self):
        """Muestra las citas pendientes de aprobación."""
        return [
            dict(token=r[0], **json.loads(r[1]))
            for r in self.db.execute(
                "SELECT token,doc FROM proposals WHERE state='pending' ORDER BY rowid"
            )
        ]

    def resolve(self, token: str, state: str):
        """Registra la resolución desde el editor."""
        if state not in ("inserted", "dismissed", "pending"):
            raise ValueError("Estado inválido")
        with self.db:
            if not self.db.execute(
                "UPDATE proposals SET state=? WHERE token=?", (state, token)
            ).rowcount:
                raise ValueError("Propuesta desconocida")
        return dict(token=token, state=state)

    def enqueue(self, url: str):
        """Encola un único vídeo de YouTube."""
        key, url = canonical(url)
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO jobs VALUES(?,?,'queued',NULL)", (key, url)
            )
        return self.jobs(key)[0]

    def jobs(self, job: str = ""):
        """Inspecciona la cola local."""
        return [
            dict(
                job=r[0],
                url=r[1],
                state=r[2],
                result=json.loads(r[3]) if r[3] else None,
            )
            for r in self.db.execute(
                "SELECT * FROM jobs WHERE ?='' OR job=? ORDER BY rowid", (job, job)
            )
        ]

    def control(self, job: str, action: str):
        """Cancela trabajos en cola o reanuda trabajos interrumpidos."""
        if action not in ("cancel", "resume"):
            raise ValueError("Usa cancel o resume")
        allowed = (
            ("queued",)
            if action == "cancel"
            else ("failed", "cancelled", "partial", "running")
        )
        with self.db:
            rows = self.jobs(job)
            if not rows or rows[0]["state"] not in allowed:
                raise ValueError("Transición inválida")
            self.db.execute(
                "UPDATE jobs SET state=?,result=NULL WHERE job=? AND state=?",
                (
                    "cancelled" if action == "cancel" else "queued",
                    job,
                    rows[0]["state"],
                ),
            )
        return self.jobs(job)[0]

    def work(self):
        """Consume un trabajo; la descarga respeta la caché del motor."""
        with self.db:
            row = self.db.execute(
                "UPDATE jobs SET state='running' WHERE job=(SELECT job FROM jobs WHERE state='queued' ORDER BY rowid LIMIT 1) RETURNING job,url"
            ).fetchone()
        if not row:
            return dict(state="idle")
        try:
            result = self.index.ingest(row[1])
            state = "partial" if result["status"] == "preview_only" else "done"
        except Exception as exc:
            result = dict(error=str(exc))
            state = "failed"
        with self.db:
            self.db.execute(
                "UPDATE jobs SET state=?,result=? WHERE job=?",
                (state, json.dumps(result), row[0]),
            )
        return self.jobs(row[0])[0]
