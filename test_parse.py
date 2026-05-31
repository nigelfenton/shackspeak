from shackspeak import parse
tests = [
    "USB", "go to LSB", "CW", "data mode",
    "twenty meters", "forty meter band", "ten meters", "one sixty meters",
    "tune to 14.250", "tune fourteen point two five oh", "tune to 7.150",
    "mox", "transmit now", "receive", "standby",
    "what's the weather",          # should match nothing
]
for t in tests:
    print("%-32s -> %s" % ('"' + t + '"', parse(t)))
