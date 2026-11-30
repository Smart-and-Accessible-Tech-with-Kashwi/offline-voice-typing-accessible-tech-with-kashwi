# TypeTalk AI offline Hindi/English adaptation, 24 November 2026.
# Upstream TypeTalk AI: Copyright (C) 2025-2026 Md Hridoy Sheikh.
# https://github.com/hridoyhub/TypeTalk-AI-NVDA-Addon
# Modified version, GPL-3.0-or-later. This is not an upstream release.
# Recording/recognition, settings and controls replaced for offline operation.
"""Smart and Accessible Tech with Kashwi: experimental NVDA integration, not Windows-tested."""
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import wave
import webbrowser
import wx
import api
import config
import controlTypes
import globalPluginHandler
import globalVars
import buildVersion
import struct
import gui
from gui import guiHelper
from gui.settingsDialogs import SettingsPanel, NVDASettingsDialog
from scriptHandler import script
import tones
import speech
import ui
from logHandler import log
from .core import decode_command, pcm_rms, transcript_from_json
from .windows import Recorder, type_unicode
from . import setup_models

SECTION = "typeTalkOfflineHiEn"
ROOT = Path(__file__).resolve().parent
config.conf.spec[SECTION] = {
    "language": "string(default='hi')",
    "threads": "integer(default=2,min=1,max=16)",
}

class DictationPanel(SettingsPanel):
    title = "Smart and Accessible Tech with Kashwi (experimental)"

    def makeSettings(self, settingsSizer):
        helper = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)
        self.language = helper.addLabeledControl("Dictation &language", wx.Choice, choices=["Hindi", "English"])
        self.language.SetSelection(0 if config.conf[SECTION]["language"] == "hi" else 1)
        self.threads = helper.addLabeledControl("CPU &threads", wx.SpinCtrl, min=1, max=16)
        self.threads.SetValue(config.conf[SECTION]["threads"])
        youtube = helper.addItem(wx.Button(self, label="Open &YouTube channel (requires internet)"))
        youtube.Bind(wx.EVT_BUTTON, self.onYouTube)
        helper.addItem(wx.StaticText(self, label="Offline edition by Smart and Accessible Tech with Kashwi.\nModified from TypeTalk AI by Md Hridoy Sheikh, GPL 3 or later.\nContact: manishsahu75547@gmail.com, +916264175091"))
        helper.addItem(wx.StaticText(self, label="Dictation is local. Only explicit model setup and the YouTube button use internet.\nHindi output needs manual punctuation and proofreading.\nRecord up to 120 seconds, review the result, then insert.\nExperimental: Windows/NVDA integration has not been tested."))

    def onYouTube(self, event):
        # Only explicit activation opens the browser. Nothing opens at installation/startup.
        gui.messageBox("The YouTube button opens an external website and needs internet. Keep it closed during an offline exam.", "YouTube channel", wx.OK | wx.ICON_INFORMATION)
        webbrowser.open("https://youtube.com/@accessibletechwithkashwi?si=U2QaXxw84dVggjaf")

    def onSave(self):
        config.conf[SECTION]["language"] = "hi" if self.language.GetSelection() == 0 else "en"
        config.conf[SECTION]["threads"] = self.threads.GetValue()

