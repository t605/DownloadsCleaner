"""A slip of the keyboard in a name: an unknown word that is one letter away from a word everybody knows,
or from one that other names in the same folder use. The new name is a suggestion, never ticked."""
import re
from collections import Counter

from .i18n import tr
from . import cancel, names

LETTERS = "абвгдежзийклмнопрстуфхцчшщъыьэюя"
WORD = re.compile(r"(?<![\w-])[А-Яа-яЁё]{6,}(?![\w-])")
KNOWN = 3.0     # zipf frequency of a word that a correction may bring in from the dictionary


def _plain(word: str) -> str:
    return word.lower().replace("ё", "е")


def _one_letter_away(word: str):
    """Spellings one slip away. The last letter stays: there Russian words change by grammar."""
    for at in range(len(word)):
        head, tail = word[:at], word[at:]
        for letter in LETTERS:
            yield head + letter + tail                          # a letter left out
        if len(tail) < 2:
            continue
        yield head + tail[1:]                                   # a letter too many
        yield head + tail[1] + tail[0] + tail[2:]               # two letters swapped
        for letter in LETTERS:
            yield head + letter + tail[1:]                      # a wrong letter


def _right(word: str, used: Counter, zipf, shortened: bool) -> str:
    """The word that was meant, '' when none or more than one could be."""
    found = {other for other in _one_letter_away(word) if other != word}
    # what other names of the folder say comes before the dictionary
    here = [other for other in found if used[other] >= 2 or not shortened and used[other] and zipf(other) >= KNOWN]
    if here:
        return here[0] if len(here) == 1 else ""
    if shortened:  # a word with a dot is more likely cut short than misspelt
        return ""
    common = sorted(((zipf(other), other) for other in found if zipf(other) >= KNOWN), reverse=True)
    if not common or len(common) > 1 and common[0][0] - common[1][0] < 1.0:
        return ""
    return common[0][1]


def fix(items):
    """Corrects the proposed names of videos and books. A word that several names share is left alone."""
    from .translit import _begins, _zipf
    wanted = [i for i in items if not i.gone and i.kind != "other" and "typed" not in i.cache]
    used = Counter(_plain(word) for i in wanted for word in WORD.findall(i.proposed))
    answers = {}
    for item in wanted:
        cancel.check()
        stem = item.proposed[:len(item.proposed) - len(item.path.suffix)]
        author = _plain(item.author)

        def corrected(match):
            written = match.group(0)
            word = _plain(written)
            # a capital inside a name is a person or a place, not a slip
            if written[0].isupper() and match.start() and not written.isupper() or word in author or used[word] > 1:
                return written
            shortened = match.string[match.end():match.end() + 1] == "."
            if (word, shortened) not in answers:  # the beginning of a longer word is not a slip
                answers[word, shortened] = "" if _zipf(word) or _begins(word) else \
                    _right(word, used, _zipf, shortened)
            right = answers[word, shortened]
            if not right:
                return written
            return right.upper() if written.isupper() else right.capitalize() if written[0].isupper() else right

        better = WORD.sub(corrected, stem)
        if better != stem:
            item.proposed = names.build_name(item.kind, "", better, item.path.suffix)
            item.guess, item.unclear = True, False
            item.note = tr("исправлена опечатка, проверьте")
