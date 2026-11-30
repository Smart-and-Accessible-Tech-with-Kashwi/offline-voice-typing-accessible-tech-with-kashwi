"""Windows waveIn capture and Unicode insertion. No audio leaves this process."""
import ctypes as C
from ctypes import wintypes as W
import queue
import threading
import time

DWORD_PTR = C.c_size_t

class WAVEFORMATEX(C.Structure):
    _fields_ = [("wFormatTag", W.WORD), ("nChannels", W.WORD), ("nSamplesPerSec", W.DWORD),
                ("nAvgBytesPerSec", W.DWORD), ("nBlockAlign", W.WORD),
                ("wBitsPerSample", W.WORD), ("cbSize", W.WORD)]

class WAVEHDR(C.Structure):
    _fields_ = [("lpData", C.c_void_p), ("dwBufferLength", W.DWORD),
                ("dwBytesRecorded", W.DWORD), ("dwUser", DWORD_PTR),
                ("dwFlags", W.DWORD), ("dwLoops", W.DWORD),
                ("lpNext", C.c_void_p), ("reserved", DWORD_PTR)]

class Recorder:
    def __init__(self):
        self.stop_event = threading.Event()
        self.ready_event = threading.Event()
        self.error = None
        self.audio = bytearray()
        self.device = C.c_void_p()

    def stop(self):
        self.stop_event.set()

    def run(self, on_ready, max_seconds=120):
        mm = C.WinDLL("winmm")
        mm.waveInOpen.argtypes = [C.POINTER(C.c_void_p), W.UINT, C.POINTER(WAVEFORMATEX), DWORD_PTR, DWORD_PTR, W.DWORD]
        for name in ("waveInPrepareHeader", "waveInAddBuffer", "waveInUnprepareHeader"):
            getattr(mm, name).argtypes = [C.c_void_p, C.POINTER(WAVEHDR), W.UINT]
        for name in ("waveInStart", "waveInReset", "waveInClose"):
            getattr(mm, name).argtypes = [C.c_void_p]
        fmt = WAVEFORMATEX(1, 1, 16000, 32000, 2, 16, 0)
        buffers, prepared = [], []
        cursor = 0
        def check(code):
            if code:
                raise OSError("Windows microphone error %d. Check microphone permissions and default input device." % code)
        try:
            check(mm.waveInOpen(C.byref(self.device), 0xFFFFFFFF, C.byref(fmt), 0, 0, 0))
            for unused in range(6):
                buf = C.create_string_buffer(3200)
                header = WAVEHDR(C.cast(buf, C.c_void_p), 3200, 0, 0, 0, 0, None, 0)
                check(mm.waveInPrepareHeader(self.device, C.byref(header), C.sizeof(header)))
                prepared.append(header)
                buffers.append(buf)
                check(mm.waveInAddBuffer(self.device, C.byref(header), C.sizeof(header)))
            check(mm.waveInStart(self.device))
            if not on_ready() or self.stop_event.is_set():
                return
            self.ready_event.set()
            end = time.monotonic() + max_seconds
            while not self.stop_event.is_set() and time.monotonic() < end:
                while prepared[cursor].dwFlags & 1:
                    header = prepared[cursor]
                    self.audio.extend(C.string_at(header.lpData, header.dwBytesRecorded))
                    header.dwBytesRecorded = 0
                    check(mm.waveInAddBuffer(self.device, C.byref(header), C.sizeof(header)))
                    cursor = (cursor + 1) % len(prepared)
                self.stop_event.wait(0.02)
        except Exception as exc:
            self.error = exc
        finally:
            if self.device.value:
                mm.waveInReset(self.device)
                for offset in range(len(prepared)):
                    header = prepared[(cursor + offset) % len(prepared)]
                    if header.dwFlags & 1 and header.dwBytesRecorded:
                        self.audio.extend(C.string_at(header.lpData, header.dwBytesRecorded))
                    mm.waveInUnprepareHeader(self.device, C.byref(header), C.sizeof(header))
                mm.waveInClose(self.device)
            self.ready_event.set()


class KEYBDINPUT(C.Structure):
    _fields_ = [("wVk", W.WORD), ("wScan", W.WORD), ("dwFlags", W.DWORD),
                ("time", W.DWORD), ("dwExtraInfo", DWORD_PTR)]

class MOUSEINPUT(C.Structure):
    _fields_ = [("dx", W.LONG), ("dy", W.LONG), ("mouseData", W.DWORD),
                ("dwFlags", W.DWORD), ("time", W.DWORD), ("dwExtraInfo", DWORD_PTR)]

class INPUTUNION(C.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

class INPUT(C.Structure):
    _fields_ = [("type", W.DWORD), ("data", INPUTUNION)]


def type_unicode(text):
    user32 = C.WinDLL("user32", use_last_error=True)
    user32.SendInput.argtypes = [W.UINT, C.POINTER(INPUT), C.c_int]
    user32.SendInput.restype = W.UINT
    # Use UTF-16 units, including surrogate pairs, as required by KEYEVENTF_UNICODE.
    units = text.encode("utf-16-le")
    events = []
    for offset in range(0, len(units), 2):
        code = int.from_bytes(units[offset:offset+2], "little")
        events.extend((INPUT(1, INPUTUNION(ki=KEYBDINPUT(0, code, 4, 0, 0))),
                       INPUT(1, INPUTUNION(ki=KEYBDINPUT(0, code, 6, 0, 0)))))
    if not events:
        return
    array = (INPUT * len(events))(*events)
    if user32.SendInput(len(events), array, C.sizeof(INPUT)) != len(events):
        raise OSError("Windows blocked text insertion. Check the document before retrying; some text may have been inserted.")
