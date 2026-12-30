import json
import os
import sys
import tempfile

from ikas_index import Index

os.environ["IK_HOME"] = tempfile.mkdtemp()
i = Index()
url = "https://www.youtube.com/watch?v=YKhldkWFodg"
r = i.load(sys.argv[1], url=url)
tests = [
    ("sombras suaves", 78, 100),
    ("oclusión ambiental", 94, 120),
    ("renderizado basado en física", 200, 216),
    ("mapas de normales", 269, 325),
    ("instancias de GPU para césped", 455, 470),
    ("resplandor en objetos emisivos", 740, 758),
    ("MCP y Kubernetes", None, None),
    ("soft shadows", 78, 100),
    ("ambient occlusion", 94, 120),
    ("physically based rendering", 200, 216),
    ("GPU instancing grass", 455, 470),
    ("bloom emissive", 740, 758),
]
out = []
for q, a, b in tests:
    refs = i.search(q, 1)
    t = refs[0]["start"] if refs else None
    ok = not refs if a is None else t is not None and a <= t <= b
    n = refs[0]["n"] if refs else None
    out.append(dict(question=q, expected=[a, b], start=t, n=n, passed=ok))
print(json.dumps(out, ensure_ascii=False, indent=2))
