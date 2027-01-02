"""Names: what is safe for Windows, who the author is, how a file should be called."""
import html
import re
from pathlib import Path

VIDEO_EXT = {".mp4", ".mkv", ".webm", ".avi", ".mov", ".m4v", ".wmv", ".flv", ".ts", ".mpg", ".mpeg", ".3gp"}
PDF_EXT = {".pdf"}
MAX_STEM = 150

# invisible marks that change the direction of text: never part of a file name
INVISIBLE = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
ADJECTIVE_END = re.compile(r"(ский|ская|цкий|цкая|ина|ный|ной|ная|ое|ые)$", re.I)

RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}

# Words that are never part of a person's name.
NOT_NAMES = set("""
урок уроки день дни часть лекция лекции тема темы курс курсы глава модуль вебинар запись занятие практика
практикум мастер класс мастер-класс тест чек лист чек-лист книга книги гайд инструкция введение введения итоги
бонус медитация йога массаж рецепты методичка конспект презентация пособие учебник сборник руководство дневник
план программа марафон интенсив семинар тренинг эфир интервью подкаст обзор разбор ответы вопросы приложение
video vid img screen recording lesson part day chapter module lecture course webinar intro introduction book guide
the how and for with final copy new document scan file download
основа основы середина корзина картина половина причина витамин витамины подарок молоко магазин легко
питание дыхание здоровая спина шея растяжка гимнастика зарядка упражнения комплекс знак кулак
английский французский немецкий испанский русский иврит язык медицина женщина мужчина физкультура анатомия
психология математика физика химия биология история география литература экономика программирование
утро вечер утренняя вечерняя начинающих
""".split())

FIRST_NAMES = set("""
александр алексей анастасия анатолий андрей анна антон арина аркадий артем артём борис вадим валентин валентина
валерий валерия василий вера вероника виктор виктория виталий владимир владислав вячеслав галина геннадий георгий
григорий даниил дарья денис диана дмитрий евгений евгения екатерина елена елизавета жанна зинаида иван игорь илья
инна ирина карина кирилл константин кристина ксения лариса лев леонид лидия лилия любовь людмила максим маргарита
марина мария марк михаил надежда наталия наталья никита николай нина оксана олег олеся ольга павел петр пётр
полина раиса регина роман руслан светлана семен семён сергей софия софья станислав степан таисия тамара татьяна
тимофей тимур ульяна федор фёдор эдуард элина эльвира юлия юрий яна ярослав
john michael david robert james william mary anna peter paul george richard thomas mark daniel
""".split())

SURNAME_END = re.compile(
    r"(ов|ова|ев|ева|ёв|ёва|ин|ина|ын|ына|ский|ская|цкий|цкая|ко|юк|ук|уш|ак|ян|янц|швили|дзе|ич|як)$", re.I)
INITIAL = re.compile(r"^[A-ZА-ЯЁ]\.(?:[A-ZА-ЯЁ]\.)?$")
WORD = re.compile(r"^(?:[A-ZА-ЯЁ][a-zа-яё'’]+(?:-[A-ZА-ЯЁ][a-zа-яё'’]+)?|[\u0590-\u05FF'\"׳]{2,})$")


# a title must not end with one of these: the rest of it was on another line
DANGLING = set("по на в во и с со к ко о об от для из за под при без или а но у не как это".split())


def norm(text: str) -> str:
    return " ".join(text.lower().replace("ё", "е").split())


def sanitize(stem: str) -> str:
    """A file name (without extension) that Windows accepts."""
    text = INVISIBLE.sub("", stem).replace("«", "").replace("»", "").replace("“", "").replace("”", "").replace('"', "")
    text = re.sub(r"(?<=\d):(?=\d)", "-", text)  # 10:30 -> 10-30
    text = re.sub(r"\s*[—–:]\s*", " - ", text)
    text = re.sub(r"[\\/*?<>|\x00-\x1f]", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" .")
    text = text[:MAX_STEM].strip(" .-")
    if text.split(".")[0].strip().upper() in RESERVED:
        text = "_" + text
    return text


