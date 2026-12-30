"""Email alerts for boiler fault codes."""

from .constants import FAULTS


def fault_codes(raw):
    """Fault codes in a Currenterror value: "62;-;-;-;-" -> ["62"];
    "-;-;-;-;-" (no fault) or None -> []."""
    return [c.strip() for c in (raw or "").split(";") if c.strip("- ")]


def describe(code):
    meaning = FAULTS.get(int(code)) if code.isdigit() else None
    return f"F.{code}" + (f": {meaning}" if meaning else "")


class ErrorAlerts:
    """Emails when the boiler reports a fault code, when the code changes,
    and when it clears. The first reading after startup sends nothing, so
    a restart during a fault doesn't send it again."""

    def __init__(self, mailer):
        self.mailer = mailer

    def on_change(self, name, old, new, when):
        if name != "Currenterror":
            return
        was, now = fault_codes(old), fault_codes(new)
        if now == was:
            return
        at = when.replace("T", " ")[:19]
        if now:
            lines = [describe(c) for c in now]
            self.mailer.alert(
                f"Boiler error {', '.join('F.' + c for c in now)}",
                f"At {at} the boiler reported:\n\n"
                + "\n".join(f"  {line}" for line in lines)
                + f"\n\nebusd value: {new}\n"
                "Check the boiler, and press its reset button if it has "
                "locked out.",
            )
        else:
            self.mailer.alert(
                "Boiler error cleared",
                f"At {at} the boiler stopped reporting "
                f"{', '.join('F.' + c for c in was)}.\n\nebusd value: {new}\n",
            )
