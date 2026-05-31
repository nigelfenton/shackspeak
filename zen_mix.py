import numpy as np, wave, av

SR = 22254

def decode_mp3(path, sr=SR):
    cont = av.open(path)
    res = av.AudioResampler(format="s16", layout="mono", rate=sr)
    chunks = []
    for frame in cont.decode(audio=0):
        for rf in res.resample(frame):
            chunks.append(rf.to_ndarray().reshape(-1))
    for rf in res.resample(None):
        chunks.append(rf.to_ndarray().reshape(-1))
    cont.close()
    return np.concatenate(chunks).astype(np.float64) / 32768.0

voice = decode_mp3("zen_thomas_mid.mp3")
n = len(voice); t = np.arange(n) / SR

# Liberator ambiance, matched to the reference analysis
lfo   = 0.7 + 0.3 * np.sin(2 * np.pi * 0.25 * t)     # slow shimmer
whine = 0.07 * lfo * np.sin(2 * np.pi * 360 * t)     # ~360 Hz resonance
sub   = 0.09 * np.sin(2 * np.pi * 22 * t)            # ~22 Hz sub rumble
mid   = 0.03 * np.sin(2 * np.pi * 118 * t)           # secondary tone
hiss  = 0.008 * np.random.randn(n)
amb   = whine + sub + mid + hiss

mix = voice + amb
mix = mix / np.max(np.abs(mix)) * 0.95
pcm = (mix * 32767).astype(np.int16)
with wave.open("zen_voice.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote zen_voice.wav — Thomas (natural) + Liberator ambiance (360/22/118 Hz)")
