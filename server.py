"""Local-only demo server. Do not expose this development server publicly."""
from __future__ import annotations
import json
import multiprocessing
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from grader import AuditError, analyze, audit

ROOT = Path(__file__).resolve().parent / 'web'
GATE = threading.BoundedSemaphore(1)
RECENT = deque()
LOCK = threading.Lock()
SAMPLE_HTML = '''<!doctype html><html lang="en"><head><title>Juniper Studio | Brand and web design</title>
<meta name="description" content="Independent design studio for thoughtful businesses."><meta name="viewport" content="width=device-width, initial-scale=1">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization","name":"Juniper Studio"}</script></head>
<body><h1>Design with a point of view.</h1><a href="/contact">Contact</a></body></html>'''
SAMPLE_ROBOTS = 'User-agent: *\nAllow: /\nUser-agent: GPTBot\nDisallow: /\n'


def _audit_worker(send, url):
    try:
        send.send(('ok', audit(url)))
    except AuditError as exc:
        send.send(('error', str(exc)))
    except Exception:
        send.send(('error', 'The website check could not be completed.'))
    finally:
        send.close()


def bounded_audit(url, *, timeout=20, worker=_audit_worker):
    """Kill the isolated worker on timeout, including a stalled DNS lookup."""
    context = multiprocessing.get_context('spawn')
    receive, send = context.Pipe(duplex=False)
    process = context.Process(target=worker, args=(send, url), daemon=True)
    try:
        process.start()
        send.close()
        if not receive.poll(timeout):
            raise AuditError('The website check timed out.')
        try:
            status, payload = receive.recv()
        except EOFError as exc:
            raise AuditError('The website check could not be completed.') from exc
        if status != 'ok':
            raise AuditError(payload)
        return payload
    finally:
        send.close()
        receive.close()
        if process.is_alive():
            process.terminate()
        if process.pid is not None:
            process.join(timeout=2)
            if process.is_alive():
                process.kill()
                process.join()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Do not log submitted URLs or query strings.
        return

    def respond(self, status, data, content_type='application/json; charset=utf-8'):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=True).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def safe_host(self):
        return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

    def do_GET(self):
        if not self.safe_host():
            return self.respond(403, {'error': 'Invalid local host.'})
        path = urlsplit(self.path).path
        files = {'/': ('index.html', 'text/html; charset=utf-8'), '/app.js': ('app.js', 'application/javascript; charset=utf-8'), '/style.css': ('style.css', 'text/css; charset=utf-8')}
        if path == '/api/sample':
            return self.respond(200, analyze(SAMPLE_HTML, 'https://juniper.example/', robots=SAMPLE_ROBOTS))
        if path in files:
            name, content_type = files[path]
            return self.respond(200, (ROOT / name).read_bytes(), content_type)
        return self.respond(404, {'error': 'Not found.'})

    def do_POST(self):
        expected_origin = f'http://127.0.0.1:{self.server.server_port}'
        if not self.safe_host() or self.headers.get('Origin') != expected_origin:
            return self.respond(403, {'error': 'Requests must come from this local app.'})
        if self.path != '/api/audit' or self.headers.get('Content-Type', '').split(';')[0].strip() != 'application/json':
            return self.respond(400, {'error': 'Invalid request.'})
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if length < 1 or length > 4096:
                raise ValueError()
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict) or not isinstance(payload.get('url'), str):
                raise ValueError()
        except (ValueError, UnicodeDecodeError, RecursionError):
            return self.respond(400, {'error': 'Enter a valid website URL.'})
        with LOCK:
            now = time.monotonic()
            while RECENT and now - RECENT[0] >= 60:
                RECENT.popleft()
            if len(RECENT) >= 10:
                return self.respond(429, {'error': 'Too many checks. Wait a minute and try again.'})
            RECENT.append(now)
        if not GATE.acquire(blocking=False):
            return self.respond(429, {'error': 'A check is already running. Try again shortly.'})
        try:
            return self.respond(200, bounded_audit(payload['url']))
        except AuditError as exc:
            return self.respond(400, {'error': str(exc)})
        finally:
            GATE.release()


if __name__ == '__main__':
    server = ThreadingHTTPServer(('127.0.0.1', 8765), Handler)
    print('Website grader: http://127.0.0.1:8765 (Ctrl+C to stop)', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
