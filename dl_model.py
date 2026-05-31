import truststore        # use the Windows cert store (handles AV HTTPS inspection)
truststore.inject_into_ssl()
from faster_whisper import WhisperModel
print("downloading + caching base.en (one-time, ~140 MB)...")
WhisperModel("base.en", device="cpu", compute_type="int8")
print("model cached — first run will be instant")
