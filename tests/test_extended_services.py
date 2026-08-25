import importlib.util
import json
import os
import sys
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

ROOT = Path(__file__).parents[1]


def load_service(name, path):
    service_path = ROOT / path
    sys.path.insert(0, str(service_path.parent))
    spec = importlib.util.spec_from_file_location(name, service_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.path.pop(0)
    return module


class ExtensionServiceTests(unittest.TestCase):
    def test_search_service_health_and_search(self):
        search = load_service("search_app", "services/search/src/app.py")
        in_memory = tempfile.TemporaryDirectory()
        os.environ["SEARCH_DATA_PATH"] = os.path.join(in_memory.name, "search.db")
        search.init_db()
        with search.connection() as db:
            db.execute("DELETE FROM products")
            db.execute("INSERT OR IGNORE INTO products (id, name, category, price) VALUES (?, ?, ?, ?)", ("keyboard", "Mechanical Keyboard", "Desk", 89.0))
            db.execute("INSERT OR IGNORE INTO products (id, name, category, price) VALUES (?, ?, ?, ?)", ("router", "Office Router", "Network", 99.0))
        server = search.ThreadingHTTPServer(("127.0.0.1", 0), search.SearchHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            connection = HTTPConnection("127.0.0.1", server.server_address[1])
            connection.request("GET", "/health")
            health = json.loads(connection.getresponse().read())
            self.assertEqual(health["service"], "search")
            connection.close()

            connection = HTTPConnection("127.0.0.1", server.server_address[1])
            connection.request("GET", "/search?q=keyboard")
            response = json.loads(connection.getresponse().read())
            self.assertEqual(response[0]["name"], "Mechanical Keyboard")
            connection.close()
        finally:
            server.shutdown()
            thread.join(timeout=2)
            in_memory.cleanup()

    def test_reviews_service_records_rating(self):
        reviews = load_service("reviews_app", "services/reviews/src/app.py")
        in_memory = tempfile.TemporaryDirectory()
        os.environ["REVIEWS_DB_PATH"] = os.path.join(in_memory.name, "reviews.db")
        reviews.init_db()
        server = reviews.ThreadingHTTPServer(("127.0.0.1", 0), reviews.ReviewsHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            payload = json.dumps({"product_id": "keyboard", "username": "alice", "rating": 5, "comment": "Great keyboard"}).encode()
            connection = HTTPConnection("127.0.0.1", server.server_address[1])
            connection.request("POST", "/reviews", payload, {"Content-Type": "application/json"})
            status = connection.getresponse().status
            self.assertEqual(status, 201)
            connection.close()

            connection = HTTPConnection("127.0.0.1", server.server_address[1])
            connection.request("GET", "/reviews/keyboard")
            data = json.loads(connection.getresponse().read())
            self.assertGreaterEqual(len(data), 1)
            self.assertEqual(data[0]["product_id"], "keyboard")
            connection.close()
        finally:
            server.shutdown()
            thread.join(timeout=2)
            in_memory.cleanup()


if __name__ == "__main__":
    unittest.main()
