Offline Voice Typing Accessible Tech with Kashwi
Offline Hindi and English voice typing for NVDA, version 0.1.5

Made by Smart and Accessible Tech with Kashwi for visually impaired students who type slowly and need fully offline dictation, for example during semester exams on laptops where internet is not allowed but voice typing is permitted. Adapted from TypeTalk AI by Md Hridoy Sheikh under GPL-3.0-or-later.

REQUIREMENTS
Windows 11, 64-bit NVDA 2026.1 or later; tested on Windows 11 with the latest public NVDA (2026.3.1). Approximately 8 GB RAM is the intended context, not a measured guarantee. No separate Python installation or GPU is needed. The native runtime is installed by the one-time setup action, not bundled in the add-on file.

INSTALL
1. Save your work. Keep the original online TypeTalk AI disabled, because it uses the same command-layer shortcut.
2. Open Offline-Voice-Typing-Accessible-Tech-with-Kashwi-0.1.5.nvda-addon and confirm NVDA's install prompt.
3. Restart NVDA when asked.

DOWNLOAD MODELS ONCE, BEFORE GOING OFFLINE
1. While online, press NVDA+Shift+Space, release it, then press U.
2. Listen to the download/space/privacy warning. Choose Yes only if you want setup now.
3. It downloads five public files from Hugging Face, GitHub and Python package hosting, about 341 MB total. The add-on file is under 1 MB, so all required downloads are below 400 MB. Allow at least 900 MB free disk space while extracting. Installed runtime/models take about 356 MB.
4. NVDA announces file progress. Wait for the explicit model-setup-complete message. Do not start dictation while setup is busy. NVDA+Control+Shift+Escape cancels, though a blocked network read may take up to its 30-second timeout to return.
5. SHA-256 and exact file sizes are checked before downloaded models are used. Failed/cancelled partial downloads are removed. A new attempt restarts the download; there is no resume support.
6. Models are saved under NVDA's configuration folder in smartAccessibleKashwiModels. They are not redownloaded when you dictate. Internet is used only by explicit model setup or the optional YouTube button.

USING IT OFFLINE
1. You can now disconnect Wi-Fi/internet completely.
2. Open a document, place the cursor in its text area, and use headphones so NVDA speech does not enter the microphone.
3. Press NVDA+Shift+Space, release, then I to select Hindi or English. NVDA speaks the chosen language.
4. Press NVDA+Shift+Space, release, then S. Wait for the short high double sound before speaking. Recording stops automatically after 120 seconds at most.
5. Press NVDA+Shift+Space, release, then S again to stop. The long lower sound means the microphone is off. Wait while recognition processes locally.
6. NVDA reads the result. Press the command layer then P to hear it again. No text is inserted automatically.
7. Return to the same original text area and caret position. Press the command layer then V to insert the reviewed text. If focus changed, insertion is blocked. Check what was written. Moving the caret or selecting text within the same control is not blocked, so be careful about the insertion position.

RECOGNITION PROCESSING FEEDBACK
After stopping the microphone, a non-activating progress window shows an indeterminate moving bar and elapsed seconds. No real percentage is available from the recognizer. A soft repeating up/down pitch pattern signals waiting, and a reminder is spoken every fifteen seconds. Q reports stage and elapsed time. Wait for the rising result-ready cue and transcript announcement. A low cue reports an error. Escape cancels. The window closes on result, error or cancellation. If the window cannot open, sound and status feedback continue.

This is not a speed improvement or a promise about the remaining time. Recognition has a ten-minute timeout; no artificial delay is added.

INSERTION FEEDBACK
V announces sending, then a soft periodic cue indicates more input is being submitted. A rising end cue and message mean all input was sent to Windows, not that the application has finished displaying or verifying it. Wait and review the document. A low cue and warning mean input was interrupted. Do not press V repeatedly, type, select text or move the cursor while sending. Escape cancels remaining batches, but cannot recall input already accepted by Windows. After partial input, inspect the document; the whole-result recovery is cleared to avoid accidental replay. Recording remains limited to 120 seconds.

COMMAND LAYER
Press NVDA+Shift+Space, release, then one key:
S: start or stop dictation
I: switch Hindi/English
Q: hear status
P: hear pending transcript without insertion
V: insert reviewed transcript at the current caret in the original text area
B: recover the last recognized transcript in memory for review, not automatic insertion
Escape: cancel and discard pending/recovery text
U: explicit online model setup, only before offline use
O: settings
H: help
D: attribution/contact information

Direct alternatives, NVDA+Control+Shift plus:
R start, S stop, L language, P preview, I insert, Escape cancel, D status, O settings.

MANUAL PUNCTUATION
Automatic punctuation and symbol output are disabled. Saying comma or full stop leaves those spoken words as words; it does not insert a symbol. Any punctuation/symbols emitted by the recognition model are removed from the NEW transcript. Your existing document and manually typed symbols are never stripped. Enter dates, decimal points, mathematical/currency symbols and punctuation manually and check numbers carefully.

DIFFERENCES FROM ONLINE TYPETALK AI
This is a modified offline edition, not the upstream product. Its Google recognition and remote AI calls have been replaced with local models. Online grammar refinement, writing styles, translation, smart replies, contextual emoji and remote model/update features are unavailable. Custom dictionary editing is not included; no hidden word replacement is performed. It keeps the familiar command-layer approach, Hindi/English switching, settings, sounds, preview/recovery and attribution. There is no claim of feature parity. No automatic update check runs.

SETTINGS AND YOUTUBE
Settings contain language and CPU thread count, plus a keyboard-accessible YouTube button and contact/credit. The YouTube button opens an external browser only when activated and needs internet; do not use it during an offline exam. Nothing opens automatically at install/startup.

SAFETY AND PRIVACY
Audio is processed locally by a separate recognition executable. No private speech is uploaded by this edition. Temporary WAV files are used during processing and removed after normal completion/error/cancellation. A crash, forced termination or power failure may leave temporary files; secure deletion is not promised. The last transcript is held in memory for recovery until cancelled or NVDA closes. Unicode insertion can be blocked by an elevated application. If insertion fails, inspect the document before retrying because Windows may have inserted only part of it.

UNINSTALL/CLEANUP
Remove this add-on through NVDA Add-on Store, then restart NVDA. Downloaded models are kept separately to avoid accidental deletion during an add-on update. To reclaim them, close NVDA and delete the smartAccessibleKashwiModels folder inside NVDA's own user configuration folder. Do not delete the entire NVDA folder.

FEEDBACK
Tell us what works and what does not: installation, the command-layer key, the distinct start/stop sounds, model setup, Hindi/English recognition, and any error spoken. Do not send exam answers, private recordings, passwords or documents as diagnostic material.

CREDITS
Offline edition by Smart and Accessible Tech with Kashwi.
Original TypeTalk AI copyright 2025-2026 Md Hridoy Sheikh, GPL version 3 or later. Modified source and original notices are supplied alongside this package. This is not an upstream release.
Models: AI4Bharat IndicConformer Hindi, community ONNX/int8 conversion by trysem/ngiftsun; NVIDIA/Suno Parakeet English and sherpa-onnx conversion. Model cards state CC BY 4.0 for the distributed conversions/English model; links and notices are included. Runtime: sherpa-onnx Apache 2.0, ONNX Runtime MIT and their third-party notices.
Contact: manishsahu75547@gmail.com
Phone: +916264175091
Channel: https://youtube.com/@accessibletechwithkashwi?si=U2QaXxw84dVggjaf
