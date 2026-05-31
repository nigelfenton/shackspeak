#!/usr/bin/env python3
"""ShackSpeak — voice control for AetherSDR over TCI.

Wake-word mode (default): always listening. A VAD grabs each spoken phrase,
faster-whisper transcribes it locally (no cloud), and if it starts with the wake
word "Orac" (fuzzy-matched) the rest is parsed into a TCI command and sent to AE
(which drives the Flex).  PTT mode (MODE="ptt") = hold a key instead.

Say:  "Orac, USB"  ·  "Orac, twenty meters"  ·  "Orac, tune to 14.250"  ·  "Orac, receive"
Run:  venv\\Scripts\\python shackspeak.py
"""
import re, threading, collections, queue, difflib
import numpy as np
import sounddevice as sd
import websocket

# ---------------- config ----------------
MODE       = "ptt"                         # "ptt" (hold key) or "wake" (Orac)
TCI_URL    = "ws://10.0.0.131:40001/"      # Pi5 AetherSDR
WAKE_WORDS = ["orac", "oracle"]            # fuzzy-matched
MODEL      = "base.en"
SAMPLERATE = 16000
TRX        = 0
# VAD / utterance segmentation
VAD_AGGR        = 2          # 0..3 (higher = more aggressive about calling things non-speech)
FRAME_MS        = 30
FRAME_LEN       = SAMPLERATE * FRAME_MS // 1000      # 480 samples @ 16 kHz
START_FRAMES    = 5          # ~150 ms of speech to start an utterance
END_SIL_FRAMES  = 25         # ~750 ms of silence to end it
PAD_FRAMES      = 8          # pre-speech padding kept
# PTT (only used when MODE == "ptt")
PTT_KEY_NAME = "ctrl_r"

BANDS = {
    "one sixty": 1900000, "eighty": 3800000, "forty": 7150000, "thirty": 10130000,
    "twenty": 14250000, "seventeen": 18130000, "fifteen": 21300000,
    "twelve": 24950000, "ten": 28400000, "six": 50150000,
}
MODES = {
    "usb": "usb", "upper": "usb", "lsb": "lsb", "lower": "lsb", "cw": "cw",
    "a m": "am", "f m": "fm", "data": "digu", "digital": "digu", "digi": "digu",
}

# ---------------- TCI link ----------------
class Tci:
    def __init__(self, url): self.url, self.ws = url, None
    def connect(self):
        try:
            self.ws = websocket.create_connection(self.url, timeout=5)
            print("TCI connected:", self.url)
        except Exception as e:
            print("TCI connect failed:", e); self.ws = None
    def send(self, cmd):
        if self.ws is None: self.connect()
        if self.ws is None: return
        try:
            self.ws.send(cmd); print("  -> TCI:", cmd)
        except Exception as e:
            print("TCI send failed:", e); self.ws = None

tci = Tci(TCI_URL)

# ---------------- command parser ----------------
def parse(text):
    t = " " + text.lower().strip().strip(".!?,") + " "
    cmds = []
    if re.search(r"\b(transmit|mox|key down|go ahead)\b", t):
        cmds.append("trx:%d,true;" % TRX)
    if re.search(r"\b(receive|unkey|standby|stop transmit)\b", t):
        cmds.append("trx:%d,false;" % TRX)
    for k, mode in MODES.items():
        if re.search(r"\b" + re.escape(k) + r"\b", t):
            cmds.append("modulation:%d,%s;" % (TRX, mode)); break
    m = re.search(r"\b(one sixty|eighty|forty|thirty|twenty|seventeen|fifteen|twelve|ten|six)\b", t)
    if m and ("meter" in t or "band" in t):
        cmds.append("vfo:%d,0,%d;" % (TRX, BANDS[m.group(1)]))
    if "tune" in t:
        fm = re.search(r"(\d{1,3}(?:\.\d+)?)", t)
        if fm:
            mhz = float(fm.group(1))
            if mhz < 1000:
                cmds.append("vfo:%d,0,%d;" % (TRX, int(round(mhz * 1_000_000))))
    return cmds

# ---------------- wake-word match ----------------
def strip_wake(text):
    """If transcript starts with the wake word (fuzzy), return the command part; else None."""
    t = text.lower().strip().strip(".,!?;:")
    words = t.split()
    if not words:
        return None
    for n in (2, 1):
        if len(words) < n:
            continue
        head_join = "".join(words[:n])
        head_sp   = " ".join(words[:n])
        for w in WAKE_WORDS:
            r = max(difflib.SequenceMatcher(None, head_join, w).ratio(),
                    difflib.SequenceMatcher(None, head_sp, w).ratio())
            if r >= 0.66:
                return " ".join(words[n:]).strip()
    return None

