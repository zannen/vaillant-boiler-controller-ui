"""Email alerts, sent through an SMTP server with a login."""

import os
import queue
import smtplib
import ssl
import threading
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from .util import log

# config file key -> default; a blank SMTP_HOST, SMTP_USER, SMTP_PASSWORD or
# MAIL_TO turns alerts off
MAIL_KEYS = {
    "SMTP_HOST": "",
    "SMTP_PORT": "587",
    "SMTP_TLS": "starttls",  # starttls (port 587) or ssl (port 465)
    "SMTP_USER": "",
    "SMTP_PASSWORD": "",
    "MAIL_FROM": "",  # default: SMTP_USER
    "MAIL_TO": "",  # comma-separated
    "UI_URL": "",  # optional link to the web UI in each email
}
REQUIRED = ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "MAIL_TO")


def parse_config(text):
    """Settings from KEY=value lines; # starts a comment line, and a value
    may be in single or double quotes. Unknown keys are an error."""
    cfg = dict(MAIL_KEYS)
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not sep:
            raise ValueError(f"line {n}: expected KEY=value")
        if key not in MAIL_KEYS:
            raise ValueError(f"line {n}: unknown setting {key}")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        cfg[key] = value
    if cfg["SMTP_TLS"] not in ("starttls", "ssl"):
        raise ValueError("SMTP_TLS must be starttls or ssl")
    if not cfg["SMTP_PORT"].isdigit():
        raise ValueError("SMTP_PORT must be a number")
    cfg["MAIL_FROM"] = cfg["MAIL_FROM"] or cfg["SMTP_USER"]
    return cfg


def missing(cfg):
    """Names of the required settings that are blank."""
    return [k for k in REQUIRED if not cfg[k]]


class Mailer:
    """Sends alerts in a background thread so the poller never waits on the
    mail server. The config file is read for every email, so editing it
    needs no restart; without a path, or with a blank setting, nothing is
    sent."""

    TIMEOUT = 20

    def __init__(self, path, smtp_factory=None):
        self.path = path
        self.smtp_factory = smtp_factory  # for tests: (cfg) -> SMTP client
        self.queue = queue.Queue(maxsize=20)
        self.thread = None
        self.warned = False

    def config(self):
        """(settings, None), or (None, why alerts are off)."""
        if not self.path:
            return None, "no mail config file (--mail-config)"
        try:
            with open(self.path, encoding="utf-8") as f:
                cfg = parse_config(f.read())
            if os.stat(self.path).st_mode & 0o077 and not self.warned:
                self.warned = True
                log(f"warning: {self.path} is readable by other users")
        except (OSError, ValueError) as e:
            return None, f"cannot use {self.path}: {e}"
        blank = missing(cfg)
        if blank:
            return None, f"blank in {self.path}: {', '.join(blank)}"
        return cfg, None

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def alert(self, subject, body):
        """Queue an alert; dropped (and logged) if alerts are off."""
        cfg, why = self.config()
        if cfg is None:
            log(f"email alert not sent ({why}): {subject}")
            return
        try:
            self.queue.put_nowait((subject, body))
        except queue.Full:
            log(f"email alert dropped, too many queued: {subject}")

    def _run(self):
        while True:
            subject, body = self.queue.get()
            err = self.send(subject, body)
            log(
                f"email alert {'failed: ' + err if err else 'sent'}: {subject}"
            )

    def send(self, subject, body):
        """Send one email now; None, or what went wrong."""
        cfg, why = self.config()
        if cfg is None:
            return why
        to = [a.strip() for a in cfg["MAIL_TO"].split(",") if a.strip()]
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = cfg["MAIL_FROM"]
        msg["To"] = ", ".join(to)
        msg["Date"] = formatdate(localtime=True)
        msg["Message-ID"] = make_msgid(
            domain=cfg["MAIL_FROM"].rpartition("@")[2] or None
        )
        if cfg["UI_URL"]:
            body += f"\n\n{cfg['UI_URL']}\n"
        msg.set_content(body)
        try:
            with self._connect(cfg) as smtp:
                smtp.login(cfg["SMTP_USER"], cfg["SMTP_PASSWORD"])
                smtp.send_message(msg, to_addrs=to)
        except (smtplib.SMTPException, OSError) as e:  # SSLError too
            return f"{type(e).__name__}: {e}"
        return None

    def _connect(self, cfg):
        if self.smtp_factory:
            return self.smtp_factory(cfg)
        host, port = cfg["SMTP_HOST"], int(cfg["SMTP_PORT"])
        context = ssl.create_default_context()
        if cfg["SMTP_TLS"] == "ssl":
            return smtplib.SMTP_SSL(
                host, port, timeout=self.TIMEOUT, context=context
            )
        smtp = smtplib.SMTP(host, port, timeout=self.TIMEOUT)
        try:
            smtp.starttls(context=context)
        except (smtplib.SMTPException, OSError):
            smtp.close()
            raise
        return smtp
