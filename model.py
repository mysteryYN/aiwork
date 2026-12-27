"""Local Ollama adapter. No keys, remote endpoints or silent fallbacks."""
import json
import time
from urllib.request import ProxyHandler, Request, build_opener

MODEL = "qwen3:4b"
BASE = "http://127.0.0.1:11434/api/"
OPTIONS = {"temperature": 0, "seed": 42, "num_predict": 480, "num_ctx": 4096}
LOCAL = build_opener(ProxyHandler({}))


def request(method, payload=None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    req = Request(BASE + method, data=data, headers={"Content-Type": "application/json"})
    with LOCAL.open(req, timeout=120) as response:
        return json.load(response)


def info():
    models = request("tags")["models"]
    return next((m for m in models if m["name"] == MODEL), None)


def generate(instruction, task, schema):
    start = time.perf_counter()
    result = request("chat", {
        "model": MODEL, "stream": False, "think": False,
        "messages": [{"role": "system", "content": instruction},
                     {"role": "user", "content": task}],
        "format": schema, "options": OPTIONS
    })
    return {
        "raw": result["message"]["content"],
        "input_tokens": result["prompt_eval_count"],
        "output_tokens": result["eval_count"],
        "seconds": round(time.perf_counter() - start, 3),
        "stop": result.get("done_reason")
    }