class ProcessingIndicator(wx.Frame):
    """Modeless, non-activating indeterminate indicator, not a percent meter."""
    def __init__(self):
        super().__init__(gui.mainFrame, title="Offline speech processing", size=(540, 180),
                         style=wx.DEFAULT_FRAME_STYLE & ~wx.CLOSE_BOX)
        panel = wx.Panel(self)
        layout = wx.BoxSizer(wx.VERTICAL)
        self.label = wx.StaticText(panel, label="Processing offline. Elapsed: 0 seconds. Progress percentage unavailable.")
        self.label.Wrap(480)
        self.gauge = wx.Gauge(panel, range=100, size=(480, 24))
        self.gauge.SetName("Offline recognition progress, percentage unavailable")
        self.note = wx.StaticText(panel, label="Wait for the ready announcement. NVDA+Control+Shift+Escape cancels.")
        self.note.Wrap(480)
        layout.Add(self.label, 0, wx.ALL | wx.EXPAND, 12)
        layout.Add(self.gauge, 0, wx.LEFT | wx.RIGHT | wx.EXPAND, 12)
        layout.Add(self.note, 0, wx.ALL | wx.EXPAND, 12)
        panel.SetSizer(layout)
        self.ShowWithoutActivating()

    def pulse(self, elapsed):
        self.label.SetLabel("Processing offline. Elapsed: %d seconds. Progress percentage unavailable." % elapsed)
        self.gauge.Pulse()


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    scriptCategory = "Smart and Accessible Tech with Kashwi"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if struct.calcsize("P") != 8 or (buildVersion.version_year, buildVersion.version_major) < (2026, 1):
            raise RuntimeError("This experimental offline edition requires 64-bit NVDA 2026.1 or later.")
        self.state = "idle"
        self.recorder = None
        self.process = None
        self.pending = ""
        self.last_processed_text = ""
        self.last_target = None
        self.target = None
        self.generation = 0
        self.closed = False
        self.workerThread = None
        self.toggling = False
        self.insertion = None
        self.processingIndicator = None
        self.processingStarted = None
        self.processingTickCount = 0
        self.processingLastSpoken = 0
        self.setup_cancel = threading.Event()
        NVDASettingsDialog.categoryClasses.append(DictationPanel)

    def terminate(self):
        self.closed = True
        self.stopProcessingFeedback()
        self.insertion = None
        self.last_processed_text = ""
        self.pending = ""
        self.setup_cancel.set()
        self.generation += 1
        if self.recorder:
            self.recorder.stop()
        if self.process:
            self.process.kill()
        if DictationPanel in NVDASettingsDialog.categoryClasses:
            NVDASettingsDialog.categoryClasses.remove(DictationPanel)
        super().terminate()

    def say(self, message):
        if not self.closed:
            ui.message(message)

    def cue(self, start):
        # Short high double cue starts; long lower cue stops.
        tones.beep(1000 if start else 440, 70 if start else 220)
        if start:
            tones.beep(1400, 70)

    def safeTarget(self):
        if globalVars.appArgs.secure:
            return None
        obj = api.getFocusObject()
        if controlTypes.State.PROTECTED in obj.states:
            return None
        if controlTypes.State.READONLY in obj.states:
            return None
        if obj.role not in (controlTypes.Role.EDITABLETEXT, controlTypes.Role.DOCUMENT) and controlTypes.State.EDITABLE not in obj.states:
            return None
        return obj

    def sameTarget(self):
        current = self.safeTarget()
        return current is not None and self.target is not None and current == self.target

    # TypeTalk AI command-layer workflow, adapted from upstream getScript/finish.
    def getScript(self, gesture):
        if not self.toggling:
            return super().getScript(gesture)
        original = super().getScript(gesture)
        def runAndFinish(currentGesture):
            try:
                if original:
                    return original(currentGesture)
                self.say("Command unavailable. Press the command layer then H for help.")
            finally:
                self.finish()
        return runAndFinish

    def finish(self):
        self.toggling = False
        self.clearGestureBindings()
        self.bindGestures(self.__gestures)

    @script(description="Activate TypeTalk AI offline command layer", gesture="kb:NVDA+shift+space")
    def script_activateLayer(self, gesture):
        if self.toggling:
            self.finish()
            self.say("Command layer cancelled.")
            return
        self.bindGestures(self.__VisionGestures)
        self.toggling = True
        tones.beep(700, 60)

    @script(description="Toggle offline dictation microphone")
    def script_smartDictation(self, gesture):
        if self.state in ("recording", "loading microphone"):
            self.script_stop(gesture)
        else:
            self.script_start(gesture)

    @script(description="Recover last dictation to preview without automatic insertion")
    def script_recoverText(self, gesture):
        if self.state != "idle":
            self.say("Finish recording and processing first.")
            return
        if not self.last_processed_text:
            self.say("No dictation to recover in this session.")
            return
        self.pending = self.last_processed_text
        self.target = self.last_target
        self.say("Recovered for review. " + self.pending)

    @script(description="Download and verify offline Hindi and English models with permission")
    def script_downloadModels(self, gesture):
        if self.workerThread and self.workerThread.is_alive():
            self.say("Previous work is still closing. Please wait.")
            return
        if self.state != "idle":
            self.say("Finish or cancel the current operation first.")
            return
        answer = gui.messageBox(
            "Download Hindi and English speech models now? About 341 MB is downloaded from Hugging Face, GitHub and Python package hosting. "
            "Allow at least 900 MB of free disk space for temporary setup. Models and runtime need about 356 MB installed. "
            "This setup uses internet, but later speech recognition is fully local. "
            "No microphone audio or document text is uploaded. Models are credited to AI4Bharat, NVIDIA and the named converters. "
            "This is an untested Windows/NVDA prototype for your trial, not exam-ready. "
            "Choose Yes only while online before your test.",
            "Download offline models", wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION)
        if answer != wx.YES:
            return
        self.setup_cancel.clear()
        self.state = "downloading models"
        root = Path(config.getUserDefaultConfigPath()) / "smartAccessibleKashwiModels"
        def worker():
            try:
                setup_models.install_models(root, self.setup_cancel, lambda text: wx.CallAfter(self.say, text))
                wx.CallAfter(self.setupFinished, "Model setup complete. Disconnect the network and test Hindi and English in a blank document.")
            except InterruptedError:
                wx.CallAfter(self.setupFinished, "Model setup was cancelled.")
            except Exception as exc:
                plain, detail = setup_models.describe_error(exc)
                full = str(exc) if isinstance(exc, setup_models.SetupError) else plain + " Technical detail: " + detail
                try:
                    log.error("Offline model setup failed: " + full, exc_info=True)
                except Exception:
                    pass  # A logging problem must never hide the error dialog.
                setup_models.log_line(root, "FAILED: " + full)
                wx.CallAfter(self.setupFailed, full, str(root / "setup-log.txt"))
        self.workerThread = threading.Thread(target=worker, daemon=True)
        self.workerThread.start()

    def setupFailed(self, full, logPath):
        if self.closed:
            return
        self.state = "idle"
        try:
            api.copyToClip(full + " Log file: " + logPath)
            copied = " The error text was copied to the clipboard, so you can paste it into a message."
        except Exception:
            copied = ""
        gui.messageBox("Model setup failed.\n\n" + full + "\n\nLog file: " + logPath + copied +
                       "\n\nPress U to try again. Partly downloaded files are checked again and replaced if damaged.",
                       "Offline model setup failed", wx.OK | wx.ICON_ERROR)

    def setupFinished(self, message):
        if not self.closed:
            self.state = "idle"
            self.say(message)

    @script(description="Show offline dictation help")
    def script_showHelp(self, gesture):
        self.say("Smart and Accessible Tech with Kashwi. TypeTalk AI offline adaptation. "
                 "NVDA shift space, then S starts or stops. I switches Hindi or English. "
                 "Q reports status. P reads the pending transcript. V inserts reviewed text. B recovers the last result in memory. "
                 "Escape cancels and discards. O opens settings. U downloads models only with your permission. D reports attribution. "
                 "Wait for the high double start sound before speaking. Lower long sound means microphone stopped. "
                 "Experimental, not tested on Windows or NVDA. Proofread every result.")

    @script(description="Report add-on attribution")
    def script_showAbout(self, gesture):
        self.say("Smart and Accessible Tech with Kashwi. Modified TypeTalk AI by Md Hridoy Sheikh. "
                 "GPL version 3 or later. Offline Hindi and English adaptation. "
                 "Models: AI4Bharat IndicConformer and NVIDIA Parakeet. Contact manishsahu75547@gmail.com, plus 91 6264175091. Experimental Windows integration, not tested.")

    def event_gainFocus(self, obj, nextHandler):
        if self.state == "recording" and not self.sameTarget() and self.recorder:
            self.recorder.stop()
        nextHandler()

    @script(description="Start recording offline dictation", gesture="kb:NVDA+control+shift+r")
    def script_start(self, gesture):
        if self.workerThread and self.workerThread.is_alive():
            self.say("Previous recording is still closing. Please wait.")
            return
        if self.state != "idle":
            self.say("Busy. Stop recording, or cancel with NVDA control shift Escape.")
            return
        if self.pending:
            self.say("A transcript is waiting. Insert it or cancel before recording again.")
            return
        target = self.safeTarget()
        if not target:
            self.say("Place the cursor in an editable document first. Password and read-only fields are blocked.")
            return
        language = config.conf[SECTION]["language"]
        model_dir = Path(config.getUserDefaultConfigPath()) / "smartAccessibleKashwiModels" / language
        model = model_dir / "model.onnx"
        tokens = model_dir / "tokens.txt"
        exe = Path(config.getUserDefaultConfigPath()) / "smartAccessibleKashwiModels" / "runtime" / "sherpa-onnx-offline.exe"
        if not model.is_file() or not tokens.is_file():
            self.say("The offline " + ("Hindi" if language == "hi" else "English") + " model is missing. Run the command layer then U while online to install the verified local models and runtime.")
            return
        if not exe.is_file():
            self.say("Offline recognition runtime is missing. Run the command layer then U while online to set it up.")
            return
        self.target = target
        self.state = "loading microphone"
        self.recorder = Recorder()
        self.generation += 1
        token = self.generation
        language = config.conf[SECTION]["language"]
        threads = config.conf[SECTION]["threads"]
        self.say("Preparing microphone. Wait for the start sound before speaking.")
        # Give NVDA time to finish the prompt, so it does not dictate its own speech.
        wx.CallLater(1200, self.launchRecorder, token, exe, model, tokens, threads)

    def launchRecorder(self, token, exe, model, tokens, threads):
        if token != self.generation or self.closed:
            return
        if not self.sameTarget():
            self.state = "idle"
            self.say("Microphone start cancelled because document focus changed.")
            return
        self.workerThread = threading.Thread(target=self.recordWorker, args=(token, exe, model, tokens, threads), daemon=True)
        self.workerThread.start()

    def recordingReady(self, token, gate):
        try:
            if token != self.generation or self.closed:
                return
            speech.cancelSpeech()
            self.cue(True)
            self.state = "recording"
        finally:
            gate.set()

    def recordWorker(self, token, exe, model, tokens, threads):
        recorder = self.recorder
        if token != self.generation or self.closed:
            return
        def ready():
            gate = threading.Event()
            wx.CallAfter(self.recordingReady, token, gate)
            return gate.wait(3) and token == self.generation and not self.closed
        recorder.run(ready)
        if token != self.generation or self.closed:
            return
        wx.CallAfter(self.recordingStopped, token)
        if recorder.error:
            wx.CallAfter(self.failure, token, str(recorder.error))
            return
        audio = bytes(recorder.audio)
        recorder.audio.clear()
        if len(audio) < 16000 or pcm_rms(audio) < 70:
            wx.CallAfter(self.failure, token, "No usable speech detected. Check your microphone and try again.")
            return
        try:
            with tempfile.TemporaryDirectory(prefix="typetalk-offline-") as work:
                wavpath, output = Path(work)/"recording.wav", Path(work)/"result"
                with wave.open(str(wavpath), "wb") as wav:
                    wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(16000); wav.writeframes(audio)
                audio = b""
                command = decode_command(exe, model, tokens, wavpath, threads)
                if token != self.generation or self.closed:
                    return
                self.process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                creationflags=subprocess.CREATE_NO_WINDOW)
                if token != self.generation or self.closed:
                    self.process.kill()
                try:
                    raw_result, errors = self.process.communicate(timeout=600)
                except subprocess.TimeoutExpired:
                    self.process.kill(); self.process.communicate()
                    raise RuntimeError("Recognition timed out after ten minutes. Try a smaller model or shorter phrase.")
                if self.process.returncode:
                    raise RuntimeError("Offline recognition failed. Check the selected model and runtime files.")
                text = transcript_from_json(raw_result.decode("utf-8"))
            wx.CallAfter(self.resultReady, token, text)
        except Exception as exc:
            # Deliberately never log private speech or the decoder output.
            log.error("TypeTalk offline dictation processing failed (%s)", type(exc).__name__)
            wx.CallAfter(self.failure, token, str(exc))
        finally:
            self.process = None

    def recordingStopped(self, token):
        if token != self.generation or self.closed:
            return
        self.state = "processing"
        self.cue(False)
        self.say("Microphone off. Processing offline. Progress percentage is unavailable. Please wait for the ready sound.")
        self.startProcessingFeedback(token)

    def startProcessingFeedback(self, token):
        self.stopProcessingFeedback()
        self.processingStarted = time.monotonic()
        self.processingTickCount = 0
        self.processingLastSpoken = 0
        try:
            self.processingIndicator = ProcessingIndicator()
        except Exception:
            # Sound/status feedback continues even if the visual indicator fails.
            self.processingIndicator = None
        wx.CallLater(1000, self.processingPulse, token)

    def stopProcessingFeedback(self):
        indicator = self.processingIndicator
        self.processingIndicator = None
        self.processingStarted = None
        if indicator:
            try:
                indicator.Destroy()
            except Exception:
                pass

    def processingPulse(self, token):
        if self.closed or token != self.generation or self.state != "processing" or self.processingStarted is None:
            return
        elapsed = int(time.monotonic() - self.processingStarted)
        if self.processingIndicator:
            try:
                self.processingIndicator.pulse(elapsed)
            except Exception:
                pass
        # Alternating up/down pitches show waiting, never estimated percentage.
        pitches = (520, 660, 820, 660)
        tones.beep(pitches[self.processingTickCount % len(pitches)], 45)
        self.processingTickCount += 1
        if elapsed - self.processingLastSpoken >= 15:
            self.processingLastSpoken = elapsed
            self.say("Still processing offline. %d seconds elapsed. Percentage unavailable." % elapsed)
        wx.CallLater(1000, self.processingPulse, token)

    def failure(self, token, message):
        if token != self.generation or self.closed:
            return
        self.stopProcessingFeedback()
        self.state = "idle"
        tones.beep(300, 180)
        self.say("Processing stopped. " + message)

    def resultReady(self, token, text):
        if token != self.generation or self.closed:
            return
        self.stopProcessingFeedback()
        self.state = "idle"
        tones.beep(1200, 90)
        tones.beep(1600, 120)
        self.pending = text
        self.last_processed_text = text
        self.last_target = self.target
        if not text:
            self.say("No text recognized.")
            return
        self.say("Transcript ready. " + text + ". Review with NVDA control shift P. Insert with NVDA control shift I, or discard with NVDA control shift Escape.")

    @script(description="Stop microphone and transcribe offline", gesture="kb:NVDA+control+shift+s")
    def script_stop(self, gesture):
        if self.state == "loading microphone":
            self.generation += 1
            if self.recorder:
                self.recorder.stop()
            self.state = "idle"
            self.cue(False)
            self.say("Microphone start cancelled.")
        elif self.state == "recording" and self.recorder:
            self.recorder.stop()
        else:
            self.say("Microphone is not recording. Status: " + self.state)

    @script(description="Switch dictation language between Hindi and English", gesture="kb:NVDA+control+shift+l")
    def script_language(self, gesture):
        if self.state != "idle":
            self.say("Stop and finish processing before switching language.")
            return
        cfg = config.conf[SECTION]
        cfg["language"] = "en" if cfg["language"] == "hi" else "hi"
        self.say("English" if cfg["language"] == "en" else "Hindi")

    @script(description="Read pending transcript without inserting", gesture="kb:NVDA+control+shift+p")
    def script_preview(self, gesture):
        self.say(self.pending or "No transcript waiting.")

    @script(description="Insert reviewed transcript into the original document", gesture="kb:NVDA+control+shift+i")
    def script_insert(self, gesture):
        if self.state == "inserting":
            self.say("Text is still being sent. Please wait. Do not press insert again. Escape cancels remaining input.")
            return
        if not self.pending or self.state != "idle":
            self.say("No transcript ready for insertion.")
            return
        if not self.sameTarget():
            self.say("Focus changed. Return to the original editable document, then insert. Nothing was typed.")
            return
        # Lock immediately, before the delayed callback, to prevent repeat V.
        self.state = "inserting"
        self.generation += 1
        token = self.generation
        self.say("Sending text to Windows. Please wait. Do not type or move the cursor. Escape cancels remaining input.")
        tones.beep(880, 60)
        wx.CallLater(350, self.insertPending, token)

    def insertPending(self, token):
        if self.closed or token != self.generation or self.state != "inserting":
            return
        if not self.pending or not self.sameTarget():
            self.state = "idle"
            tones.beep(330, 150)
            self.say("Insertion cancelled before sending because focus changed. Transcript is still waiting.")
            return
        text = self.pending + " "
        self.pending = ""
        # A whole-result recovery after partial input would duplicate text.
        self.last_processed_text = ""
        self.last_target = None
        self.insertion = {"token": token, "text": text, "offset": 0, "cue_at": time.monotonic() + 1}
        self.insertBatch(token)

    def insertBatch(self, token):
        job = self.insertion
        if self.closed or token != self.generation or not job or job["token"] != token or self.state != "inserting":
            return
        if not self.sameTarget():
            self.insertionFailed("Document focus or edit permission changed.")
            return
        text, start = job["text"], job["offset"]
        # Small synchronous calls yield back to NVDA between batches. Never retry
        # SendInput, which may have accepted only part of a batch on failure.
        end = min(start + 32, len(text))
        try:
            type_unicode(text[start:end])
        except Exception:
            self.insertionFailed("Windows did not accept all input.")
            return
        job["offset"] = end
        if end == len(text):
            wx.CallLater(150, self.insertionFinished, token)
            return
        if time.monotonic() >= job["cue_at"]:
            tones.beep(660, 35)
            job["cue_at"] = time.monotonic() + 1
        wx.CallLater(50, self.insertBatch, token)

    def insertionFailed(self, reason):
        self.insertion = None
        self.state = "idle"
        tones.beep(330, 180)
        self.say(reason + " Sending stopped. Some text may already be in the document. Check it before continuing. The transcript will not be replayed automatically.")

    def insertionFinished(self, token):
        if self.closed or token != self.generation or not self.insertion or self.state != "inserting":
            return
        self.insertion = None
        self.state = "idle"
        tones.beep(1100, 90)
        tones.beep(1500, 120)
        self.say("All text input sent to Windows. The document may still be catching up. Review it before continuing. No automatic replay.")

    @script(description="Cancel dictation and discard pending speech", gesture="kb:NVDA+control+shift+escape")
    def script_cancel(self, gesture):
        was_inserting = self.state == "inserting"
        self.stopProcessingFeedback()
        self.insertion = None
        self.generation += 1
        self.setup_cancel.set()
        if self.recorder:
            self.recorder.stop()
        if self.process:
            self.process.kill()
        self.pending = ""
        self.last_processed_text = ""
        self.last_target = None
        self.state = "idle"
        self.cue(False)
        self.say("Remaining input cancelled. Some text may already be in the document. Check it before continuing. Already sent input cannot be undone here." if was_inserting else "Dictation cancelled. Pending text discarded.")

    @script(description="Report offline dictation status", gesture="kb:NVDA+control+shift+d")
    def script_status(self, gesture):
        language = "Hindi" if config.conf[SECTION]["language"] == "hi" else "English"
        elapsed = (". %d seconds elapsed. Percentage unavailable." % int(time.monotonic() - self.processingStarted)) if self.state == "processing" and self.processingStarted is not None else ""
        self.say(language + ". " + self.state + elapsed + (". Transcript waiting." if self.pending else ". No pending text."))

    @script(description="Open offline dictation settings", gesture="kb:NVDA+control+shift+o")
    def script_settings(self, gesture):
        if self.state != "idle":
            self.say("Stop and finish dictation before opening settings.")
            return
        gui.mainFrame.popupSettingsDialog(NVDASettingsDialog, DictationPanel)

    __gestures = {
        "kb:NVDA+shift+space": "activateLayer",
        "kb:NVDA+control+shift+r": "start",
        "kb:NVDA+control+shift+s": "stop",
        "kb:NVDA+control+shift+l": "language",
        "kb:NVDA+control+shift+p": "preview",
        "kb:NVDA+control+shift+i": "insert",
        "kb:NVDA+control+shift+escape": "cancel",
        "kb:NVDA+control+shift+d": "status",
        "kb:NVDA+control+shift+o": "settings",
    }
    __VisionGestures = {
        "kb:s": "smartDictation",
        "kb:i": "language",
        "kb:q": "status",
        "kb:p": "preview",
        "kb:b": "recoverText",
        "kb:v": "insert",
        "kb:escape": "cancel",
        "kb:o": "settings",
        "kb:u": "downloadModels",
        "kb:h": "showHelp",
        "kb:d": "showAbout",
    }
