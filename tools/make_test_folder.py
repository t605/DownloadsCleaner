"""Makes a made-up downloads folder to try the program on, without touching real files.

    python tools/make_test_folder.py <empty folder>
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import samples  # noqa: E402


def make(root: Path):
    downloads, disk = root / "Downloads", root / "OnKey"
    downloads.mkdir(parents=True)
    disk.mkdir()
    for folder in ("Луганский", "Маматов - Курс массажа", "Маматов - Курс дыхания", "Сусак"):
        (downloads / folder).mkdir()
    samples.video(downloads / "Маматов - Курс массажа" / "урок 1.mp4", shade=10)
    samples.video(downloads / "Маматов - Курс дыхания" / "урок 1.mp4", shade=20)
    # one video, two qualities
    samples.video(downloads / "Луганский. Спина 360p.mp4", seconds=3, shade=30, voice=3)
    samples.video(downloads / "Луганский. Спина 720p.mp4", seconds=3, width=640, height=480, shade=30, voice=3)
    # the smaller one is silent: both stay
    samples.video(downloads / "Шея 360p.mp4", seconds=4, shade=40, audio=False)
    samples.video(downloads / "Шея 720p.mp4", seconds=4, width=640, height=480, shade=40)
    # byte-identical copy, and the same picture and sound under another label
    samples.video(downloads / "Картавенко. Плечи.mp4", seconds=5, shade=50)
    shutil.copy2(downloads / "Картавенко. Плечи.mp4", downloads / "Картавенко. Плечи (1).mp4")
    samples.video(downloads / "Арсенян. Колено.mp4", seconds=6, shade=70)
    samples.video(downloads / "Арсенян колено запись.mp4", seconds=6, shade=70, title="другая метка")
    samples.video(downloads / "a81f3c9e0b7d4456.mp4", seconds=7, shade=80)
    samples.video(downloads / "Маматов. Стопы.mp4", seconds=8, shade=90)
    samples.pdf(downloads / "download (3).pdf", author="Иван Петров", title="Анатомия движения", text="page one")
    samples.pdf(downloads / "Чек-лист утро.pdf", text="page two")
    samples.pdf(downloads / "Здоровая спина - Сергей Ли.pdf", text="page three")
    samples.video(downloads / "_0123456789abcdef0123456789abcdef_Intro_MP4_1080.mp4", seconds=1)
    (downloads / "setup.exe").write_bytes(b"MZ")
    (downloads / "desktop.ini").write_text("[x]")
    (downloads / "movie.mp4.crdownload").write_bytes(b"part")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    make(Path(sys.argv[1]))
