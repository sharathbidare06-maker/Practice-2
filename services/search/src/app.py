import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

SEARCH_DATA_PATH = os.getenv("SEARCH_DATA_PATH", "search.db")


def connection():
    database = sqlite3.connect(SEARCH_DATA_PATH, timeout=10)
    database.row_factory = sqlite3.Row
    return database


def init_db():
    os.makedirs(os.path.dirname(SEARCH_DATA_PATH) or ".", exist_ok=True)
    with connection() as database:
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL
            )
            """
        )
        if database.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            database.executemany(
                "INSERT OR IGNORE INTO products (id, name, category, price) VALUES (?, ?, ?, ?)",
                [
                    ("keyboard", "Mechanical Keyboard", "Desk", 89.0),
                    ("mouse", "Precision Mouse", "Desk", 49.0),
                    ("monitor", "4K Monitor", "Display", 399.0),
                ],
            )


init_db()


class SearchHandler(BaseHTTPRequestHandler):
    def _send(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self._send(200, {"service": "search", "status": "ok"})
            return
        if parsed.path == "/search":
            query = parse_qs(parsed.query).get("q", [""])[0].strip().lower()
            if not query:
                with connection() as database:
                    rows = database.execute("SELECT * FROM products ORDER BY name").fetchall()
                self._send(200, [dict(row) for row in rows])
                return
            with connection() as database:
                rows = database.execute(
                    "SELECT * FROM products WHERE lower(name) LIKE ? OR lower(category) LIKE ? ORDER BY name",
                    (f"%{query}%", f"%{query}%"),
                ).fetchall()
            self._send(200, [dict(row) for row in rows])
            return
        self._send(404, {"error": "not found"})

    def log_message(self, format, *args):
        print(f"search: {format % args}")


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8010"))
    print(f"search listening on {port}")
    ThreadingHTTPServer(("0.0.0.0", port), SearchHandler).serve_forever()
