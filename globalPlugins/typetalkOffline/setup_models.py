"""Explicit first-use model setup. No network code is called during dictation."""
import hashlib
import os
from pathlib import Path
import shutil
import tarfile
import tempfile
import socket
import ssl
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse
import zipfile

HINDI_MODEL_URL = "https://huggingface.co/ngiftsun/indicconformer-hi-int8-sherpa/resolve/main/model.int8-matmul.onnx"
HINDI_TOKENS_URL = "https://huggingface.co/ngiftsun/indicconformer-hi-int8-sherpa/resolve/main/tokens.txt"
ENGLISH_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8.tar.bz2"
FILES = [
    ("https://files.pythonhosted.org/packages/86/60/267823e104a5856b38601784ae6ca388cd00f219b49c8e78de380ceb63b0/sherpa_onnx_core-2.0.3-py3-none-win_amd64.whl", 17216593, "798ba3803b6461bac9eca5a7f3927f04e7a54173155e3f0479e6abd89bb4bc59", "core.whl"),
    ("https://files.pythonhosted.org/packages/6f/2e/9ccd920ab006f9ae7fb6322eda5199033b934b3d6ae0582142af2625bd8d/sherpa_onnx_bin-2.0.3-py3-none-win_amd64.whl", 21434680, "c4b04f53c8a75a993ae9c4fd9edca846f9cdd81bcb932299e937d803e344dd38", "bin.whl"),
    (HINDI_MODEL_URL, 197677836, "0782be8f731c97cb212d5416390e5c8129afec56ae0b2a785cb641cb13d12575", "hindi.onnx"),
    (HINDI_TOKENS_URL, 67605, "ee60967630213f31951817ac8b402b92ec18cce80718a24a49b388e56672dfb2", "hindi-tokens.txt"),
    (ENGLISH_URL, 104337827, "17f945007b52ccd8b7200ffc7c5652e9e8e961dfdf479cefcabd06cf5703630b", "english.tar.bz2"),
]


def file_hash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class SetupError(Exception):
    """Setup failure with a plain-language reason a person can read and report."""


def describe_error(exc):
    """Turn a low-level exception into a clear sentence plus the technical detail."""
    detail = "%s: %s" % (type(exc).__name__, exc)
    reason = getattr(exc, "reason", exc)
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code in (401, 403, 407):
            plain = "The server or a proxy or firewall refused access (HTTP %d)." % exc.code
        elif exc.code == 404:
            plain = "The file was not found on the server (HTTP 404). The download link may have changed."
        elif exc.code == 429 or exc.code >= 500:
            plain = "The server is busy or having problems (HTTP %d). Try again later." % exc.code
        else:
            plain = "The server answered with HTTP %d." % exc.code
    elif isinstance(reason, ssl.SSLError) or "CERTIFICATE" in detail.upper():
        plain = ("A secure connection could not be verified. The computer's date and time may be wrong, "
                 "or antivirus or a network filter is inspecting traffic.")
    elif isinstance(reason, socket.gaierror) or "getaddrinfo" in detail:
        plain = "The website address could not be found. The computer may be offline, or DNS or a filter is blocking it."
    elif isinstance(exc, (socket.timeout, TimeoutError)) or "timed out" in detail:
        plain = "The connection timed out. The internet may be too slow or unstable."
    elif isinstance(exc, ConnectionError) or "WinError 100" in detail:
        plain = "The connection was dropped or refused. Check internet, proxy, firewall or antivirus."
    elif isinstance(exc, PermissionError):
        plain = "Windows denied permission to write the file. Antivirus or folder permissions may be blocking it."
    elif isinstance(exc, OSError) and getattr(exc, "errno", None) == 28:
        plain = "The disk is full."
    elif isinstance(exc, SetupError):
        return str(exc), detail
    else:
        plain = "An unexpected problem occurred."
    return plain, detail


def log_line(root, text):
    try:
        Path(root).mkdir(parents=True, exist_ok=True)
        with open(Path(root) / "setup-log.txt", "a", encoding="utf-8") as stream:
            stream.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")
    except OSError:
        pass


BUNDLED_CA = Path(__file__).with_name("cacert.pem")
ENGLISH_NAME = ENGLISH_URL.rsplit("/", 1)[1]


def is_certificate_error(exc):
    reason = getattr(exc, "reason", exc)
    return (isinstance(exc, ssl.SSLCertVerificationError) or isinstance(reason, ssl.SSLCertVerificationError)
            or "CERTIFICATE_VERIFY_FAILED" in str(exc) or "local issuer certificate" in str(exc))


