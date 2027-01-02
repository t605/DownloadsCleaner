"""Reads the file itself when its name does not say what is inside: for a video the text on its pictures
(OCR) and the words spoken in it, for a scanned PDF the picture of its first pages. Everything runs on
this computer. What it finds is a suggestion: the person decides."""
import json
import os
import re
from dataclasses import asdict, dataclass

from . import cancel, meta, models, names
from .i18n import tr
from .paths import data_dir

WEBINAR = re.compile(r"(?i)webinar|вебинар|vebinar|zoom|recording|запись|meeting|gmt\d")
PICTURE_SECONDS = (3, 20, 60, 180)
PICTURE_PLACES = (0.25, 0.5)
LISTEN = 60             # seconds of speech at the start, and at the end if needed
VOWEL = re.compile(r"(?i)[аеёиоуыэюяaeiouy]")
SMALLEST_TITLE = 0.035  # of the picture's height: smaller text is not a title
SMALL_TITLE = 0.018     # a second look, when nothing that large is there
TITLE_LIMIT = 80
MORE_PLACES = (0.2, 0.45, 0.7)  # more places to listen to, when no title was said
READ_RULES = "2"        # files read by older rules are read again
# what every webinar says, whatever it is about
CHATTER = ("добрый вечер утро здравствуйте привет слышно видно напишите пишите чатик ребята друзья будем смотрите "
           "понимаете вопросы вебинар значит спасибо сейчас сегодня пожалуйста минуту запись эфир").split()

NOISE = re.compile(r"(?i)https?:|www\.|@|\.(?:com|ru|us|org)\b|\bzoom\b|участник|чат\b|демонстрац|"
                   r"идет запись|идёт запись|recording|participants|you are|share screen|включить|выключить")
SPEAKER = re.compile(r"(?i)^(?:спикер|автор|ведущ\w+|лектор|преподаватель|тренер|эксперт|speaker|host)\b\s*[:\-—–]?\s*")
NAME_IN_SPEECH = re.compile(r"(?i:меня зовут|с вами(?: сегодня)?|сегодня для вас)\s*[,:—-]?\s*(?:я\s*,?\s*)?"
                            r"([А-ЯЁ][а-яё]+)(?:\s+([А-ЯЁ][а-яё]+))?")
END = r"([^.!?…]{8,120})"
TOPICS = (
    re.compile(r"(?i)\bтем[ауой]+ (?:нашего |нашей |сегодняшнего |сегодняшней |этого |этой )?"
               r"(?:вебинара|занятия|лекции|встречи|урока|эфира|разговора)?(?: сегодня)?\s*[:,—–-]?\s*(?:это\s+)?" + END),
    re.compile(r"(?i)\b(?:вебинар|занятие|лекция|урок|эфир|встреча)(?: у нас)?(?: сегодня)? "
               r"(?:на тему|посвящ[её]н\w*|называется)\s*[:,—–-]?\s*" + END),
    re.compile(r"(?i)\bсегодня (?:мы )?(?:с вами )?(?:будем )?(?:поговорим|говорить|разбер[её]м|разбираем)\s+"
               r"((?:о|об|про)\s+[^.!?…]{6,110})"),
)


@dataclass
class Line:
    text: str
    height: float       # part of the picture's height
    top: float          # part of the picture's height
    confidence: float
    picture: int


@dataclass
class Found:
    title: str = ""
    author: str = ""
    source: str = ""    # "screen", "page", "speech" or "words"
    heard: str = ""     # what was read, so that the person can name the file from it


def wants_reading(item) -> bool:
    return item.kind in ("video", "pdf") and not item.gone and item.needs_reading


# ---------------- making sense of what was read

def _is_text(text: str) -> bool:
    """Real words, not the odd letters that recognition finds in the grain of a picture."""
    letters = sum(c.isalpha() for c in text)
    if letters < 5 or letters < len(text.replace(" ", "")) * 0.6 or NOISE.search(text):
        return False
    words = [w.strip(" .,;:!?()|«»\"'-—–") for w in text.split()]
    words = [w for w in words if w]
    real = [w for w in words if len(w) >= 3 and VOWEL.search(w)]
    return bool(real) and len(real) + sum(len(w) < 3 for w in words) >= len(words) * 0.7 \
        and sum(map(len, real)) >= letters * 0.6


