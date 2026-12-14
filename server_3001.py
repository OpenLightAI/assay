#!/usr/bin/env python3
"""
Custom HTTP server for OpenLight landing page on port 3001.
Serves from repo root and automatically routes root '/' to '/openlight/index.html'.
"""
import http.server
import socketserver
import os
from pathlib import Path

PORT = 3001
ROOT_DIR = Path(__file__).resolve().parent

class CustomHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT_DIR), **kwargs)

    def do_GET(self):
        # If requesting root or /openlight, serve /openlight/index.html
        if self.path in ("/", "/index.html"):
            self.send_response(302)
            self.send_header("Location", "/openlight/index.html")
            self.end_headers()
            return
        elif self.path in ("/openlight", "/openlight/"):
            self.send_response(302)
            self.send_header("Location", "/openlight/index.html")
            self.end_headers()
            return
        super().do_GET()

if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("0.0.0.0", PORT), CustomHandler) as httpd:
        print(f"Serving OpenLight Landing Page at http://localhost:{PORT}/")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
