"""Single, cached client for the Param 2 Embedding API."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


def _load_env() -> None:
    path = Path(".env.local")
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_cache_lock = threading.Lock()

DEMO_VECTORS = Path(__file__).resolve().parent / "data" / "demo_vectors.json"


class Param2Client:
    def __init__(self, cache_path: str = ".cache/embeddings.json", timeout: float = 45,
                 retries: int = 2) -> None:
        _load_env()
        self.url = os.environ.get("PARAM_API_URL", "")
        self.key = os.environ.get("PARAM_API_KEY", "")
        self.timeout, self.retries = timeout, retries
        self.cache_path = Path(cache_path)
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.cache: dict[str, list[float]] = json.loads(self.cache_path.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            self.cache = {}
        # Param 2 vectors for the built-in examples, so the demo works without a key or after API access ends.
        if DEMO_VECTORS.exists():
            self.cache = {**json.loads(DEMO_VECTORS.read_text()), **self.cache}
        self.api_calls = 0
        self.last_cost: Any = None
        self.last_latency_seconds: float | None = None

    @staticmethod
    def _hash(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed uncached texts in one request; return vectors in input order."""
        if not texts:
            return []
        hashes = [self._hash(text) for text in texts]
        missing: dict[str, str] = {}
        for text, digest in zip(texts, hashes):
            if digest not in self.cache:
                missing.setdefault(digest, text)
        if missing:
            if not self.url or not self.key:
                raise RuntimeError("PARAM_API_URL and PARAM_API_KEY must be set in .env.local to check new messages")
            started = time.perf_counter()
            payload = json.dumps({"model": "param2-embedding", "input": list(missing.values())}).encode()
            request = urllib.request.Request(self.url, data=payload, headers={
                "Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
                "User-Agent": "param-client/1.0"})
            response = None
            for attempt in range(self.retries + 1):
                try:
                    with urllib.request.urlopen(request, timeout=self.timeout) as result:
                        response = json.loads(result.read())
                    break
                except urllib.error.HTTPError as error:
                    # Avoid logging provider bodies or URLs, which could contain credentials.
                    error.read()
                    print(f"Param 2 HTTP error: status={error.code}, reason={error.reason}")
                    if (error.code not in (408, 429) and error.code < 500) or attempt == self.retries:
                        raise RuntimeError(f"Param 2 request rejected with HTTP {error.code}") from None
                    time.sleep(0.5 * (2 ** attempt))
                except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
                    if attempt == self.retries:
                        raise
                    time.sleep(0.5 * (2 ** attempt))
            self.last_latency_seconds = time.perf_counter() - started
            self.api_calls += 1
            if isinstance(response, dict):
                self.last_cost = response.get("cost")
                data = response.get("data", response.get("embeddings"))
                if isinstance(data, list) and data and isinstance(data[0], dict):
                    vectors = [row.get("embedding") for row in data]
                else:
                    vectors = data
            else:
                vectors = response
            if not isinstance(vectors, list) or len(vectors) != len(missing):
                raise ValueError("Unexpected Param 2 response: expected one vector per input")
            for vector in vectors:
                if not isinstance(vector, list) or not vector:
                    raise ValueError("Unexpected Param 2 response: missing embedding vector")
            with _cache_lock:  # the web server is threaded; replace the file in one step
                self.cache.update(zip(missing, vectors))
                temporary = self.cache_path.with_name(self.cache_path.name + ".tmp")
                temporary.write_text(json.dumps(self.cache))
                os.replace(temporary, self.cache_path)
        return [self.cache[digest] for digest in hashes]
