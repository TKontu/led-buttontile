#!/usr/bin/env python3
"""Static server for the 3D review page; sends the pre-gzipped <file>.gz when the browser accepts gzip.
    python3 serve.py [port]      (default 8765)"""
import http.server, os, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def send_head(s):
        path = s.translate_path(s.path)
        if os.path.isdir(path): path = os.path.join(path, "index.html")
        gz = path + ".gz"
        if "gzip" in s.headers.get("Accept-Encoding", "") and os.path.exists(gz) \
                and os.path.getmtime(gz) >= os.path.getmtime(path):
            f = open(gz, "rb")
            s.send_response(200)
            s.send_header("Content-Type", s.guess_type(path))
            s.send_header("Content-Encoding", "gzip")
            s.send_header("Content-Length", str(os.fstat(f.fileno()).st_size))
            s.send_header("Cache-Control", "no-cache")
            s.end_headers(); return f
        return super().send_head()
H.extensions_map[".glb"] = "model/gltf-binary"
http.server.ThreadingHTTPServer(("0.0.0.0", int(sys.argv[1]) if len(sys.argv) > 1 else 8765), H).serve_forever()
