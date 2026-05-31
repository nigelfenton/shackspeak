from shackspeak import strip_wake, parse
samples = [
    "Orac, USB", "oracle twenty meters", "or rack tune to 14.250",
    "orac receive", "Orac. forty meters", "horak ten meters",
    "or act CW", "aurac tune to 7.150",
    "what time is it", "the oracle of delphi",   # should not produce a command
]
for s in samples:
    cmd = strip_wake(s)
    out = parse(cmd) if cmd is not None else "-"
    print("%-30s  wake-> %-22s  parse-> %s" % ('"' + s + '"', repr(cmd), out))