def surname_of(author: str) -> str:
    """The part of an author name that names the folder."""
    words = [w for w in re.split(r"[\s,]+", author) if w and not INITIAL.match(w)]
    if not words:
        return author.strip()
    if len(words) == 1:
        return words[0]
    first, last = words[0], words[-1]
    if norm(first) in FIRST_NAMES:
        return last
    if norm(last) in FIRST_NAMES:
        return first
    if SURNAME_END.search(first) and not SURNAME_END.search(last):
        return first
    return last


def _first_name(author: str) -> str:
    """The first name or first initial next to the surname, '' when there is none."""
    surname = norm(surname_of(author))
    for word in re.split(r"[\s,]+", author):
        if word and norm(word) != surname:
            return norm(word).split(".")[0]
    return ""


def conflicting(a: str, b: str) -> bool:
    """Two people with one surname: both show a first name and the names differ."""
    left, right = _first_name(a), _first_name(b)
    if not left or not right:
        return False
    if len(left) == 1 or len(right) == 1:
        return left[0] != right[0]
    return left != right


def doubtful(author: str, known: dict) -> bool:
    """One unknown word that could also be an adjective or an ordinary word."""
    return len(author.split()) == 1 and norm(author) not in known and bool(ADJECTIVE_END.search(author))


def plausible_typed(author: str) -> bool:
    """Is what stands before the separator in a typed name a person at all?"""
    words = author.split()
    return 0 < len(words) <= 3 and all(
        (w[0].isupper() or "\u0590" <= w[0] <= "\u05ff") and not any(c.isdigit() for c in w)
        and norm(w) not in NOT_NAMES for w in words)


def looks_like_person(text: str, known: dict, from_field: bool = False) -> bool:
    """True when the text is most probably a person's name (strict on purpose).
    from_field: it was written in a PDF's Author field, so two capitalised words are enough."""
    text = text.strip()
    if not text or len(text) > 60:
        return False
    if norm(text) in known:
        return True
    words = text.split()
    if len(words) > 3:
        return False
    initials = [w for w in words if INITIAL.match(w)]
    plain = [w for w in words if not INITIAL.match(w)]
    if not plain or any(not WORD.match(w) or norm(w) in NOT_NAMES for w in plain):
        return False
    if any(norm(w) in known for w in plain):
        return True
    if initials:
        return True
    if len(plain) == 1:
        return len(plain[0]) > 4 and bool(SURNAME_END.search(plain[0]))
    return from_field or any(norm(w) in FIRST_NAMES for w in plain)


def find_known(text: str, known: dict, first_word: bool = False) -> str:
    """The author of an existing folder mentioned anywhere in the text.
    first_word: the text is a file name, so a two-letter surname ("Ли", "Ян") counts when the name
    starts with it, capitalised. Anywhere else it is more likely an ordinary word."""
    if first_word:
        start = re.match(r"\W*([^\W\d_]{2})(?![^\W_])", text.replace("_", " "))
        if start and start.group(1)[0].isupper() and norm(start.group(1)) in known:
            return known[norm(start.group(1))]
    haystack = " " + re.sub(r"[^\w]+", " ", norm(text.replace("_", " "))) + " "
    for key in sorted(known, key=len, reverse=True):
        needle = " " + re.sub(r"[^\w]+", " ", key).strip() + " "
        if len(needle) > 4 and needle in haystack:
            return known[key]
    return ""


def unescape(text: str) -> str:
    """"&quot;" and the like, left in a name by a web page, become the signs they stand for."""
    for _ in range(2):  # "&amp;quot;" is wrapped twice
        text = html.unescape(text)
    return text


