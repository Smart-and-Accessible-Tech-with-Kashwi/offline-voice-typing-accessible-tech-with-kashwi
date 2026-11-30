"""Platform-neutral decoder contract and silence screening."""
import json
import math
import struct
import unicodedata
try:
    from .patterns import normalize_text
except ImportError:
    import unicodedata
    def normalize_text(text):
        return unicodedata.normalize("NFC", text)


def transcript_from_json(data):
    obj = json.loads(data)
    if not isinstance(obj, dict) or not isinstance(obj.get("text"), str):
        raise ValueError("Invalid decoder output")
    text = normalize_text(" ".join(obj["text"].split()))
    # User adds punctuation manually: remove decoder-generated punctuation/symbols only.
    # Never transform spoken words such as comma into a symbol.
    text = "".join(c for c in text if unicodedata.category(c)[0] not in ("P", "S"))
    text = " ".join(text.split())
    if len(text) > 20000:
        raise ValueError("Transcript exceeds safety limit")
    return text


def pcm_rms(data):
    if not data or len(data) % 2:
        return 0.0
    values = struct.unpack("<%dh" % (len(data) // 2), data)
    return math.sqrt(sum(v * v for v in values) / len(values))


def decode_command(exe, model, tokens, audio, threads):
    return [str(exe), "--nemo-ctc-model=" + str(model), "--tokens=" + str(tokens),
            "--num-threads=" + str(max(1, min(16, int(threads)))),
            "--decoding-method=greedy_search", "--debug=false", str(audio)]
