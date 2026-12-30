"""Repaso basado en pasajes y comparación de cobertura léxica."""

import time

from .index import words


class Study:
    def __init__(self, library):
        self.lib = library
        self.db = library.db
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS cards(id TEXT,n INTEGER,prompt TEXT,due INTEGER,days INTEGER,PRIMARY KEY(id,n))"""
        )

    def card(self, id: str, n: int, prompt: str):
        """Crea una tarjeta con un fragmento como respuesta verificable."""
        self.lib.window(id, n, 0)
        if not prompt.strip():
            raise ValueError("Falta la pregunta")
        with self.db:
            self.db.execute(
                "INSERT INTO cards VALUES(?,?,?,0,0) ON CONFLICT(id,n) DO UPDATE SET prompt=excluded.prompt",
                (id, n, prompt),
            )
        return dict(id=id, n=n, prompt=prompt)

    def due(self):
        """Hasta veinte preguntas pendientes con sus respuestas originales."""
        return [
            dict(prompt=r["prompt"], answer=self.lib.window(r["id"], r["n"], 0)[0])
            for r in self.db.execute(
                "SELECT * FROM cards WHERE due<=? ORDER BY due LIMIT 20",
                (int(time.time()),),
            )
        ]

    def grade(self, id: str, n: int, remembered: bool):
        """Programa el repaso a 10 minutos si fallas o a 1, 2, 4… días si aciertas."""
        with self.db:
            row = self.db.execute(
                "SELECT days FROM cards WHERE id=? AND n=?", (id, n)
            ).fetchone()
            if not row:
                raise ValueError("Tarjeta inexistente")
            days = min(90, max(1, row[0] * 2)) if remembered else 0
            due = int(time.time()) + (days * 86400 or 600)
            self.db.execute(
                "UPDATE cards SET days=?,due=? WHERE id=? AND n=?", (days, due, id, n)
            )
        return dict(days=days, due=due)

    def compare(self, left: str, right: str):
        """Compara vocabulario entre fuentes sin inferir contradicciones ni dominio personal."""

        def tokens(id):
            if not self.lib.index.exists(id):
                raise ValueError("Fuente desconocida")
            groups = {}
            for r in self.lib.index.fragments(id):
                for w in words(r["body"]):
                    if len(w) >= 4:
                        groups.setdefault(w, []).append(r["n"])
            return groups

        a, b = tokens(left), tokens(right)

        def top(d, keys):
            return [
                dict(term=w, segments=d[w][:5])
                for w in sorted(keys, key=lambda w: (-len(d[w]), w))[:20]
            ]

        return dict(
            left_only=top(a, a.keys() - b.keys()),
            right_only=top(b, b.keys() - a.keys()),
            common=top(a, a.keys() & b.keys()),
        )

    def related(self, id: str, n: int):
        """Busca explicaciones en otras fuentes a partir del vocabulario de un fragmento."""
        original = self.lib.window(id, n, 0)[0]
        return [
            r
            for r in self.lib.index.ranked(original["quote"])
            if r["id"] != id and not r.get("via")
        ][:6]

    def questions(self):
        """Encuentra tareas Markdown abiertas con signo de interrogación en las notas autorizadas."""
        import re

        out = []
        for path, body in self.db.execute("SELECT path,body FROM notes ORDER BY path"):
            fence = None
            for line in body.splitlines():
                line = re.sub(r"^(?:[ \t]*>[ \t]?)*", "", line).strip()
                if fence:
                    if re.fullmatch(fence[0] + "{" + str(len(fence)) + ",}", line):
                        fence = None
                    continue
                opener = re.match(r"(```+|~~~+)", line)
                if opener:
                    fence = opener[1]
                    continue
                task = re.fullmatch(
                    r"(?:[-*+]|\d+[.)])\s+\[ \]\s+(.+\?)(?:\s+(?:[#^]\S+|[📅⏳🛫]\s*\d{4}-\d{2}-\d{2}))*",
                    line,
                )
                if task:
                    out.append(dict(path=path, question=task[1]))
                    if len(out) == 100:
                        return out
        return out
