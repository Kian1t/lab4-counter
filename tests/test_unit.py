import errno
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app import CounterHandler, increment_counter, read_counter


class CounterTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "counter.txt"

    def test_reads_zero_when_the_file_is_missing(self):
        self.assertEqual(read_counter(self.path), 0)
        self.assertFalse(self.path.exists())

    def test_reads_existing_value(self):
        self.path.write_text("7\n", encoding="utf-8")
        self.assertEqual(read_counter(self.path), 7)

    def test_rejects_an_invalid_value(self):
        self.path.write_text("invalid\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            read_counter(self.path)

    def test_increments_and_saves_the_counter(self):
        self.assertEqual(increment_counter(self.path), 1)
        self.assertEqual(increment_counter(self.path), 2)
        self.assertEqual(read_counter(self.path), 2)

    def test_reports_read_only_error_without_changing_the_counter(self):
        self.path.write_text("7\n", encoding="utf-8")
        handler = CounterHandler.__new__(CounterHandler)
        handler.path = "/increment"
        handler.server = SimpleNamespace(
            data_path=self.path, container="counter", service="backend-1"
        )
        handler.send_json = Mock()

        error = OSError(errno.EROFS, "Read-only file system")
        with patch("app.NamedTemporaryFile", side_effect=error):
            handler.do_GET()

        handler.send_json.assert_called_once()
        status, response = handler.send_json.call_args.args
        self.assertEqual(status, 500)
        self.assertEqual(response["counter"], 7)
        self.assertIn("только для чтения", response["error"])
        self.assertEqual(read_counter(self.path), 7)
