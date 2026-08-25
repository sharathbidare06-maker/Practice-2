import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REVIEWS_DB_PATH = os.getenv("REVIEWS_DB_PATH", "reviews.db")


def connection():
    database = sqlite3.connect(REVIEWS_DB_PATH, timeout=10)
    database.row_factory = sqlite3.Row
    return database


def init_db():
    os.makedirs(os.path.dirname(REVIEWS_DB_PATH) or ".", exist_ok=True)
    with connection() as database:
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS reviews (
                id TEXT PRIMARY KEY,
                product_id TEXT NOT NULL,
                username TEXT NOT NULL,
                rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
                comment TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


init_db()


class ReviewsHandler(BaseHTTPRequestHandler):
    def _send(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"service": "reviews", "status": "ok"})
            return
        if self.path.startswith("/reviews/"):
            product_id = self.path.split("/reviews/", 1)[1]
            with connection() as database:
                rows = database.execute(
                    "SELECT id, product_id, username, rating, comment FROM reviews WHERE product_id = ? ORDER BY created_at DESC",
                    (product_id,),
                ).fetchall()
            self._send(200, [dict(row) for row in rows])
            return
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/reviews":
            self._send(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length))
            product_id = payload["product_id"]
            username = payload["username"]
            rating = int(payload["rating"])
            comment = payload.get("comment", "")
            if not (1 <= rating <= 5):
                raise ValueError("rating must be between 1 and 5")
            review_id = f"review-{abs(hash((product_id, username, rating, comment))) % 1000000}"
            with connection() as database:
                database.execute(
                    "INSERT INTO reviews (id, product_id, username, rating, comment) VALUES (?, ?, ?, ?, ?)",
                    (review_id, product_id, username, rating, comment),
                )
            self._send(201, {"id": review_id, "product_id": product_id, "username": username, "rating": rating})
        except (KeyError, ValueError, json.JSONDecodeError):
            self._send(400, {"error": "product_id, username, and rating are required"})

    def log_message(self, format, *args):
        print(f"reviews: {format % args}")


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8011"))
    print(f"reviews listening on {port}")
    ThreadingHTTPServer(("0.0.0.0", port), ReviewsHandler).serve_forever()