def person_in(text: str) -> str:
    """"Имя Фамилия" when the line is a person's name, with or without "Спикер:" before it."""
    labelled = bool(SPEAKER.match(text))
    words = SPEAKER.sub("", text).strip(" .,;:|«»\"").split()
    if not (2 <= len(words) <= 3 or labelled and len(words) == 1):
        return ""
    if not all(names.WORD.match(w) or names.INITIAL.match(w) for w in words):
        return ""
    if len({bool(re.search("[а-яё]", w, re.I)) for w in words if not names.INITIAL.match(w)}) > 1:
        return ""  # half Russian, half Latin letters: recognition noise, not a name
    if any(names.norm(w) in names.NOT_NAMES for w in words):
        return ""
    known_first = any(names.norm(w) in names.FIRST_NAMES for w in words)
    return " ".join(words) if labelled or known_first else ""


def tidy(title: str) -> str:
    title = " ".join(title.split()).strip(" .,;:-—–|«»\"")
    if len(title) > TITLE_LIMIT:
        title = title[:TITLE_LIMIT].rsplit(" ", 1)[0].strip(" ,;:-—–")
    if title.isupper():
        title = title.capitalize()
    return title[:1].upper() + title[1:]


def from_screen(lines, known: dict, smallest=SMALLEST_TITLE):
    """(title, author) from the text on the pictures: the largest words are the title."""
    lines = [l for l in lines if l.confidence >= 55]
    author = names.find_known(" . ".join(l.text for l in lines), known)
    if not author:
        author = next((found for l in lines for found in [person_in(l.text)] if found), "")
    blocks = []
    for picture in sorted({l.picture for l in lines}):
        usable = [l for l in lines if l.picture == picture and _is_text(l.text) and not person_in(l.text)]
        if not usable:
            continue
        largest = max(usable, key=lambda l: l.height)
        if largest.height < smallest:
            continue
        block = [largest]
        for line in sorted(usable, key=lambda l: abs(l.top - largest.top)):
            close = any(abs(line.top - other.top) < 2.2 * largest.height for other in block)
            if line is not largest and line.height >= 0.7 * largest.height and close:
                block.append(line)
        block.sort(key=lambda l: l.top)
        while block[-1].text.split()[-1].lower() in names.DANGLING:  # the sentence goes on below
            below = [l for l in usable if l not in block and 0 < l.top - block[-1].top < 3 * largest.height]
            if not below:
                break
            block.append(min(below, key=lambda l: l.top))
        title = tidy(names.trim_dangling(" ".join(l.text for l in block)))
        if len(title.split()) >= 2 or len(title) >= 10:
            blocks.append((title, largest.height))
    if not blocks:
        return "", author
    seen = [names.norm(t) for t, _ in blocks]
    title = max(blocks, key=lambda b: b[1] * (1 + 0.5 * (seen.count(names.norm(b[0])) - 1)))[0]
    return title, author


def from_speech(text: str, known: dict):
    """(title, author) from the spoken words: "тема вебинара ...", "меня зовут ..."."""
    author = names.find_known(text, known)
    if not author:
        for match in NAME_IN_SPEECH.finditer(text):
            first, last = match.group(1), match.group(2)
            if names.norm(first) in names.FIRST_NAMES:
                author = f"{first} {last}" if last and names.norm(last) not in names.NOT_NAMES else ""
                break
    for pattern in TOPICS:
        match = pattern.search(text)
        if match:
            return tidy(match.group(1)), author
    return "", author


def frequent_words(text: str) -> str:
    """The topic in a few words: what is said again and again and is rare in everyday Russian."""
    from .translit import _zipf
    seen = {}
    for word in re.findall(r"[а-яё]{5,}", text.lower()):
        seen.setdefault(word[:5], []).append(word)  # the same word in its different endings
    rated = []
    for words in seen.values():
        best = max(sorted(set(words)), key=lambda w: (_zipf(w), -len(w)))
        common = _zipf(best)
        if len(words) >= 3 and 1.5 < common < 5.25 and words[0][:5] not in {w[:5] for w in CHATTER}:
            rated.append((len(words) * (6 - common), best))
    chosen = [word for _, word in sorted(rated, key=lambda r: (-r[0], r[1]))[:3]]
    return ", ".join(chosen).capitalize() if len(chosen) >= 2 else ""


