"""Email alert settings and sending."""

import smtplib

import pytest

from vaillant_boiler_ui.mailer import Mailer, missing, parse_config

GOOD = """
# boiler alerts
SMTP_HOST=mail.example.org
SMTP_USER=boiler@example.org
SMTP_PASSWORD="se cret#1"
MAIL_TO=me@example.org, other@example.org
"""


class FakeSMTP:
    """Records the login and messages instead of talking to a server."""

    instances: list = []

    def __init__(self, cfg, fail=None):
        self.cfg, self.fail = cfg, fail
        self.logins, self.sent = [], []
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, user, password):
        if self.fail:
            raise self.fail
        self.logins.append((user, password))

    def send_message(self, msg, to_addrs):
        self.sent.append((msg, to_addrs))


@pytest.fixture
def mail_file(tmp_path):
    p = tmp_path / "mail.conf"
    p.write_text(GOOD)
    p.chmod(0o600)
    return p


def test_parse_config_reads_keys_quotes_and_defaults():
    cfg = parse_config(GOOD)
    assert cfg["SMTP_HOST"] == "mail.example.org"
    assert cfg["SMTP_PASSWORD"] == "se cret#1"
    assert cfg["SMTP_PORT"] == "587" and cfg["SMTP_TLS"] == "starttls"
    assert cfg["MAIL_FROM"] == "boiler@example.org"  # defaults to the login
    assert missing(cfg) == []


@pytest.mark.parametrize(
    "text, error",
    [
        ("SMTP_HOST", "expected KEY=value"),
        ("SMTP_HOTS=x", "unknown setting SMTP_HOTS"),
        ("SMTP_TLS=none", "starttls or ssl"),
        ("SMTP_PORT=abc", "must be a number"),
    ],
)
def test_parse_config_rejects_bad_lines(text, error):
    with pytest.raises(ValueError, match=error):
        parse_config(text)


def test_blank_values_turn_alerts_off(tmp_path):
    p = tmp_path / "mail.conf"
    p.write_text("SMTP_HOST=\nSMTP_USER=\nSMTP_PASSWORD=\nMAIL_TO=\n")
    cfg, why = Mailer(str(p)).config()
    assert cfg is None
    assert "SMTP_HOST, SMTP_USER, SMTP_PASSWORD, MAIL_TO" in why
    assert Mailer(None).config()[1].startswith("no mail config file")
    assert "cannot use" in Mailer(str(tmp_path / "nope")).config()[1]


def test_send_logs_in_and_sends_to_every_recipient(mail_file):
    FakeSMTP.instances.clear()
    err = Mailer(str(mail_file), FakeSMTP).send("Boiler error", "62")
    assert err is None
    (smtp,) = FakeSMTP.instances
    assert smtp.logins == [("boiler@example.org", "se cret#1")]
    ((msg, to),) = smtp.sent
    assert to == ["me@example.org", "other@example.org"]
    assert msg["Subject"] == "Boiler error"
    assert msg["From"] == "boiler@example.org"
    assert msg.get_content().strip() == "62"


def test_send_adds_the_ui_link(mail_file):
    mail_file.write_text(GOOD + "UI_URL=http://pi:8000/\n")
    FakeSMTP.instances.clear()
    assert Mailer(str(mail_file), FakeSMTP).send("s", "body") is None
    ((msg, _),) = FakeSMTP.instances[0].sent
    assert msg.get_content() == "body\n\nhttp://pi:8000/\n"


def test_send_reports_a_server_error(mail_file):
    def factory(cfg):
        return FakeSMTP(cfg, smtplib.SMTPAuthenticationError(535, b"bad"))

    err = Mailer(str(mail_file), factory).send("s", "b")
    assert err.startswith("SMTPAuthenticationError")


def test_send_reports_blank_settings_without_connecting(tmp_path):
    p = tmp_path / "mail.conf"
    p.write_text("SMTP_HOST=mail.example.org\n")
    FakeSMTP.instances.clear()
    assert "SMTP_USER" in Mailer(str(p), FakeSMTP).send("s", "b")
    assert not FakeSMTP.instances
