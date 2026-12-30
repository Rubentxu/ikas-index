"""Codificador local para paraphrase-multilingual-MiniLM-L12-v2."""

import hashlib
import sys
from functools import lru_cache
from pathlib import Path


def configured(name):
    folder = Path(sys.prefix) / "ikas-models" / name
    return str(folder) if (folder / ".ready").exists() else None


@lru_cache(maxsize=2)
def fingerprint(files):
    digest = hashlib.sha256()
    for path, _, _ in files:
        with path.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return "minilm-mean-v1:" + digest.hexdigest()


def identity(folder):
    files = [Path(folder) / f for f in ("model_quantized.onnx", "tokenizer.json")]
    return fingerprint(
        tuple((p, p.stat().st_size, p.stat().st_mtime_ns) for p in files)
    )


@lru_cache(maxsize=1)
def runtime(folder, version):
    import onnxruntime as ort

    ort.disable_telemetry_events()
    from tokenizers import Tokenizer

    tok = Tokenizer.from_file(str(Path(folder) / "tokenizer.json"))
    tok.enable_truncation(max_length=128)
    tok.enable_padding(pad_id=1, pad_token="<pad>")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    return tok, ort.InferenceSession(
        str(Path(folder) / "model_quantized.onnx"),
        options,
        providers=["CPUExecutionProvider"],
    )


def encode(folder, version, texts):
    import numpy as np

    tok, session = runtime(folder, version)
    out = []
    for i in range(0, len(texts), 16):
        batch = tok.encode_batch(texts[i : i + 16])
        mask = np.asarray([x.attention_mask for x in batch], dtype=np.int64)
        data = dict(
            input_ids=np.asarray([x.ids for x in batch], dtype=np.int64),
            attention_mask=mask,
            token_type_ids=np.zeros_like(mask),
        )
        hidden = session.run(
            None, {k.name: data[k.name] for k in session.get_inputs()}
        )[0]
        pooled = (hidden * mask[:, :, None]).sum(axis=1)
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        if not np.all(np.isfinite(norms) & (norms > 0)):
            raise ValueError("Vector local inválido")
        out.extend((pooled / norms).tolist())
    return out
