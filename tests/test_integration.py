import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import urlopen

from app import CounterServer


class HTTPStorageTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "counter.txt"
        self.server = self.enterContext(CounterServer(0, self.path, host="127.0.0.1"))
        self.thread = Thread(target=self.server.serve_forever)
        self.thread.start()
        self.addCleanup(self.stop_server)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def stop_server(self):
        self.server.shutdown()
        self.thread.join()

    def get(self, endpoint):
        with urlopen(self.url + endpoint, timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get_content_type(), "application/json")
            return json.load(response)

    def test_increment_is_saved_and_visible_to_the_next_request(self):
        self.assertEqual(self.get("/counter")["counter"], 0)
        self.assertFalse(self.path.exists())

        incremented = self.get("/increment")
        self.assertEqual(incremented["counter"], 1)
        self.assertEqual(incremented["data_file"], str(self.path))
        self.assertEqual(self.path.read_text(encoding="utf-8"), "1\n")

        self.assertEqual(self.get("/counter")["counter"], 1)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "1\n")
