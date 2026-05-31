"""Build a Zen voice WAV at a given edge-tts pitch.  Usage: zen_build.py "+10Hz" out.wav"""
import sys, asyncio, truststore
truststore.inject_into_ssl()
import edge_tts, numpy as np, wave, av

PITCH = sys.argv[1] if len(sys.argv) > 1 else "+10Hz"
OUT   = sys.argv[2] if len(sys.argv) > 2 else "zen_voice.wav"
AMB   = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0   # ambiance level; 0 = clean voice
RATE, VOICE = "-13%", "en-GB-ThomasNeural"
TEXT = "Confirmed. Twenty meters. Fourteen point two five zero. Upper sideband."
SR, MP3 = 22254, "zen_tmp.mp3"

async def gen():
    await edge_tts.Communicate(TEXT, voice=VOICE, rate=RATE, pitch=PITCH).save(MP3)
asyncio.run(gen())

def decode(path, sr=SR):
    cont = av.open(path); res = av.AudioResampler(format="s16", layout="mono", rate=sr); out = []
    for fr in cont.decode(audio=0):
        for rf in res.resample(fr): out.append(rf.to_ndarray().reshape(-1))
    for rf in res.resample(None): out.append(rf.to_ndarray().reshape(-1))
    cont.close(); return np.concatenate(out).astype(np.float64) / 32768.0

v = decode(MP3); n = len(v); t = np.arange(n) / SR
lfo = 0.7 + 0.3 * np.sin(2*np.pi*0.25*t)
amb = AMB * (0.07*lfo*np.sin(2*np.pi*360*t) + 0.09*np.sin(2*np.pi*22*t)
       + 0.03*np.sin(2*np.pi*118*t) + 0.008*np.random.randn(n))
mix = v + amb; mix = mix / np.max(np.abs(mix)) * 0.95
with wave.open(OUT, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype(np.int16).tobytes())
print("wrote %s (pitch %s)" % (OUT, PITCH))
