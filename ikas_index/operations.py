"""Contrato compartido por SDK, CLI, plugin y MCP."""

import inspect
import json

from .library import Library
from .study import Study

READ = {
    "list": "Fuentes indexadas",
    "show": "Ficha de una fuente",
    "fragments": "Segmentos originales",
    "previews": "Fichas parciales",
    "locate": "Busca capítulos",
    "graph": "Menciones y relaciones",
    "ask": "Devuelve citas y, si hay modelo, afirmaciones",
    "translate": "Traduce un fragmento con el modelo local y conserva original y tiempos",
    "search": "Busca fragmentos con tiempos",
    "note": "Genera Markdown sin escribir en disco",
}
LOCAL = {"load", "ingest", "inspect", "rebuild"}
CHANGES = {"card", "grade", "review", "watch", "propose", "enqueue"}
PRIVATE = {"resolve", "sync_notes", "work", "control"}
TYPES = {str: "string", int: "integer", bool: "boolean", list: "array"}


class Operations:
    def __init__(self, index, scope="read"):
        if scope not in ("read", "curate", "local"):
            raise ValueError("Perfil inválido")
        self.index = index
        self.scope = scope
        lib = Library(index)
        self.methods = {k: getattr(index, k) for k in READ}
        study = Study(lib)
        # Permisos explícitos. Añadir un método al dominio no lo publica en MCP.
        permitted = {
            "window",
            "bookmarks",
            "playlist",
            "digest",
            "recall",
            "pending",
            "jobs",
            "due",
            "compare",
            "related",
            "questions",
        }
        if scope in ("curate", "local"):
            permitted.update(CHANGES)
        if scope == "local":
            permitted.update(PRIVATE)
        for name in sorted(permitted):
            self.methods[name] = getattr(lib if hasattr(lib, name) else study, name)
        if scope == "local":
            self.methods.update({k: getattr(index, k) for k in LOCAL})
        self.methods.update(
            discover=self.discover, describe=self.describe, execute=self.execute
        )

    def describe(self, name: str):
        """Obtiene el esquema de una operación."""
        if name not in self.methods:
            raise ValueError(f"Operación desconocida: {name}. Consulta discover.")
        f = self.methods[name]
        props = {}
        required = []
        for key, p in inspect.signature(f).parameters.items():
            kind = (
                p.annotation
                if p.annotation != inspect.Parameter.empty
                else type(p.default)
                if p.default not in (None, inspect.Parameter.empty)
                else str
            )
            props[key] = {"type": TYPES[kind]}
            if p.default == inspect.Parameter.empty:
                required.append(key)
            elif p.default is not None:
                props[key]["default"] = p.default
        return dict(
            name=name,
            description=READ.get(name) or inspect.getdoc(f) or name,
            inputSchema=dict(
                type="object",
                properties=props,
                required=required,
                additionalProperties=False,
            ),
            annotations=dict(readOnlyHint=name not in CHANGES | PRIVATE | LOCAL),
        )

    def discover(self):
        """Lista operaciones, permisos y ejemplos sin volcar datos del usuario."""
        return dict(
            version="0.5.0",
            scope=self.scope,
            operations=sorted(self.methods),
            example=[
                {"op": "search", "args": {"question": "MCP", "k": 2}},
                {
                    "op": "window",
                    "args": {"id": {"ref": "0.0.id"}, "n": {"ref": "0.0.n"}},
                },
            ],
        )

    def call(self, name, args):
        if name not in self.methods or not isinstance(args, dict):
            raise ValueError("Operación no disponible o argumentos inválidos")
        schema = self.describe(name)["inputSchema"]
        if (
            set(schema["required"]) - args.keys()
            or args.keys() - schema["properties"].keys()
        ):
            raise ValueError("Faltan o sobran argumentos")
        for key, v in args.items():
            if TYPES.get(type(v)) != schema["properties"][key]["type"]:
                raise ValueError("Tipo incorrecto: " + key)
        return self.methods[name](**args)

    def execute(self, steps: list):
        """Receta de lectura de 1 a 12 pasos. Usa {"ref":"0.0.id"} para referenciar resultados anteriores."""
        if not 1 <= len(steps) <= 12:
            raise ValueError("Se permiten 1..12 pasos")
        out = []

        def resolve(v):
            if not isinstance(v, dict) or set(v) != {"ref"}:
                return v
            ref = v["ref"]
            if not isinstance(ref, str):
                raise ValueError("ref debe ser texto")
            item = out
            for part in ref.split("."):
                if (
                    isinstance(item, list)
                    and part.isdecimal()
                    and int(part) < len(item)
                ):
                    item = item[int(part)]
                elif isinstance(item, dict) and part in item:
                    item = item[part]
                else:
                    raise ValueError(
                        f"Referencia {ref} sin resultado. Comprueba los resultados del paso anterior."
                    )
            return item

        for i, s in enumerate(steps):
            try:
                if (
                    not isinstance(s, dict)
                    or not isinstance(s.get("op"), str)
                    or not isinstance(s.get("args", {}), dict)
                    or set(s) - {"op", "args"}
                ):
                    raise ValueError("Se requiere op y un objeto args opcional")
                name = s["op"]
                if (
                    name == "execute"
                    or not self.describe(name)["annotations"]["readOnlyHint"]
                ):
                    raise ValueError("Las recetas admiten solo lecturas simples")
                result = self.call(
                    name, {k: resolve(v) for k, v in s.get("args", {}).items()}
                )
            except ValueError as exc:
                raise ValueError(f"Paso {i}: {exc}") from exc
            out.append(result)
            if len(json.dumps(out)) > 2000000:
                raise ValueError("Reduce el tamaño de la consulta")
        return dict(result=out[-1], receipt=[s["op"] for s in steps])
