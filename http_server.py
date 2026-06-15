import http.server
import socketserver
import os

PORT = 8000

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.dirname(__file__), **kwargs)

with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print(f"HTTP server running at http://localhost:{PORT}")
    print(f"Open http://localhost:{PORT}/client.html in your browser")
    httpd.serve_forever()
