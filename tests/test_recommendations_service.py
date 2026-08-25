import importlib.util
import json
import os
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

ROOT = Path(__file__).parents[1]


def load_service(name, path):
    service_path = ROOT / path
    spec = importlib.util.spec_from_file_location(name, service_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RecommendationServiceTests(unittest.TestCase):
    def test_recommendations_health_and_results(self):
        service = load_service("recommendation_app", "services/recommendations/src/app.py")
        tmp = tempfile.TemporaryDirectory()
        os.environ["RECOMMENDATIONS_DB_PATH"] = os.path.join(tmp.name, "recommendations.db")
        service.init_db()
        with service.connection() as database:
            database.execute("INSERT INTO products (id, name, category, price) VALUES (?, ?, ?, ?)", ("keyboard", "Mechanical Keyboard", "Desk", 89.0))
            database.execute("INSERT INTO products (id, name, category, price) VALUES (?, ?, ?, ?)", ("mouse", "Precision Mouse", "Desk", 49.0))
            database.execute("INSERT INTO products (id, name, category, price) VALUES (?, ?, ?, ?)", ("router", "Office Router", "Network", 99.0))

        server = service.ThreadingHTTPServer(("127.0.0.1", 0), service.RecommendationsHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            conn = HTTPConnection("127.0.0.1", server.server_address[1])
            conn.request("GET", "/health")
            health = json.loads(conn.getresponse().read())
            self.assertEqual(health["service"], "recommendations")
            conn.close()

            conn = HTTPConnection("127.0.0.1", server.server_address[1])
            conn.request("GET", "/recommendations?category=Desk")
            payload = json.loads(conn.getresponse().read())
            self.assertGreaterEqual(len(payload), 1)
            self.assertEqual(payload[0]["category"], "Desk")
            conn.close()
        finally:
            server.shutdown()
            thread.join(timeout=2)
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
