"""The two recognition models. They are downloaded once, on the first use, and then stay on this
computer. Nothing about the person's files is ever sent anywhere."""
import hashlib
import os
import urllib.request
from pathlib import Path

from . import cancel
from .i18n import tr
from .paths import data_dir

# text on pictures (Tesseract), Russian and English: official files, checked by their fingerprint
OCR_URL = "https://github.com/tesseract-ocr/tessdata_fast/raw/4.1.0/"
OCR_FILES = {
    "rus.traineddata": "e16e5e036cce1d9ec2b00063cf8b54472625b9e14d893a169e2b0dedeb4df225",
    "eng.traineddata": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
}
# speech (Whisper, converted for faster-whisper)
SPEECH_URL = "https://huggingface.co/Systran/faster-whisper-{size}/resolve/main/"
SPEECH_FILES = ("config.json", "tokenizer.json", "vocabulary.txt", "model.bin")


def speech_size() -> str:
    return os.environ.get("DOWNLOADS_CLEANER_SPEECH_MODEL") or "small"


def folder() -> Path:
    return Path(os.environ.get("DOWNLOADS_CLEANER_MODELS") or data_dir() / "models")


def ocr_folder() -> Path:
    return folder() / "tessdata"


def speech_folder() -> Path:
    return folder() / f"whisper-{speech_size()}"


def wanted(speech=True):
    """(address, file, fingerprint or None) for everything that is not here yet."""
    files = [(OCR_URL + name, ocr_folder() / name, sha) for name, sha in OCR_FILES.items()]
    if speech:
        address = SPEECH_URL.format(size=speech_size())
        files += [(address + name, speech_folder() / name, None) for name in SPEECH_FILES]
    return [entry for entry in files if not entry[1].is_file()]


def fetch(address: str, path: Path, fingerprint=None, progress=None):
    """Downloads one file. It gets its real name only when it is whole and correct."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    digest, done = hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(address, timeout=60) as answer, open(part, "wb") as stream:
            total = int(answer.headers.get("Content-Length") or 0)
            for block in iter(lambda: answer.read(1 << 18), b""):
                cancel.check()
                stream.write(block)
                digest.update(block)
                done += len(block)
                if progress:
                    progress(done, total)
        if total and done != total or fingerprint and digest.hexdigest() != fingerprint:
            raise OSError(tr("скачанный файл не совпал с ожидаемым: {name}", name=path.name))
        os.replace(part, path)
    finally:
        if part.is_file():
            part.unlink()


def download(progress=None, speech=True):
    for address, path, fingerprint in wanted(speech):
        shown = [-1]

        def step(done, total, name=path.name):
            part = done * 1000 // total if total else 0
            if progress and part != shown[0]:
                shown[0] = part
                progress(tr("Скачиваю: {name}", name=name), part, 1000)

        fetch(address, path, fingerprint, step)
