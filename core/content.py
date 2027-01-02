"""Reads the file itself when its name does not say what is inside: for a video the text on its pictures
(OCR) and the words spoken in it, for a scanned PDF the picture of its first pages. Everything runs on
this computer. What it finds is a suggestion: the person decides."""
import json
import os
import re
from pathlib import Path
from dataclasses import asdict, dataclass, replace

from . import cancel, expand, meta, models, names
from .i18n import tr
from .paths import data_dir

WEBINAR = re.compile(r"(?i)webinar|вебинар|vebinar|zoom|recording|запись|meeting|gmt\d")
PICTURE_SECONDS = (3, 20, 60, 180)
PICTURE_PLACES = (0.25, 0.5)
# looked at only when the first pictures give no sure title: a recording can begin with minutes of waiting screen
LATER_SECONDS = (90, 300, 450, 600, 900, 1500)
LATER_PLACES = (0.1, 0.15, 0.35, 0.65)
EARLY_SPEECH = (180, 480)       # the topic is usually announced in the first minutes
LISTEN = 60             # seconds of speech at the start, and at the end if needed
VOWEL = re.compile(r"(?i)[аеёиоуыэюяaeiouy]")
SMALLEST_TITLE = 0.035  # of the picture's height: smaller text is not a title
SMALL_TITLE = 0.018     # a second look, when nothing that large is there
TITLE_LIMIT = 80
MORE_PLACES = (0.2, 0.45, 0.7)  # more places to listen to, when no title was said
READ_RULES = "3"        # files read by older rules are read again
# what every webinar says, whatever it is about
CHATTER = ("добрый вечер утро здравствуйте привет слышно видно напишите пишите чатик ребята друзья будем смотрите "
           "понимаете вопросы вебинар значит спасибо сейчас сегодня пожалуйста минуту запись эфир "
           "трансляция начнется бонус подарок ссылка скидка оплата участие тариф").split()

# a waiting screen, an advert or a housekeeping slide is never the title of a recording
NOT_A_TITLE = re.compile(
    r"(?i)(?:трансляц\w+|вебинар|эфир|занятие|встреча) (?:уже |совсем )?(?:скоро|вот[- ]вот)|скоро начн|"
    r"(?:трансляция|вебинар|эфир|занятие|встреча) (?:скоро )?начн[её]тся|мы (?:скоро )?начн[её]м|до начала|"
    r"ожидайте|подождите|тех\w* перерыв|starting soon|will begin|be right back|"
    r"вы (?:\w+ )?(?:узнаете|пойм[её]те|получите|научитесь|сможете)|узнаете и пойм|\bузнайте|\bполучите\b|"
    r"записывайтесь|регистрир|по ссылке|\bжмите|переходите|подписывайтесь|успейте|только сегодня|\bскидк|"
    r"\bтариф|стоимост|\bоплат|\bруб(?:\.|л)|₽|\bбонус|\bподар(?:ок|ки) (?:для|всем|участник)|"
    r"спасибо за|как меня (?:слышно|видно)|слышно и видно|проверка звука|напишите (?:в чат|плюс)|поставьте плюс|"
    r"осталось (?:всего )?\d+ мест|\bмест из \d|свободных мест|количество мест|спешите|\bакци[яи]\b|доступ открыт|"
    r"субтитр|продолжение следует")
HEADING = re.compile(  # a slide that only names a part of the talk
    r"(?i)^(?:перерыв|содержание|отзывы|обо мне|о спикере|домашнее задание|вопросы и ответы|ваши вопросы|"
    r"для кого\b.*|программа (?:вебинара|курса)|план (?:вебинара|занятия)|что вас жд[её]т|наши контакты)[\s:?!.]*$")
# a text ending with one of these was cut in the middle of the sentence
CUT = set("чтобы что который которая которое которые которых которому которым если когда где куда потому чем я мы "
          "вы ваш ваша ваше ваши мой моя мое моё мои наш наша перед через между про".split())
PARAGRAPH = 110         # a text on the screen longer than this is not a title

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


def unjunk(text: str) -> str:
    """The text without the signs and stray letters that recognition makes out of pictures."""
    text = re.sub(r"(?<!\d)(?<!\d )%|№(?!\s*\d)", " ", text)
    text = re.sub(r"[^\w\s.,:;!?…'\"«»“”()\-—–+%№/&]|_", " ", text)
    words = text.split()

    def stray(word):
        core = word.strip(".,:;!?…'\"«»“”()-—–+/&")
        return not core or len(core) == 1 and core.isalpha() and core.islower() and core not in "вискоуая"

    while words and stray(words[0]):
        words.pop(0)
    while words and stray(words[-1]):
        words.pop()
    return " ".join(words)


def title_from(text: str, video=True, spoken=False) -> str:
    """The text as a title; '' when it is none: a waiting screen, an advert, a sentence cut in the middle."""
    text = unjunk(text)
    if not text or video and (NOT_A_TITLE.search(text) or HEADING.match(text)) or text.endswith(","):
        return ""
    if not spoken and len(text) > PARAGRAPH:
        return ""

    def last(words):
        return words[-1].strip(".,:;!?…'\"«»“”()-—–").lower() if words else ""

    if last(text.split()) in CUT:
        return ""
    words = tidy(names.trim_dangling(text)).split()
    while last(words) in CUT | names.DANGLING:  # shortened to fit: end on a whole thought
        words.pop()
    title = " ".join(words).rstrip(" ,;:-—–")
    return title if any(len(w) >= 3 and VOWEL.search(w) for w in words) else ""


