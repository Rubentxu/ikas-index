"""Restricciones opcionales para gateways con Structured Outputs."""

TEXT = {"type": "string"}


def record(**fields):
    return dict(
        type="object",
        properties=fields,
        required=list(fields),
        additionalProperties=False,
    )


def array(items, limit):
    return dict(type="array", items=items, maxItems=limit)


def tuple_of(size):
    return dict(array(TEXT, size), minItems=size)


SCHEMAS = {
    "analysis": record(
        summary=TEXT,
        points=array(TEXT, 6),
        entities=array(tuple_of(2), 12),
        relations=array(tuple_of(4), 6),
    ),
    "claims": record(
        claims=array(record(text=TEXT, source={"type": "integer"}, quote=TEXT), 5)
    ),
    "translation": record(translation=TEXT),
    "summary": record(summary=TEXT),
}
