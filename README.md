# Offline Voice Typing Accessible Tech with Kashwi

Offline Hindi and English voice typing for NVDA. Made by **Smart and Accessible Tech with Kashwi** for visually impaired students who type slowly and need fully offline dictation, for example during semester exams on laptops where internet is not allowed but voice typing is permitted.

**Setup and demo video:** https://youtu.be/kXu5Xrrl7Tg

Adapted from **TypeTalk AI** by Md Hridoy Sheikh (https://github.com/hridoyhub/TypeTalk-AI-NVDA-Addon), licensed under GPL-3.0-or-later. This is not an upstream release.

## What it does

- Fully offline dictation in **Hindi and English** — recognition runs locally on the laptop; no speech is uploaded.
- One-time model download (~341 MB total, everything under 400 MB); after that, dictation works with internet completely disconnected.
- Distinct start and stop sounds, progress beeps during recognition and insertion, so a blind user always knows what is happening.
- Records up to 2 minutes per dictation; you review the recognized text by ear before inserting it.
- Recognized text contains no automatic punctuation or symbols — you add them yourself.

## Requirements

- Windows 11 (64-bit)
- NVDA 2026.1 or later (tested with the latest public NVDA, 2026.3.1)
- About 8 GB RAM; ~900 MB free disk during the one-time model setup

## Install

1. Download the `.nvda-addon` file from the [latest release](../../releases).
2. Keep the original online TypeTalk AI disabled (it uses the same shortcut).
3. Open the `.nvda-addon` file and confirm NVDA's install prompt. Restart NVDA.
4. While online, press `NVDA+Shift+Space`, release, then `U` to download the models once. Wait for the setup-complete message.
5. Disconnect the internet and dictate.

## Commands

Press `NVDA+Shift+Space`, release, then one key:

| Key | Action |
| --- | --- |
| S | Start / stop dictation |
| I | Switch Hindi / English |
| Q | Hear status |
| P | Hear the pending transcript (nothing is inserted) |
| V | Insert the reviewed transcript at the caret |
| B | Recover the last recognized transcript for review |
| Escape | Cancel and discard pending text |
| U | One-time online model setup |
| O | Settings |
| H | Help |
| D | Attribution and contact |

Direct alternatives also exist with `NVDA+Control+Shift` (R start, S stop, L language, P preview, I insert, D status, O settings).

Full usage, safety and privacy notes are in the add-on's built-in help (`doc/en/readme.txt`, Hindi: `doc/hi/readme.txt`).

## Repository contents

- `manifest.ini` — add-on manifest (NVDA 2026.1+, version 0.1.5)
- `globalPlugins/typetalkOffline/` — add-on source (modified from TypeTalk AI, original notices retained)
- `doc/` — English and Hindi help
- `licenses/` — license texts and notices for the runtime and models
- `COPYING.txt` — GNU GPL v3
- `UPSTREAM-LICENSE-NOTICE.txt` — upstream TypeTalk AI copyright notice

Models: AI4Bharat IndicConformer (Hindi), community ONNX/int8 conversion by trysem/ngiftsun; NVIDIA/Suno Parakeet (English) with sherpa-onnx conversion. Runtime: sherpa-onnx (Apache 2.0), ONNX Runtime (MIT).

## Credit

Made by **Smart and Accessible Tech with Kashwi** — https://www.youtube.com/@AccessibleTechwithKashwi

Contact: manishsahu75547@gmail.com

Original TypeTalk AI by Md Hridoy Sheikh, GPL-3.0-or-later.