def read(path, duration: float, reader, known: dict) -> Found:
    """The pictures first; speech when they give no title, or no author. A scanned PDF has only pictures."""
    pdf = os.path.splitext(str(path))[1].lower() in names.PDF_EXT
    lines = reader.pages(path) if pdf else reader.screen(path, duration)
    title, author = from_screen(lines, known)
    if not title:
        title, second = from_screen(lines, known, SMALL_TITLE)
        author = author or second
    heard = []
    shown = " · ".join(dict.fromkeys(l.text for l in lines if l.confidence >= 55 and _is_text(l.text)))
    if shown:
        heard.append(tr("На экране: {text}", text=shown[:200]))
    source = ("page" if pdf else "screen") if title else ""
    if not pdf and (not title or not author):
        said = []  # everything that was listened to

        def listen(start: float):
            cancel.check()
            text = reader.speech(path, start, LISTEN)
            if text:
                said.append(text)
                heard.append(tr("Речь: {text}", text=text[:300]))
            return from_speech(text, known)

        for start in [0.0] + ([duration - LISTEN] if duration > 2 * LISTEN else []):
            spoken, speaker = listen(start)
            author = author or speaker
            if not title and spoken:
                title, source = spoken, "speech"
            if title:
                break  # the end of the recording is only listened to when there is still no title
        if not title:  # nobody announced the topic: listen in more places, then take what is talked about
            for place in MORE_PLACES:
                if LISTEN < duration * place < duration - 2 * LISTEN:
                    spoken, speaker = listen(duration * place)
                    author = author or speaker
                    if spoken:
                        title, source = spoken, "speech"
                        break
        if not title:
            title = frequent_words(" ".join(said))
            source = "words" if title else ""
    return Found(title, author, source, "\n".join(heard))


# ---------------- applying a suggestion to the table

def proposal(item, found: Found, taken) -> str:
    """The new file name. taken(name) says that another file has or wants it."""
    author = item.author  # what the file name itself says wins over what was read
    if not author and found.author and names.plausible_typed(found.author):
        author = found.author
    title = found.title
    if author:
        title = tidy(re.sub(rf"(?i)(?<!\w){re.escape(author)}(?!\w)", "", title)) or found.title
    name = names.build_name(item.kind, author, title, item.path.suffix)
    date = re.search(r"\d{4}[.\-]\d\d[.\-]\d\d|\d\d\.\d\d(?:\.\d{4})?", item.path.stem)
    if date and taken(name):
        name = names.build_name(item.kind, author, f"{title} ({date.group(0)})", item.path.suffix)
    return names.keep_number(item.path.stem, name)


def apply(item, found: Found, taken):
    item.heard, item.seen = found.heard, True
    if not found.title:
        item.note, item.guess = tr("в файле название не найдено"), True
        return
    item.proposed = proposal(item, found, taken)
    item.author = names.parse_final(item.proposed, item.kind, {})
    item.guess, item.unclear = True, False
    item.note = {"screen": tr("из видео (текст на экране), проверьте"), "speech": tr("из видео (речь), проверьте"),
                 "words": tr("из часто звучащих в видео слов, проверьте"),
                 "page": tr("с картинки первой страницы, проверьте")}[found.source]


# ---------------- what was already read stays read

def _key(item) -> str:
    return f"{READ_RULES}|{os.path.normcase(str(item.path))}|{item.size}|{int(item.mtime)}"


def _cache_file():
    return data_dir() / "video.json"


def cached() -> dict:
    try:
        return json.loads(_cache_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def recall(cache: dict, item):
    entry = cache.get(_key(item))
    try:
        return Found(**entry) if entry else None
    except TypeError:
        return None


def keep(item, found: Found):
    cache = cached()
    cache[_key(item)] = asdict(found)
    path = _cache_file()
    temporary = path.with_suffix(".new")
    temporary.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, path)


# ---------------- the engines

