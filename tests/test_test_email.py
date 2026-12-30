"""The admin-only POST /api/test-email endpoint."""

import json
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import bcrypt
import pytest

from vaillant_boiler_ui.auth import Auth
from vaillant_boiler_ui.request_handler import RequestHandler


class FakeMailer:
    def __init__(self, cfg=None, why=None, err=None):
        self.cfg, self.why, self.err = cfg, why, err
        self.sent = []

    def config(self):
        return self.cfg, self.why

    def send(self, subject, body):
        self.sent.append((subject, body))
        return self.err


@pytest.fixture
def auth(tmp_path):
    users, roles = tmp_path / "users", tmp_path / "roles"
    pw = bcrypt.hashpw(b"pw", bcrypt.gensalt(4)).decode()
    users.write_text(f"alice:{pw}\nbob:{pw}\n")
    roles.write_text("admin: alice\nuser: bob\n")
    return Auth(str(users), str(roles), str(tmp_path / "key"), 3600, 86400)


@pytest.fixture
def server(auth):
    def start(mailer):
        handler = type(
            "Handler",
            (RequestHandler,),
            {"auth": auth, "mailer": mailer, "started": time.time()},
        )
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        servers.append(httpd)
        return f"http://127.0.0.1:{httpd.server_port}"

    servers: list = []
    yield start
    for httpd in servers:
        httpd.shutdown()
        httpd.server_close()


def post(auth, base, user, role):
    token = auth.issue(user, role, int(time.time()))["token"]
    req = urllib.request.Request(
        base + "/api/test-email",
        method="POST",
        headers={"Authorization": "Bearer " + token},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_admin_sends_a_test_email(auth, server):
    mailer = FakeMailer(cfg={"MAIL_TO": "me@example.org"})
    assert post(auth, server(mailer), "alice", "admin") == (
        200,
        {"to": "me@example.org"},
    )
    ((subject, body),) = mailer.sent
    assert subject == "Boiler test email" and "sent by alice" in body


def test_non_admins_cannot_send(auth, server):
    mailer = FakeMailer(cfg={"MAIL_TO": "me@example.org"})
    code, _ = post(auth, server(mailer), "bob", "user")
    assert code == 403 and not mailer.sent


def test_reports_alerts_off_and_send_failures(auth, server):
    code, body = post(
        auth, server(FakeMailer(why="blank: SMTP_HOST")), "alice", "admin"
    )
    assert code == 400 and "alerts are off: blank: SMTP_HOST" in body["error"]
    failing = FakeMailer(cfg={"MAIL_TO": "x"}, err="SMTPAuthenticationError")
    code, body = post(auth, server(failing), "alice", "admin")
    assert code == 502 and "SMTPAuthenticationError" in body["error"]
