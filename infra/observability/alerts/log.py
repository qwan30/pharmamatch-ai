import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer


def notification(body):
    labels = body["commonLabels"]
    status = body["status"]
    name = labels["alertname"]
    severity = labels["severity"]
    if (
        status not in ("firing", "resolved")
        or severity not in ("warning", "critical")
        or not re.fullmatch("[A-Za-z]{1,64}", name)
    ):
        raise ValueError("invalid alert")
    return {"alert": name, "severity": severity, "status": status}


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def do_POST(self):
        if self.path != "/alerts":
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 131072:
                self.send_error(413)
                return
            result = notification(json.loads(self.rfile.read(size)))
        except (ValueError, KeyError, TypeError):
            self.send_error(400)
            return
        print(json.dumps(result), flush=True)
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
