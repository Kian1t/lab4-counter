import errno
import fcntl
import json
import os
import socket
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from dotenv import load_dotenv


def read_counter(path):
    try:
        value = int(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return 0
    if value < 0:
        raise ValueError("the counter must be non-negative")
    return value


def write_counter(path, value):
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(f"{value}\n")
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def increment_counter(path):
    # The directory stays the same when the counter file is replaced.
    directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(directory_fd, fcntl.LOCK_EX)
        counter = read_counter(path) + 1
        write_counter(path, counter)
        return counter
    finally:
        os.close(directory_fd)


class CounterServer(HTTPServer):
    def __init__(self, port, path, host="0.0.0.0"):
        self.data_path = path
        self.container = socket.gethostname()
        self.service = os.environ.get("SERVICE_NAME") or self.container
        super().__init__((host, port), CounterHandler)


class CounterHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        endpoint = urlsplit(self.path).path
        if endpoint not in ("/counter", "/increment"):
            self.send_json(404, {"error": "Эндпоинт не найден."})
            return

        path = self.server.data_path
        response = {
            "container": self.server.container,
            "service": self.server.service,
            "data_file": str(path),
        }
        try:
            if endpoint == "/increment":
                counter = increment_counter(path)
            else:
                counter = read_counter(path)
        except ValueError:
            response["error"] = "Не удалось прочитать счётчик. Проверьте файл данных."
            self.send_json(500, response)
            return
        except OSError as error:
            if endpoint == "/counter":
                response["error"] = "Не удалось прочитать счётчик. Проверьте файл данных."
            else:
                with suppress(OSError, ValueError):
                    response["counter"] = read_counter(path)
                if error.errno == errno.EROFS:
                    response["error"] = (
                        "Запись невозможна: файловая система доступна только для чтения."
                    )
                else:
                    response["error"] = (
                        "Не удалось обновить счётчик. Проверьте файл и права доступа."
                    )
            self.send_json(500, response)
            return

        response["counter"] = counter
        self.send_json(200, response)

    def send_json(self, status, payload):
        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    load_dotenv()
    port = int(os.environ.get("PORT", "8080"))
    data_path = Path(os.environ.get("DATA_FILE", "/data/counter.txt"))
    with CounterServer(port, data_path) as server:
        server.serve_forever()