def clean_stem(stem: str) -> str:
    """Downloader tails that carry no meaning."""
    text = unescape(stem).replace("_", " ")
    text = re.sub(r"\s*\((?:z-lib(?:rary)?[^)]*|1lib[^)]*|libgen[^)]*)\)", "", text, flags=re.I)
    text = re.sub(r"\s*[\[(]\d{3,4}p[\])]|\s+(?:2160|1440|1080|720|480|360|240)p\b", "", text, flags=re.I)
    text = re.sub(r"\s*-\s*(?:копия|copy)(?:\s*\(\d+\))?$", "", text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip()


def is_meaningless(stem: str) -> bool:
    """Hash, number or camera-style names that say nothing about the content."""
    text = stem.strip()
    if re.fullmatch(r"(?:vid|img|video|document|doc|file|download|scan|telegram|photo)?[\s_\-]*[\d\-_ .()]*", text, re.I):
        return True
    # the name a browser or a recorder gives by itself: "videoplayback (2)", "untitled"
    if re.fullmatch(r"(?:videoplayback|video[\s_\-]?download|untitled|unnamed|output|movie|clip|audio|screen[\s_\-]?record"
                    r"(?:ing)?|без названия|видео)[\s_\-]*[\d\-_ .()]*", text, re.I):
        return True
    # "webinar 2846281": a service word and a long number; "Вебинар 3" is left alone
    service = re.fullmatch(r"(?:webinar|вебинар|vebinar|recording|запись|zapis|zoom|meeting|meet|rec)[\s_\-]*([\d\-_ .()]*)", text, re.I)
    if service and sum(c.isdigit() for c in service.group(1)) >= 5:
        return True
    if re.fullmatch(r"[0-9a-f\-]{16,}", text, re.I):
        return True
    return " " not in text and len(text) > 14 and bool(re.search(r"\d", text)) and bool(re.search(r"[A-Za-z]", text))


def split_author_title(stem: str, kind: str, known: dict):
    """(author, title) from a file name; author is '' when the name does not show one."""
    text = clean_stem(stem)
    if not text or is_meaningless(text):
        return "", text

    # "Название (Имя Фамилия)"
    match = re.fullmatch(r"(.+?)\s*\(([^()]+)\)", text)
    if match and looks_like_person(match.group(2), known):
        return match.group(2).strip(), match.group(1).strip()

    separators = [" - ", " — ", " – ", ". "] if kind == "pdf" else [". ", " - ", " — ", " – "]
    for separator in separators:
        start = 0
        while True:  # skip the dots of initials: "И. И. Петров. Название"
            at = text.find(separator, start)
            if at < 0:
                break
            left = text[:at].strip()
            right = text[at + len(separator):].strip()
            start = at + 1
            if separator == ". " and re.search(r"(?:^|[\s.])[A-ZА-ЯЁ]$", left):
                continue
            if right and looks_like_person(left, known):
                return left, right
            break
    for separator in (" - ", " — ", " – "):  # "Название - Автор"
        if separator in text:
            left, right = text.rsplit(separator, 1)
            if looks_like_person(right, known) and len(right.split()) >= 2:
                return right.strip(), left.strip()

    author = find_known(text, known, first_word=True)
    if author:
        title = text
        if len(author) <= 2:  # only the leading word: "ли" may come again as an ordinary word
            rest = re.sub(rf"(?i)^\W*{re.escape(author)}(?!\w)", "", text)
        else:
            rest = text
            for first in re.findall(rf"(?i)(\w+)\s+{re.escape(author)}(?!\w)", text):
                if norm(first) in FIRST_NAMES:  # "Михаил Федоров": the whole name goes, not half of it
                    rest = re.sub(rf"(?i)(?<!\w){first}\s+{re.escape(author)}(?!\w)", "", rest)
            rest = re.sub(rf"(?i)(?<!\w){re.escape(author)}(?!\w)", "", rest)
        # brackets stay unless nothing is left inside: "(2026.12.26 18 29)" is part of the title
        rest = re.sub(r"\(\s*\)", "", re.sub(r"\s{2,}", " ", rest)).strip(" .-,")
        if rest != text and len(rest) > 3:
            title = re.sub(r"\s+", " ", rest)
        return author, title
    return "", text


def build_name(kind: str, author: str, title: str, ext: str) -> str:
    author, title = sanitize(author), sanitize(title)
    joiner = ". " if kind == "video" else " - "
    if author and title:
        stem = sanitize_length(f"{author.rstrip('.') if kind == 'video' else author}{joiner}{title}")
    else:
        stem = title or author
    return stem + ext.lower()


def sanitize_length(stem: str) -> str:
    return stem[:MAX_STEM].strip(" .-")


def parse_final(name: str, kind: str, known: dict) -> str:
    """The author in a name that is already in the target format (also one typed by the user)."""
    stem = Path(name).stem
    separator = ". " if kind == "video" else " - "
    start = 0
    while True:
        at = stem.find(separator, start)
        if at < 0:
            return ""
        left = stem[:at].strip()
        start = at + 1
        if separator == ". " and re.search(r"(?:^|[\s.])[A-ZА-ЯЁ]$", left):
            continue
        return left


def trim_dangling(title: str) -> str:
    words = title.split()
    while len(words) > 1 and words[-1].lower() in DANGLING:
        words.pop()
    return " ".join(words).rstrip(" ,;:-—–")


def is_code(stem: str) -> bool:
    """A file name that does not say what is inside: a hash, a number, or one Latin word or slug
    such as "wisdomx" or "lesson-original-cut"."""
    if is_meaningless(stem) or is_meaningless(clean_stem(stem)):
        return True
    return " " not in stem.strip() and len(stem) >= 6 and not re.search("[а-яё\u0590-\u05ff]", stem, re.I) \
        and bool(re.search("[a-z]{3}", stem, re.I))


def says_only_who_and_when(stem: str, known: dict) -> bool:
    """"Имя Фамилия (2026.01.02 10 00)": a person and a date, but nothing about what it is."""
    rest = " ".join(re.sub(r"[\d_.,()\[\]\-—–]+", " ", stem).split())
    return bool(re.search(r"\d", stem)) and len(rest.split()) == 2 and looks_like_person(rest, known)


def _genitive(name: str) -> str:
    """"Светлана" -> "Светланы", "Иван" -> "Ивана"."""
    odd = {"павел": "павла", "лев": "льва", "пётр": "петра", "петр": "петра", "любовь": "любови"}
    if name in odd:
        return odd[name]
    if name.endswith("а"):
        return name[:-1] + ("и" if name[-2] in "гкхжчшщ" else "ы")
    if name.endswith("я"):
        return name[:-1] + "и"
    if name.endswith(("й", "ь")):
        return name[:-1] + "я"
    return name + "а"


_GENITIVE = {_genitive(n): n for n in FIRST_NAMES if re.match("[а-яё]", n)}
_FEMALE = {n for n in FIRST_NAMES if n.endswith(("а", "я", "овь"))} - {"никита", "илья"}
_LABEL = re.compile(r"(?i)\b(?:вебинар|запись|эфир|лекция|семинар|встреча|мастер[ -]класс)\w*\b")


def speaker_in_label(stem: str) -> str:
    """"запись вебинара Светланы Крыловой от 10.04" -> "Светлана Крылова"."""
    text = clean_stem(stem)
    if not _LABEL.search(text):
        return ""
    words = re.findall(r"[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)?", text)
    for first, last in zip(words, words[1:]):
        if f"{first} {last}" not in text or norm(last) in NOT_NAMES:
            continue
        low = first.lower()
        if low in FIRST_NAMES:
            return f"{first} {last}"
        name = _GENITIVE.get(low)
        if not name:
            continue
        if name in _FEMALE:
            surname = re.sub(r"ской$", "ская", last) if last.endswith("ской") else re.sub(r"ой$", "а", last)
        else:
            surname = re.sub(r"(ск|цк)ого$", r"\1ий", last)
            surname = re.sub(r"(?<=ов|ев|ин|ын|ёв)а$", "", surname)
        return f"{name.capitalize()} {surname}"
    return ""


def keep_number(stem: str, name: str) -> str:
    """"02 intro" stays the second one: a lesson number at the start goes on into the new name."""
    match = re.match(r"(\d{1,3})(?=$|[\s._\-)])", stem)
    return name if not match or name.startswith(match.group(1)) else f"{match.group(1)} - {name}"
