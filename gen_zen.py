import asyncio, truststore
truststore.inject_into_ssl()
import edge_tts

TEXT = "Confirmed. Twenty meters. Fourteen point two five zero. Upper sideband."

VOICES = {
    "zen_thomas_hi":  ("en-GB-ThomasNeural", "-15%", "-2Hz"),   # higher than before
    "zen_thomas_mid": ("en-GB-ThomasNeural", "-13%", "+0Hz"),   # natural pitch
    "zen_ryan_hi":    ("en-GB-RyanNeural",   "-12%", "+0Hz"),   # lighter British male
}

async def main():
    for name, (voice, rate, pitch) in VOICES.items():
        c = edge_tts.Communicate(TEXT, voice=voice, rate=rate, pitch=pitch)
        await c.save(name + ".mp3")
        print("saved %s.mp3   (%s, rate %s, pitch %s)" % (name, voice, rate, pitch))

asyncio.run(main())
print("done — play the .mp3 files to pick your Zen")