def system_context():
    """Windows trust store through Python's default settings. Verification stays ON."""
    return ssl.create_default_context()


def bundled_context():
    """Mozilla root list shipped with the add-on (certifi). Verification stays ON; only the trust list differs."""
    return ssl.create_default_context(cafile=str(BUNDLED_CA))


def downloads_folder():
    """Windows known Downloads folder, falling back to ~/Downloads."""
    path = None
    try:
        import ctypes
        from ctypes import wintypes
        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]
        # FOLDERID_Downloads {374DE290-123F-4565-9164-39C4925E467B}
        fid = GUID(0x374DE290, 0x123F, 0x4565, (ctypes.c_ubyte * 8)(0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(out)) == 0:
            path = Path(out.value)
            ctypes.windll.ole32.CoTaskMemFree(out)
    except Exception:
        path = None
    return path or (Path.home() / "Downloads")


def find_local_copy(name, size, expected_hash, folders):
    """A copy the user already downloaded. Accepted only if exact size and SHA256 match the pin."""
    for folder in folders:
        candidate = Path(folder) / name
        try:
            if candidate.is_file() and candidate.stat().st_size == size and file_hash(candidate) == expected_hash:
                return candidate
        except OSError:
            continue
    return None


def download(url, target, size, expected_hash, cancelled, progress, attempts=4, pause=time.sleep, contexts=None, note=lambda t: None):
    """Download with resume and retries. Verified against the pinned size and SHA256."""
    last = None
    if contexts is None:
        contexts = [("Windows certificate store", system_context), ("bundled certificate list", bundled_context)]
    level = 0
    attempt = 0
    while attempt < attempts:
        attempt += 1
        have = os.path.getsize(target) if os.path.exists(target) else 0
        if have >= size:
            # A complete or oversized leftover cannot be resumed (the server would answer 416).
            if have == size and file_hash(target) == expected_hash:
                return
            os.remove(target)
            have = 0
        headers = {"User-Agent": "TypeTalkOfflineSetup/0.1"}
        if have:
            headers["Range"] = "bytes=%d-" % have
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=60, context=contexts[level][1]()) as source:
                mode = "ab"
                if have and getattr(source, "status", 200) != 206:
                    mode = "wb"
                    have = 0
                count = have
                with open(target, mode) as dest:
                    while True:
                        if cancelled.is_set():
                            raise InterruptedError("Model setup cancelled")
                        block = source.read(1024 * 1024)
                        if not block:
                            break
                        count += len(block)
                        if count > size:
                            raise SetupError("The server sent more data than expected.")
                        dest.write(block)
                        progress(count, size)
            if os.path.getsize(target) == size:
                if file_hash(target) == expected_hash:
                    return
                os.remove(target)
                raise SetupError("The downloaded file is damaged or was changed on the way (checksum mismatch). "
                                 "A proxy, filter or antivirus may be altering downloads.")
            last = SetupError("The download stopped early at %d of %d bytes." % (os.path.getsize(target), size))
        except InterruptedError:
            raise
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code == 416 and os.path.exists(target):
                os.remove(target)
        except Exception as exc:
            last = exc
            if is_certificate_error(exc) and level + 1 < len(contexts):
                # Same strict verification, different trust list. Never switches verification off.
                level += 1
                attempt -= 1
                note("Windows could not verify the website certificate. Retrying with the certificate list included in the add-on.")
                continue
        if attempt < attempts:
            pause(min(2 * attempt, 6))
    raise last