# ---------------- whisper (lazy) ----------------
model = None
def load_model():
    global model
    import truststore                    # Windows cert store (AV HTTPS inspection)
    truststore.inject_into_ssl()
    from faster_whisper import WhisperModel
    print("loading whisper '%s'..." % MODEL)
    model = WhisperModel(MODEL, device="cpu", compute_type="int8")
    print("model ready.")

def transcribe(audio):
    segs, _ = model.transcribe(audio, language="en", beam_size=1)
    return " ".join(s.text for s in segs).strip()

# ---------------- act on an utterance ----------------
def act(text, wake_required):
    if not text:
        return
    if wake_required:
        cmd = strip_wake(text)
        if cmd is None:
            print('  (heard "%s" — no wake word)' % text)
            return
        print('ORAC ▶ "%s"   [heard: "%s"]' % (cmd, text))
    else:
        cmd = text
        print('heard: "%s"' % text)
    cmds = parse(cmd)
    if not cmds:
        print("  (no command matched)")
    for c in cmds:
        tci.send(c)

# ---------------- wake mode (always listening + VAD) ----------------
def wake_loop():
    import webrtcvad
    vad = webrtcvad.Vad(VAD_AGGR)
    q = queue.Queue()

    def cb(indata, frames, t, status):
        q.put(bytes(indata))

    stream = sd.RawInputStream(samplerate=SAMPLERATE, blocksize=FRAME_LEN,
                               dtype="int16", channels=1, callback=cb)
    stream.start()
    print('\nShackSpeak listening for "Orac".')
    print('Say (one breath):  "Orac, USB"  /  "Orac, twenty meters"  /  "Orac, tune to 14.250"')
    print("(Ctrl-C to quit)\n")

    ring = collections.deque(maxlen=PAD_FRAMES)
    triggered, voiced, silence, speech_run = False, [], 0, 0
    try:
        while True:
            frame = q.get()
            if len(frame) < FRAME_LEN * 2:
                continue
            speech = vad.is_speech(frame, SAMPLERATE)
            if not triggered:
                ring.append(frame)
                speech_run = speech_run + 1 if speech else 0
                if speech_run >= START_FRAMES:
                    triggered, voiced, silence = True, list(ring), 0
                    ring.clear()
            else:
                voiced.append(frame)
                if speech:
                    silence = 0
                else:
                    silence += 1
                    if silence >= END_SIL_FRAMES:
                        audio = np.frombuffer(b"".join(voiced), dtype=np.int16).astype(np.float32) / 32768.0
                        triggered, voiced, speech_run = False, [], 0
                        if len(audio) >= SAMPLERATE * 0.3:
                            threading.Thread(target=act, args=(transcribe(audio), True), daemon=True).start()
    finally:
        stream.stop(); stream.close()

# ---------------- ptt mode (hold key) ----------------
def ptt_loop():
    from pynput import keyboard
    PTT_KEY = getattr(keyboard.Key, PTT_KEY_NAME)
    state = {"frames": [], "rec": False, "stream": None, "busy": False}

    def cb(indata, frames, t, status):
        if state["rec"]:
            state["frames"].append(indata.copy())

    def on_press(key):
        if key == PTT_KEY and not state["rec"] and not state["busy"]:
            state["frames"], state["rec"] = [], True
            state["stream"] = sd.InputStream(samplerate=SAMPLERATE, channels=1,
                                             dtype="float32", callback=cb)
            state["stream"].start(); print("[listening...]")

    def on_release(key):
        if key == PTT_KEY and state["rec"]:
            state["busy"], state["rec"] = True, False
            s = state["stream"];  s.stop(); s.close(); state["stream"] = None
            audio = np.concatenate(state["frames"]).flatten() if state["frames"] else None
            def work():
                if audio is not None and len(audio) >= SAMPLERATE * 0.25:
                    act(transcribe(audio), False)
                else:
                    print("(too short)")
                state["busy"] = False
            threading.Thread(target=work, daemon=True).start()

    print("\nShackSpeak PTT ready. HOLD %s, speak, release.\n" % PTT_KEY_NAME)
    with keyboard.Listener(on_press=on_press, on_release=on_release) as L:
        L.join()

# ---------------- main ----------------
def main():
    load_model()
    tci.connect()
    (wake_loop if MODE == "wake" else ptt_loop)()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nbye")