def from_screen(lines, known: dict, smallest=SMALLEST_TITLE, video=True):
    """(title, author) from the text on the pictures: the largest words are the title."""
    return _screen(lines, known, smallest, video)[:2]


def _screen(lines, known: dict, smallest, video):
    """(title, author, sure): sure when the speaker stands on the same picture as the title."""
    lines = [l for l in lines if l.confidence >= 55]
    author = names.find_known(" . ".join(l.text for l in lines), known)
    if not author:
        author = next((found for l in lines for found in [person_in(l.text)] if found), "")
    speakers = {}  # picture -> the person named on it
    for line in lines:
        person = names.find_known(line.text, known) or person_in(line.text)
        if person:
            speakers.setdefault(line.picture, person)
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
        while block[-1].text.split()[-1].lower() in names.DANGLING | CUT or block[-1].text.endswith(","):
            below = [l for l in usable if l not in block and 0 < l.top - block[-1].top < 3 * largest.height]
            if not below:
                break
            block.append(min(below, key=lambda l: l.top))
        title = title_from(" ".join(l.text for l in block), video)
        if len(title.split()) >= 2 or len(title) >= 10:
            blocks.append((title, largest.height, picture))
    if not blocks:
        return "", author, False
    seen = [names.norm(b[0]) for b in blocks]

    def weight(block):
        return block[1] * (1 + 0.5 * (seen.count(names.norm(block[0])) - 1)) * (1.5 if block[2] in speakers else 1)

    title, _, picture = max(blocks, key=weight)
    return title, speakers.get(picture, author), picture in speakers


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
        for match in pattern.finditer(text):
            title = title_from(match.group(1), spoken=True)
            if title:
                return title, author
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
    lines = list(reader.pages(path) if pdf else reader.screen(path, duration))

    def seen_on_pictures():
        title, author, sure = _screen(lines, known, SMALLEST_TITLE, not pdf)
        if not title:
            title, second, sure = _screen(lines, known, SMALL_TITLE, not pdf)
            author = author or second
        return title, author, sure

    title, author, sure = seen_on_pictures()
    if not pdf and not sure:
        lines += [replace(l, picture=l.picture + 1000) for l in reader.screen(path, duration, more=True)]
        title, author, sure = seen_on_pictures()
    heard = []
    shown = " · ".join(dict.fromkeys(l.text for l in lines if l.confidence >= 55 and _is_text(l.text)))
    if shown:
        heard.append(tr("На экране: {text}", text=shown[:200]))
    source = ("page" if pdf else "screen") if title else ""
    if not pdf and (not sure or not author):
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
            # what the speaker announces says more than a slide that does not name anybody
            if spoken and (not title or not sure and start == 0):
                title, source = spoken, "speech"
            if title:
                break  # the end of the recording is only listened to when there is still no title
        if not title:  # nobody announced the topic: listen in more places, then take what is talked about
            done = [0.0]
            for start in EARLY_SPEECH + tuple(duration * place for place in MORE_PLACES):
                if LISTEN < start < duration - 2 * LISTEN and all(abs(start - other) >= LISTEN for other in done):
                    done.append(start)
                    spoken, speaker = listen(start)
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


def _written_author(item) -> str:
    """The author that the new name shows; a title before a full stop is not one."""
    author = names.parse_final(item.proposed, item.kind, {})
    return author if author and names.plausible_typed(author) else item.author


def apply(item, found: Found, taken):
    item.heard, item.seen = found.heard, True
    if "short" in item.cache and expand.after_reading(item, found):
        item.author = _written_author(item)
        return
    if expand.meaningful(Path(item.proposed).stem, item.author):
        if item.note in ("", tr("ещё не прочитано"), tr("автор не найден")):
            item.note = tr("название уже есть в имени, из файла не заменяется")
        return
    if not found.title:
        item.note, item.guess = tr("в файле название не найдено"), True
        return
    item.proposed = proposal(item, found, taken)
    if "short" in item.cache:
        expand.keep_day(item)
    item.author = _written_author(item)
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

SPOKEN = ("ru", "he", "en")


def made_up(segment) -> bool:
    """Words the recogniser invents from music or noise: it is unsure of them itself, or repeats itself."""
    return segment.avg_logprob < -1.2 or segment.compression_ratio > 2.4 \
        or segment.no_speech_prob > 0.6 and segment.avg_logprob < -0.7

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

    def screen(self, path, duration: float, more=False):
        return self._recognise(pictures(path, duration, more))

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
        segments, info = self.whisper.transcribe(sound, beam_size=2, condition_on_previous_text=False)
        if info.language not in SPOKEN:  # waiting music "heard" as Welsh: the lessons are Russian
            segments, _ = self.whisper.transcribe(sound, beam_size=2, condition_on_previous_text=False,
                                                  language=SPOKEN[0])
        said = []
        for segment in segments:
            cancel.check()
            if made_up(segment):
                continue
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


def moments_of(duration: float, more=False):
    """When to look: the first pictures, or (more) the further ones that were not looked at yet."""
    first = {round(t, 1) for t in PICTURE_SECONDS if t < duration} | {round(duration * p, 1) for p in PICTURE_PLACES}
    if not more:
        return sorted(first) or [0.0]
    later = {round(t, 1) for t in LATER_SECONDS if t < duration} | {round(duration * p, 1) for p in LATER_PLACES}
    return sorted(later - first)


def pictures(path, duration: float, more=False):
    """A few grey pictures from the video: (bytes, width, height, bytes per line)."""
    moments = moments_of(duration, more)
    with meta.open_media(path) as container:
        if not container.streams.video:
            return
        stream = container.streams.video[0]
        start = float(stream.start_time * stream.time_base) if stream.start_time else 0.0
        for moment in moments:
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