def install_models(root, cancelled, announce):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(str(root)).free
    log_line(root, "Setup started. Free disk space: %d MB" % (free // 1048576))
    if free < 900 * 1048576:
        raise SetupError("Not enough free disk space. About 900 MB is needed on the drive that holds the NVDA settings folder; "
                         "only %d MB is free." % (free // 1048576))
    # Verified downloads are kept in staging between runs, so a retry does not repeat finished files.
    staging = root / "staging"
    staging.mkdir(exist_ok=True)
    folders = [downloads_folder()]
    # Extraction happens on the same disk so each completed model directory can be renamed atomically.
    with tempfile.TemporaryDirectory(prefix="model-setup-", dir=str(root)) as work:
        work = Path(work)
        for index, (url, size, digest, name) in enumerate(FILES):
            announced = [-1]
            def progress(count, total):
                percent = min(100, count * 100 // total)
                step = percent // 10
                if step != announced[0]:
                    announced[0] = step
                    announce("File %d of 5, %d percent" % (index + 1, step * 10))
            host = urlparse(url).netloc
            target = staging / name
            if target.exists() and target.stat().st_size == size and file_hash(target) == digest:
                log_line(root, "File %d of 5 already verified in staging" % (index + 1))
                continue
            local = find_local_copy(url.rsplit("/", 1)[1], size, digest, folders) if name == "english.tar.bz2" else None
            if local:
                announce("File %d of 5 found in your Downloads folder and verified. Using it." % (index + 1))
                log_line(root, "File %d of 5 taken from verified local copy %s" % (index + 1, local))
                shutil.copyfile(str(local), str(target))
                continue
            announce("Downloading file %d of 5" % (index + 1))
            log_line(root, "File %d of 5 from %s" % (index + 1, host))
            try:
                download(url, target, size, digest, cancelled, progress, note=lambda t: (log_line(root, t), announce(t)))
            except InterruptedError:
                raise
            except Exception as exc:
                plain, detail = describe_error(exc)
                if is_certificate_error(exc):
                    plain += (" The certificate list included in the add-on also could not verify it. "
                              "Files already downloaded are kept. You can save the English file from the link into your Downloads folder "
                              "and press U again: the add-on checks its size and SHA256 before using it. "
                              "The link is: " + url)
                log_line(root, "File %d of 5 failed: %s | %s" % (index + 1, plain, detail))
                raise SetupError("File %d of 5 (%s) could not be downloaded. %s Technical detail: %s" % (index + 1, host, plain, detail))
        hi, en, runtime = work/"hi", work/"en", work/"runtime"
        hi.mkdir(); en.mkdir(); runtime.mkdir()
        required = {"onnxruntime.dll", "sherpa-onnx-c-api.dll", "sherpa-onnx-cxx-api.dll", "sherpa-onnx-offline.exe"}
        found_runtime = set()
        for archive_name in ("core.whl", "bin.whl"):
            with zipfile.ZipFile(staging/archive_name) as archive:
                for member in archive.infolist():
                    name = Path(member.filename).name
                    if ".data/data/Scripts/" in member.filename and name in required:
                        if name in found_runtime:
                            raise ValueError("Duplicate runtime entry")
                        (runtime/name).write_bytes(archive.read(member))
                        found_runtime.add(name)
        if found_runtime != required:
            raise ValueError("Runtime package is missing required files")
        shutil.copyfile(str(staging/"hindi.onnx"), str(hi/"model.onnx"))
        shutil.copyfile(str(staging/"hindi-tokens.txt"), str(hi/"tokens.txt"))
        found = set()
        with tarfile.open(staging/"english.tar.bz2", "r:bz2") as archive:
            for member in archive:
                name = Path(member.name).name
                if member.isfile() and name in ("model.int8.onnx", "tokens.txt"):
                    if name in found:
                        raise ValueError("Duplicate model archive entry")
                    expected = 131652171 if name == "model.int8.onnx" else 9953
                    if member.size != expected:
                        raise ValueError("Unexpected archive entry size")
                    destination = en/("model.onnx" if name == "model.int8.onnx" else "tokens.txt")
                    with archive.extractfile(member) as source, open(destination,"wb") as target:
                        shutil.copyfileobj(source,target)
                    found.add(name)
        if len(found) != 2:
            raise ValueError("English archive is missing required files")
        checks = [(hi/"model.onnx", FILES[2][2]), (hi/"tokens.txt", FILES[3][2]),
                  (en/"model.onnx", "9177a9146cf32ee0cc8152276ef95116f312018d316be37ccf57f7efea81fc1a"),
                  (en/"tokens.txt", "450e56bd2f036fe5b6aa821865838cc5aa9d8b0106134ce9a9ba0664abe6cd10")]
        for path, digest in checks:
            if cancelled.is_set():
                raise InterruptedError("Model setup cancelled")
            if file_hash(path) != digest:
                raise ValueError("Extracted model verification failed")
        for language in ("hi", "en", "runtime"):
            target = root/language
            backup = root/(language+".previous")
            if backup.exists():shutil.rmtree(backup)
            if target.exists():target.rename(backup)
            try:
                (work/language).rename(target)
            except Exception:
                if backup.exists():backup.rename(target)
                raise
            if backup.exists():shutil.rmtree(backup)
        shutil.rmtree(staging, ignore_errors=True)
        announce("Hindi and English models verified and installed. You can disconnect the internet.")
