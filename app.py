"""A loopback-only paper reader. Uploads live in memory and never enter the repository."""
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import mimetypes
import os
import secrets
from threading import Lock
import webbrowser
from urllib.parse import urlsplit, parse_qs

import pypdfium2 as pdfium

from reader import ROOT, Paper, PAPERS
from qa import ask
import model

PORT = int(os.environ.get("PAPER_PORT", 8765))
HOST = f"127.0.0.1:{PORT}"
documents = OrderedDict()
lock = Lock()
render_lock = Lock()


def remember(data, label):
    try:
        doc = Paper(data)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("PDF 无法读取，请检查文件是否损坏。") from exc
    key = secrets.token_urlsafe(16)
    with lock:
        documents[key] = doc
        while len(documents) > 8:
            documents.popitem(last=False)
    return {"id": key, "pages": len(doc.pages), "chunks": len(doc.parts), "name": label}


def preview(paper, number):
    if not 1 <= number <= len(paper.pages):
        raise ValueError("页码超出范围")
    with render_lock, pdfium.PdfDocument(paper.data) as pdf:
        page = pdf[number - 1]
        bitmap = page.render(scale=min(2.2, 2000/max(page.get_size())))
        buf = BytesIO()
        bitmap.to_pil().save(buf, format="PNG")
        bitmap.close()
        page.close()
        return buf.getvalue()


class Handler(BaseHTTPRequestHandler):
    def send(self, body, mime="application/json", status=200):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # Avoid logging document keys.

    def handle_route(self):
        if self.headers.get("Host") != HOST or self.headers.get("Origin", "http://"+HOST) != "http://"+HOST:
            return self.send({"error": "请从本机应用打开"}, status=403)
        url = urlsplit(self.path)
        args = {k: v[0] for k, v in parse_qs(url.query).items()}
        if self.command == "GET":
            if url.path in ("/", "/app.js", "/style.css"):
                name = url.path[1:] or "index.html"
                return self.send((ROOT/"web"/name).read_bytes(), mimetypes.guess_type(name)[0]+"; charset=utf-8")
            if url.path == "/status":
                try:
                    ok = bool(model.info())
                except OSError:
                    ok = False
                return self.send({"ready": ok, "name": model.MODEL})
            if url.path == "/metrics":
                folder = ROOT/"results"
                return self.send({"summary": json.loads((folder/"summary.json").read_text(encoding="utf8")),
                                  "scores": [json.loads(l) for l in (folder/"scores.jsonl").read_text(encoding="utf8").splitlines()],
                                  "cases": [json.loads(l) for l in (ROOT/"cases.jsonl").read_text(encoding="utf8").splitlines()]})
            if url.path == "/page":
                return self.send(preview(documents[args["id"]], int(args["n"])), "image/png")
        else:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= 16 * 1024**2:
                raise ValueError("文件不能超过 16 MB")
            body = self.rfile.read(size)
            if url.path == "/upload":
                return self.send(remember(body, args.get("name", "论文.pdf")[:140]))
            if url.path == "/demo":
                name = args["paper"]
                return self.send(remember(PAPERS[name].read_bytes(),
                                          {"bert":"BERT", "sbert":"Sentence-BERT"}[name]))
            if url.path in ("/search", "/ask"):
                data = json.loads(body)
                q = str(data["q"]).strip()
                if not 1 <= len(q) <= 400:
                    raise ValueError("请输入 1 至 400 个字符")
                doc = documents[data["id"]]
                if url.path == "/search":
                    return self.send({"hits": doc.search(q)})
                result = ask(doc, q)
                result.pop("raw", None)
                result.pop("review", None)
                return self.send(result)
        self.send({"error": "页面不存在"}, status=404)

    def dispatch(self):
        try:
            self.handle_route()
        except KeyError:
            self.send({"error": "文档已过期，请重新选择论文。"}, status=404)
        except (ValueError, TypeError) as exc:
            self.send({"error": str(exc)}, status=400)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except OSError:
            self.send({"error": "模型连接失败。请启动 Ollama，执行 ollama pull qwen3:4b。仍可检索原文。"}, status=503)
        except Exception:
            self.send({"error": "处理失败，请检查文件或模型并重试。"}, status=500)

    do_GET = do_POST = dispatch


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
        print("http://" + HOST, flush=True)
        if not os.environ.get("PAPER_NO_BROWSER"):
            webbrowser.open("http://" + HOST)
        server.serve_forever()

