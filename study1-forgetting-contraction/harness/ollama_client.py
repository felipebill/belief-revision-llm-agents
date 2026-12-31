"""Minimal client for the Ollama chat API, with the counters the study needs."""
import json
import math
import os
import time
import urllib.error
import urllib.request

BASE = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")  # localhost adds 2 s per request on Windows (IPv6 first)


def _call(path, payload=None, timeout=600):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(BASE + path, data, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Ollama {e.code}: {e.read().decode('utf-8', 'replace')[:500]}") from e


def describe(model):
    """Identity of the model and server, stored in the header of every run."""
    tags = {m["name"]: m for m in _call("/api/tags")["models"]}
    show = _call("/api/show", {"model": model})
    return {"model": model, "digest": tags[model]["digest"], "details": show["details"],
            "ollama_version": _call("/api/version")["version"],
            "client_env": {k: v for k, v in os.environ.items() if k.startswith("OLLAMA_")}}


def placement(model):
    """Bytes of the loaded model in total and in GPU memory."""
    for m in _call("/api/ps")["models"]:
        if m["name"] == model:
            return {"size": m["size"], "size_vram": m["size_vram"], "context_length": m["context_length"]}
    return None


def yes_probability(model, prompt, options):
    """Probability that the first token of the answer is YES rather than NO."""
    r = _call("/api/chat", {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False,
                            "options": {**options, "num_predict": 1, "temperature": 0}, "think": False,
                            "logprobs": True, "top_logprobs": 20, "keep_alive": "10m"})
    mass = {"YES": 0.0, "NO": 0.0}
    for t in r["logprobs"][0]["top_logprobs"]:
        word = t["token"].strip().upper()
        if word in mass:
            mass[word] += math.exp(t["logprob"])
    total = sum(mass.values())
    return mass["YES"] / total if total else 0.5


EMBEDDER = "nomic-embed-text:latest"


def embed(texts):
    """Unit vectors of the texts, computed on the CPU so that the agent's model keeps the GPU."""
    t0 = time.perf_counter()
    r = _call("/api/embed", {"model": EMBEDDER, "input": texts, "truncate": True, "keep_alive": "30m",
                             "options": {"num_gpu": 0, "num_ctx": 2048}})
    return r["embeddings"], {"model": EMBEDDER, "texts": len(texts), "tokens": r.get("prompt_eval_count", 0),
                             "wall_s": round(time.perf_counter() - t0, 3)}


def chat(model, messages, options, think=None, schema=None):
    """One request. `usage` splits the prompt into tokens reused from the KV cache and evaluated."""
    payload = {"model": model, "messages": messages, "options": options, "stream": False,
               "truncate": False, "shift": False, "keep_alive": "10m"}
    if think is not None:   # reasoning models: False turns the reasoning phase off
        payload["think"] = think
    if schema is not None:   # constrain the reply to a JSON schema
        payload["format"] = schema
    t0 = time.perf_counter()
    r = _call("/api/chat", payload)
    wall = time.perf_counter() - t0
    prompt = r["prompt_eval_count"]
    cached = r.get("prompt_eval_cached_count")  # None on servers that do not report it
    usage = {"prompt_tokens": prompt, "cached_tokens": cached,
             "evaluated_tokens": None if cached is None else prompt - cached,
             "output_tokens": r["eval_count"], "wall_s": round(wall, 3),
             "load_s": round(r.get("load_duration", 0) / 1e9, 3),
             "prompt_s": round(r.get("prompt_eval_duration", 0) / 1e9, 3),
             "output_s": round(r.get("eval_duration", 0) / 1e9, 3),
             "done_reason": r.get("done_reason")}
    return r["message"]["content"], usage
