---
language:
  - hi
license: cc-by-4.0
library_name: sherpa-onnx
pipeline_tag: automatic-speech-recognition
tags:
  - automatic-speech-recognition
  - sherpa-onnx
  - onnx
  - int8
  - ctc
  - conformer
  - hindi
  - android
  - on-device
base_model: ai4bharat/indicconformer_stt_hi_hybrid_ctc_rnnt_large
datasets:
  - google/fleurs
---

# IndicConformer Hindi — int8, sherpa-onnx (phone-ready)

Hindi speech-to-text for **on-device** use with [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), e.g. on Android.
This is a repackaged, quantised copy of **AI4Bharat's IndicConformer Hindi** (~120M parameters, CTC head) — not a new or retrained model.

Built for [Subtle](https://huggingface.co/ngiftsun), a live-subtitle app that transcribes and translates video audio on the phone.

## What was done

1. Started from the community CTC-only ONNX export [`trysem/indicconformer-120m-onnx`](https://huggingface.co/trysem/indicconformer-120m-onnx) (`hi/`), itself exported from [`ai4bharat/indicconformer_stt_hi_hybrid_ctc_rnnt_large`](https://huggingface.co/ai4bharat/indicconformer_stt_hi_hybrid_ctc_rnnt_large).
2. Added the metadata sherpa-onnx's NeMo-CTC loader needs (`vocab_size=5633`, `subsampling_factor=4`, `normalize_type=per_feature`, `model_type=EncDecCTCModelBPE`) and wrote `tokens.txt` (blank `<blk>` last, id 5632).
3. Dynamic int8 weight quantisation with ONNX Runtime, two variants:
   - `model.int8-matmul.onnx` (**recommended**, 198 MB): per-channel int8 for MatMul layers only; convolutions stay float. Matches fp32 accuracy and is the fastest.
   - `model.int8.onnx` (140 MB): all weights int8. Smaller, but drops noticeably more words on fast code-mixed (Hinglish) speech.

## Files

| File | Size | Notes |
|---|---|---|
| `model.int8-matmul.onnx` | 198 MB | recommended; input: 16 kHz mono audio (sherpa-onnx computes 80-dim log-mel features) |
| `model.int8.onnx` | 140 MB | smaller, less accurate on Hinglish |
| `tokens.txt` | 0.1 MB | 5,632 BPE tokens + blank |

## Usage (Python)

```python
import sherpa_onnx, soundfile as sf

rec = sherpa_onnx.OfflineRecognizer.from_nemo_ctc(
    model="model.int8-matmul.onnx", tokens="tokens.txt", num_threads=2)
audio, sr = sf.read("hindi.wav", dtype="float32")  # 16 kHz mono
s = rec.create_stream(); s.accept_waveform(sr, audio); rec.decode_stream(s)
print(s.result.text)
```

On Android use `OfflineRecognizer` with `OfflineNemoEncDecCtcModelConfig(model=…)` from the sherpa-onnx AAR. The model is non-streaming; for live captions, pair it with a VAD and re-decode the current speech segment periodically.

## Evaluation

25 utterances from Google FLEURS `hi_in` dev, laptop CPU, 2 threads. WER/CER after removing punctuation (spelling variants such as ज़्यादातर vs ज़्यादा तर count as errors). Noise = synthetic pink noise at the given signal-to-noise ratio.

| Model | Clean WER / CER | 10 dB noise WER / CER | 5 dB noise WER | Real-time factor |
|---|---|---|---|---|
| **This model (int8)** | **14.2% / 6.8%** | **20.1% / 12.2%** | **24.6%** | **0.09** |
| Same model, fp32 | 13.4% / 5.7% | — | — | 0.07 |
| Vosk small hi 0.22 | 24.4% / 14.9% | 33.3% / 23.9% | 56.2% | 0.19 |
| Omnilingual ASR 300M CTC int8 | 32.4% / 15.2% | 71.1% / 54.2% | — | 0.25 |
| Dolphin small CTC int8 | 33.9% / 22.0% | — | — | 0.10 |

Small sample and read speech: expect higher error rates on real video audio with music or overlapping voices.

### Hinglish (code-mixed Hindi-English)

200 utterances from the MUCS 2021 Hindi-English test set (OpenSLR 104; spoken technical tutorials, ~24% English words), segmented as in a live app (Silero VAD, ≤4.5 s segments, 1 s pre-roll). The model writes English words in Devanagari (e.g. "document" → डॉक्यूमेंट), so English words are scored as *caught* when an aligned Devanagari word is present.

| Variant | Size | Clean FLEURS WER | Hindi words correct | English words caught | Real-time factor |
|---|---|---|---|---|---|
| **int8-matmul** | 198 MB | **12.7%** | **61.0%** | **79.6%** | **0.06** |
| fp32 | 493 MB | 13.4% | 61.6% | 81.0% | 0.07 |
| int8 (all weights) | 140 MB | 14.2% | 57.3% | 74.5% | 0.09 |
| int8 per-channel (all weights) | 141 MB | 16.9% | 55.3% | 71.8% | 0.21 |

## Limitations

- Hindi only; Devanagari output without punctuation.
- Non-streaming CTC model (live use needs VAD + periodic re-decoding).
- Full int8 quantisation drops words on fast code-mixed speech; the MatMul-only variant avoids this.
- English words in Hinglish come out in Devanagari script.

## License and credits

- Original model: **AI4Bharat**, IndicConformer — MIT license.
- ONNX export: `trysem/indicconformer-120m-onnx` — CC-BY-4.0.
- This repackaging is released under **CC-BY-4.0**; please credit AI4Bharat when using it.