class Reader:
    """Tesseract for the pictures and faster-whisper for the speech, loaded when first needed."""

    def __init__(self):
        self.ocr = self.whisper = None

    def needs_download(self) -> bool:
        return bool(models.wanted())

    def download(self, progress=None):
        models.download(progress)

    def pages(self, path):
        """The text seen on the first pages of a PDF."""
        return self._recognise(page_pictures(path))

    def screen(self, path, duration: float):
        return self._recognise(pictures(path, duration))

    def _recognise(self, shown):
        import tesserocr
        if self.ocr is None:
            self.ocr = tesserocr.PyTessBaseAPI(path=str(models.ocr_folder()) + os.sep, lang="rus+eng",
                                               psm=tesserocr.PSM.SPARSE_TEXT)
        lines = []
        for number, picture in enumerate(shown):
            cancel.check()
            data, width, height, stride = picture
            self.ocr.SetImageBytes(data, width, height, 1, stride)
            self.ocr.Recognize()
            level = tesserocr.RIL.TEXTLINE
            for found in tesserocr.iterate_level(self.ocr.GetIterator(), level):
                try:
                    text = " ".join((found.GetUTF8Text(level) or "").split())
                    box = found.BoundingBox(level)
                except RuntimeError:  # a picture without any text
                    continue
                if text and box:
                    lines.append(Line(text, (box[3] - box[1]) / height, box[1] / height,
                                      found.Confidence(level), number))
        return lines

    def speech(self, path, start: float, seconds: float) -> str:
        sound = audio(path, start, seconds)
        if sound is None:
            return ""
        if self.whisper is None:
            os.environ["HF_HUB_OFFLINE"] = "1"  # the model is a local folder: never look for it online
            from faster_whisper import WhisperModel
            self.whisper = WhisperModel(str(models.speech_folder()), device="cpu", compute_type="int8")
        segments, _ = self.whisper.transcribe(sound, beam_size=2, condition_on_previous_text=False)
        said = []
        for segment in segments:
            cancel.check()
            said.append(segment.text.strip())
        return " ".join(said).strip()


def page_pictures(path, count=2):
    """The first pages of a PDF as grey pictures, like pictures() gives them for a video."""
    import pypdfium2
    document = pypdfium2.PdfDocument(str(path))
    try:
        for number in range(min(count, len(document))):
            cancel.check()
            page = document[number]
            width, height = page.get_size()
            bitmap = page.render(scale=min(6.0, 1800 / max(width, height, 1)), grayscale=True)
            yield bytes(bitmap.buffer), bitmap.width, bitmap.height, bitmap.stride
    finally:
        document.close()


def pictures(path, duration: float):
    """A few grey pictures from the video: (bytes, width, height, bytes per line)."""
    moments = [t for t in PICTURE_SECONDS if t < duration] + [duration * place for place in PICTURE_PLACES]
    with meta.open_media(path) as container:
        if not container.streams.video:
            return
        stream = container.streams.video[0]
        start = float(stream.start_time * stream.time_base) if stream.start_time else 0.0
        for moment in sorted(set(round(m, 1) for m in moments)) or [0.0]:
            cancel.check()
            try:
                container.seek(int((start + moment) / stream.time_base), stream=stream)
                frame = next(container.decode(stream))
            except (StopIteration, OSError, ValueError):
                continue
            scale = min(2.0, max(1.0, 1440 / frame.width))  # small letters are read better when larger
            width, height = int(frame.width * scale) // 2 * 2, int(frame.height * scale) // 2 * 2
            grey = frame.reformat(width=width, height=height, format="gray")
            yield bytes(grey.planes[0]), width, height, grey.planes[0].line_size


def audio(path, start: float, seconds: float):
    """The sound from start on, as 16 kHz mono samples; None when there is no sound."""
    import av
    import numpy
    wanted = int(seconds * 16000)
    with meta.open_media(path) as container:
        if not container.streams.audio:
            return None
        stream = container.streams.audio[0]
        if start > 0:
            container.seek(int(start * av.time_base))
        resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
        blocks, have = [], 0
        for frame in container.decode(stream):
            cancel.check()
            for piece in resampler.resample(frame):
                block = piece.to_ndarray().reshape(-1)
                blocks.append(block)
                have += len(block)
            if have >= wanted:
                break
    return numpy.concatenate(blocks)[:wanted].astype("float32") if blocks else None
