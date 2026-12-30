#!/usr/bin/env python3
import importlib.machinery
import json
import os
import sys
import threading
import time
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ["CUDA_VISIBLE_DEVICES"] = ""

# Text-only CPU mode: avoid torchcodec FFmpeg dlopen requirement from multimodal audio/video helper
_tc = types.ModuleType("torchcodec")
_tc.__version__ = "0.10.0"
_tc.__spec__ = importlib.machinery.ModuleSpec("torchcodec", None)
_tcd = types.ModuleType("torchcodec.decoders")
_tcd.__spec__ = importlib.machinery.ModuleSpec("torchcodec.decoders", None)
_tc.decoders = _tcd
sys.modules["torchcodec"] = _tc
sys.modules["torchcodec.decoders"] = _tcd

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

MODEL_ID = os.environ.get("EMBED_MODEL", "tencent/WeMM-Embedding-Omni-0.9B")
HOST = os.environ.get("EMBED_HOST", "127.0.0.1")
PORT = int(os.environ.get("EMBED_PORT", "8081"))
DEFAULT_DIM = int(os.environ.get("EMBED_DIM", "1024"))

torch.set_num_threads(min(6, os.cpu_count() or 4))

print(f"[embed-server] Loading {MODEL_ID} on CPU (threads={torch.get_num_threads()})...", flush=True)
t0 = time.perf_counter()
model = SentenceTransformer(MODEL_ID, trust_remote_code=True, device="cpu")
print(f"[embed-server] Loaded {MODEL_ID} in {time.perf_counter() - t0:.1f}s", flush=True)

_lock = threading.Lock()
_cache: dict[tuple[str, int], list[float]] = {}


def encode_texts(texts: list[str], dim: int) -> list[list[float]]:
    out: list[list[float] | None] = [None] * len(texts)
    missing_idx: list[int] = []
    missing_texts: list[str] = []
    for i, txt in enumerate(texts):
        key = (txt, dim)
        cached = _cache.get(key)
        if cached is not None:
            out[i] = cached
        else:
            missing_idx.append(i)
            missing_texts.append(txt)

    if missing_texts:
        with _lock:
            vecs = model.encode(missing_texts, normalize_embeddings=True, convert_to_numpy=True)
        if vecs.ndim == 1:
            vecs = vecs[None, :]
        for idx, txt, vec in zip(missing_idx, missing_texts, vecs):
            v = vec.astype(np.float32)
            if 0 < dim < v.shape[0]:
                v = v[:dim]
                n = float(np.linalg.norm(v))
                if n > 1e-12:
                    v = v / n
            lst = [round(float(x), 6) for x in v.tolist()]
            _cache[(txt, dim)] = lst
            out[idx] = lst

    return [x if x is not None else [] for x in out]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"[embed-server] {self.address_string()} - {fmt % args}", flush=True)

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._send_json(200, {
                "status": "ok",
                "model": MODEL_ID,
                "device": "cpu",
                "dimensions": DEFAULT_DIM,
                "cached_entries": len(_cache),
            })
        elif self.path == "/v1/models":
            self._send_json(200, {
                "object": "list",
                "data": [{"id": MODEL_ID, "object": "model", "owned_by": "local-cpu"}],
            })
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/v1/embeddings":
            self._send_json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            req = json.loads(raw)
            inp = req.get("input", "")
            if isinstance(inp, str):
                texts = [inp]
            elif isinstance(inp, list):
                texts = [str(x) for x in inp]
            else:
                self._send_json(400, {"error": "input must be string or list of strings"})
                return
            dim = int(req.get("dimensions") or DEFAULT_DIM)
            t0 = time.perf_counter()
            embeddings = encode_texts(texts, dim)
            ms = (time.perf_counter() - t0) * 1000.0
            print(f"[embed-server] /v1/embeddings n={len(texts)} dim={dim} time={ms:.1f}ms", flush=True)
            data = [
                {"object": "embedding", "index": i, "embedding": emb}
                for i, emb in enumerate(embeddings)
            ]
            self._send_json(200, {
                "object": "list",
                "model": MODEL_ID,
                "data": data,
                "usage": {"prompt_tokens": sum(len(t.split()) for t in texts), "total_tokens": sum(len(t.split()) for t in texts)},
            })
        except Exception as e:
            self._send_json(500, {"error": str(e)})


if __name__ == "__main__":
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"[embed-server] Ready on http://{HOST}:{PORT}/v1/embeddings", flush=True)
    srv.serve_forever()
