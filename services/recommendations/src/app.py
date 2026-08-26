import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

def get_db_path():
    return os.getenv("RECOMMENDATIONS_DB_PATH") or os.getenv("DB_PATH", "recommendations.db")


def connection():
    database = sqlite3.connect(get_db_path(), timeout=10)
    database.row_factory = sqlite3.Row
    return database


def init_db():
    db_path = get_db_path()
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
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
                    ("desk-lamp", "Task Lamp", "Desk", 52.0),
                    ("ergonomic-chair", "Ergonomic Chair", "Office", 299.0),
                    ("screen-cleaner", "Screen Cleaner", "Cleaning", 18.0),
                    ("usb-hub", "USB Hub", "Desk", 39.0),
                    ("safety-vest", "Safety Vest", "Safety", 28.0),
                ],
            )


class RecommendationsHandler(BaseHTTPRequestHandler):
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
            self._send(200, {"service": "recommendations", "status": "ok"})
            return
        if parsed.path == "/recommendations":
            category = parse_qs(parsed.query).get("category", [""])[0].strip()
            with connection() as database:
                if category:
                    rows = database.execute(
                        "SELECT * FROM products WHERE category = ? ORDER BY price DESC LIMIT 4",
                        (category,),
                    ).fetchall()
                else:
                    rows = database.execute(
                        "SELECT * FROM products ORDER BY price DESC LIMIT 4"
                    ).fetchall()
            self._send(200, [dict(row) for row in rows])
            return
        self._send(404, {"error": "not found"})

    def log_message(self, format, *args):
        print(f"recommendations: {format % args}")


if __name__ == "__main__":
    init_db()
    port = int(os.getenv("PORT", "8012"))
    print(f"recommendations listening on {port}")
    ThreadingHTTPServer(("0.0.0.0", port), RecommendationsHandler).serve_forever()
