import wave, numpy as np

w = wave.open("zen_ref.wav", "rb")
sr, nch, nf = w.getframerate(), w.getnchannels(), w.getnframes()
data = np.frombuffer(w.readframes(nf), dtype=np.int16).astype(np.float64)
if nch == 2:
    data = data.reshape(-1, 2).mean(axis=1)
dur = len(data) / sr
print("sample rate %d Hz | %d ch | %.2f s" % (sr, nch, dur))

# envelope -> separate quiet (hum-only) from speech
win = max(1, int(sr * 0.05))
env = np.sqrt(np.convolve(data ** 2, np.ones(win) / win, mode="same"))
quiet = data[env < np.percentile(env, 25)]
loud  = data[env > np.percentile(env, 70)]
print("quiet %.0f%% | loud %.0f%%" % (100*len(quiet)/len(data), 100*len(loud)/len(data)))

def peaks(sig, lo, hi, n=6):
    if len(sig) < 256: return []
    sig = sig - np.mean(sig)
    spec = np.abs(np.fft.rfft(sig * np.hanning(len(sig))))
    fr = np.fft.rfftfreq(len(sig), 1.0 / sr)
    band = (fr >= lo) & (fr <= hi)
    order = np.argsort(spec[band])[::-1][:n]
    return [round(float(fr[band][i]), 1) for i in order]

print("HUM candidates (quiet, 30-400 Hz):", peaks(quiet, 30, 400))
print("Voice/full peaks (60-500 Hz):     ", peaks(data, 60, 500))
print("Low rumble (quiet, 20-120 Hz):    ", peaks(quiet, 20, 120))
