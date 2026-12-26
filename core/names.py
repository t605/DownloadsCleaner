"""Names: what is safe for Windows, who the author is, how a file should be called."""
import re
from pathlib import Path

VIDEO_EXT = {".mp4", ".mkv", ".webm", ".avi", ".mov", ".m4v", ".wmv", ".flv", ".ts", ".mpg", ".mpeg", ".3gp"}
PDF_EXT = {".pdf"}
MAX_STEM = 150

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


def norm(text: str) -> str:
    return " ".join(text.lower().replace("ё", "е").split())


def sanitize(stem: str) -> str:
    """A file name (without extension) that Windows accepts."""
    text = stem.replace("«", "").replace("»", "").replace("“", "").replace("”", "").replace('"', "")
    text = re.sub(r"(?<=\d):(?=\d)", "-", text)  # 10:30 -> 10-30
    text = re.sub(r"\s*[—–:]\s*", " - ", text)
    text = re.sub(r"[\\/*?<>|\x00-\x1f]", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" .")
    text = text[:MAX_STEM].strip(" .-")
    if text.split(".")[0].upper() in RESERVED:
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


def find_known(text: str, known: dict) -> str:
    """The author of an existing folder mentioned anywhere in the text."""
    haystack = " " + re.sub(r"[^\w]+", " ", norm(text.replace("_", " "))) + " "
    for key in sorted(known, key=len, reverse=True):
        needle = " " + re.sub(r"[^\w]+", " ", key).strip() + " "
        if len(needle) > 4 and needle in haystack:
            return known[key]
    return ""


def clean_stem(stem: str) -> str:
    """Downloader tails that carry no meaning."""
    text = stem.replace("_", " ")
    text = re.sub(r"\s*\((?:z-lib(?:rary)?[^)]*|1lib[^)]*|libgen[^)]*)\)", "", text, flags=re.I)
    text = re.sub(r"\s*[\[(]\d{3,4}p[\])]|\s+(?:2160|1440|1080|720|480|360|240)p\b", "", text, flags=re.I)
    text = re.sub(r"\s*-\s*(?:копия|copy)(?:\s*\(\d+\))?$", "", text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip()


def is_meaningless(stem: str) -> bool:
    """Hash, number or camera-style names that say nothing about the content."""
    text = stem.strip()
    if re.fullmatch(r"(?:vid|img|video|document|doc|file|download|scan|telegram|photo)?[\s_\-]*[\d\-_ .()]*", text, re.I):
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

    author = find_known(text, known)
    if author:
        title = text
        rest = re.sub(rf"(?i)(?<!\w){re.escape(author)}(?!\w)", "", text).strip(" .-,()")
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
