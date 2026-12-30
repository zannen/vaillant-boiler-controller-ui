"""Values read from the boiler, and how they are logged and charted."""

# name -> minimum seconds between reads (0 = every pass)
VALUES = {
    "Flame": 0,
    "Statenumber": 0,
    "FanSpeed": 0,
    "IonisationVoltageLevel": 0,
    "HwcWaterflow": 0,
    "FlowTemp": 0,
    "Gasvalve": 0,
    "PumpPower": 0,
    "Ignitor": 2,
    "ReturnTemp": 2,
    "HwcTemp": 2,
    "PositionValveSet": 2,
    "HwcDemand": 2,
    "StorageTemp": 10,
    "WaterPressure": 30,
    "Currenterror": 30,
    "DeactivationsTemplimiter": 30,
    "DeactivationsIFC": 30,
    "CounterStartattempts1": 30,
}

# Numeric values only appear in the change list once they have moved this far
# from the last listed value. Everything else (on/off, status numbers,
# counters, error codes) is listed on every change.
THRESHOLDS = {
    "FlowTemp": 1.0,
    "ReturnTemp": 1.0,
    "HwcTemp": 1.0,
    "StorageTemp": 1.0,
    "HwcWaterflow": 0.5,
    "FanSpeed": 200,
    "WaterPressure": 0.05,
    "IonisationVoltageLevel": 10,
    "PumpPower": 10,
}

# Values kept as a time series for the charts; switches are stored as 1/0.
SAMPLE_KEYS = [
    "FlowTemp",
    "ReturnTemp",
    "HwcTemp",
    "rise",
    "FanSpeed",
    "HwcWaterflow",
    "PumpPower",
    "WaterPressure",
    "IonisationVoltageLevel",
    "Flame",
    "Gasvalve",
    "HwcDemand",
    "Statenumber",
    "PositionValveSet",
]
SWITCHES = {"Flame", "Gasvalve", "HwcDemand"}

CHANGE_HISTORY = 500

# Changes of these values are events, marked on the burner chart; the last
# EVENT_DAYS of them are kept in memory (the longest chart window is 30 days).
EVENT_NAMES = [
    "DeactivationsTemplimiter",
    "DeactivationsIFC",
    "CounterStartattempts1",
    "Currenterror",
]
EVENT_DAYS = 31
# samples further apart than this are not joined (and give no rise value)
GAP_MS = 15000

# Long chart windows use per-bucket summaries (mean/min/max of each sample
# value), kept in memory and saved in the summaries table:
# (name, bucket ms, minutes kept)
TIERS = [
    ("1min", 60_000, 2 * 1440),
    ("15min", 15 * 60_000, 31 * 1440),
]

# summaries table columns after tier and ms: mean, min and max of each value
SUMMARY_COLUMNS = [
    f"{k}_{s}" for k in SAMPLE_KEYS for s in ("mean", "min", "max")
]

# Fault code -> meaning (ecoTEC plus installation manual, table 8.4)
FAULTS = {
    0: "Flow NTC open circuit",
    1: "Return NTC open circuit",
    10: "Flow NTC short circuit",
    11: "Return NTC short circuit",
    13: "Tank NTC short circuit",
    20: "Safety temperature limiter by NTC activated",
    22: "Dry fire",
    23: "Water shortage: flow/return temperature difference too large",
    24: "Water shortage: temperature rise too quick",
    25: "Interruption in the compact thermal module cable harness",
    27: "Incorrect sensing of flame",
    28: "Appliance does not start: ignition attempts during start failed",
    29: "Flame went out during operation and re-ignition attempts failed",
    32: "Fan speed variation",
    49: "eBUS undervoltage",
    61: "Gas valve control defective",
    62: "Gas valve shutoff delay",
    63: "EEPROM error",
    64: "Electronics/NTC fault",
    65: "Electronics temperature too high",
    67: "Flame detector input signal outside the limits",
    70: "No valid DSN in display and/or mainboard",
    71: "Flow NTC reports a constant value",
    72: "Flow and/or return NTC fault",
    73: "Water pressure sensor signal too low",
    74: "Water pressure sensor signal too high",
    75: "No pressure rise detected on turning on the pump",
    76: "Overheating protection on primary heat exchanger triggered",
    77: "Condensate pump or accessory feedback blocks heating",
    78: "Wrong configuration with accessory",
}
