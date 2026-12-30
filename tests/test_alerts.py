"""Email alerts when the boiler reports a fault code."""

import pytest

from vaillant_boiler_ui.alerts import ErrorAlerts, fault_codes
from vaillant_boiler_ui.hub import Hub

NONE = "-;-;-;-;-"
WHEN = "2026-12-30T18:20:43.123"


class FakeMailer:
    def __init__(self):
        self.alerts = []

    def alert(self, subject, body):
        self.alerts.append((subject, body))


@pytest.fixture
def mailer():
    return FakeMailer()


@pytest.mark.parametrize(
    "raw, codes",
    [
        (NONE, []),
        (None, []),
        ("", []),
        ("62;-;-;-;-", ["62"]),
        ("28;62;-;-;-", ["28", "62"]),
    ],
)
def test_fault_codes(raw, codes):
    assert fault_codes(raw) == codes


def test_a_new_fault_sends_its_meaning(mailer):
    ErrorAlerts(mailer).on_change("Currenterror", NONE, "62;-;-;-;-", WHEN)
    ((subject, body),) = mailer.alerts
    assert subject == "Boiler error F.62"
    assert "At 2026-12-30 18:20:43" in body
    assert "F.62: Gas valve shutoff delay" in body


def test_a_changed_fault_and_a_cleared_fault_each_send(mailer):
    alerts = ErrorAlerts(mailer)
    alerts.on_change("Currenterror", "62;-;-;-;-", "28;-;-;-;-", WHEN)
    alerts.on_change("Currenterror", "28;-;-;-;-", NONE, WHEN)
    assert [s for s, _ in mailer.alerts] == [
        "Boiler error F.28",
        "Boiler error cleared",
    ]
    assert "stopped reporting F.28" in mailer.alerts[1][1]


def test_other_values_and_unchanged_codes_send_nothing(mailer):
    alerts = ErrorAlerts(mailer)
    alerts.on_change("FlowTemp", "50.0;ok", "60.0;ok", WHEN)
    alerts.on_change("Currenterror", NONE, " -;-;-;-;-", WHEN)
    assert not mailer.alerts


def test_hub_passes_listed_changes_to_the_alerts(writer, mailer):
    hub = Hub(writer, 60, [])
    hub.change_listeners.append(ErrorAlerts(mailer).on_change)
    hub.record("Currenterror", "62;-;-;-;-", WHEN)  # startup: no alert
    assert not mailer.alerts
    hub.record("Currenterror", NONE, WHEN)
    hub.record("Currenterror", "62;-;-;-;-", WHEN)
    assert [s for s, _ in mailer.alerts] == [
        "Boiler error cleared",
        "Boiler error F.62",
    ]
