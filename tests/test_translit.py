"""Russian names typed in Latin letters. All names here are made up."""
import unittest

from tests.base import Temporary

from core import names, samples, scan, translit  # noqa: E402

RUSSIAN = {"aptechka": "Аптечка", "dyhanie i son": "Дыхание и сон", "dykhanie_i_son": "Дыхание и сон",
           "massazh lica": "Массаж лица", "kak pravilno dyshat": "Как правильно дышать",
           "den rozhdeniya": "День рождения", "golovnaya bol": "Головная боль", "semya": "Семья",
           "uprazhneniya dlya shei": "Упражнения для шеи", "plan pitaniya": "План питания",
           "schastlivaya zhizn": "Счастливая жизнь", "obem legkih": "Объем легких", "chay": "Чай",
           "pervaya pomosch": "Первая помощь", "Ivanova - Dyhanie": "Иванова - Дыхание",
           "anna petrova. son": "Анна Петрова. Сон", "vosstanovlenie posle rodov": "Восстановление после родов"}
KEPT = ("Healthy back", "Atomic Habits", "Deep Work", "The body keeps the score", "Spine", "Clean Code",
        "Python Crash Course", "Anatomy of movement", "Sapiens", "invoice", "resume", "setup", "IMG_4021",
        "a81f3c9e0b7d4456", "Postman", "Linux Mint", "Аптечка", "report final")


class Letters(unittest.TestCase):
    def test_russian_names(self):
        for latin, russian in RUSSIAN.items():
            with self.subTest(latin):
                self.assertEqual(translit.russian_title(latin), (russian, "letters"))

    def test_english_and_codes_are_kept(self):
        for title in KEPT:
            with self.subTest(title):
                self.assertEqual(translit.russian_title(title), ("", ""))

    def test_words_inside_the_file_win(self):
        self.assertEqual(translit.russian_title("aptechka", "Личный список\nАПТЕЧКА путешественника"),
                         ("Аптечка", "text"))
        self.assertEqual(translit.russian_title("dyhanie-i-son", "Курс: дыхание и сон, часть 1"),
                         ("Дыхание и сон", "text"))

    def test_an_english_file_is_not_translated(self):
        self.assertEqual(translit.russian_title("dom", "This long English text says nothing in Russian. " * 8),
                         ("", ""))


class InTheTable(Temporary):
    def proposed(self, name, known=(), **pdf):
        path = self.root / name
        if name.endswith(".pdf"):
            samples.pdf(path, **pdf)
        else:
            samples.video(path, seconds=1)
        item = scan.Item(path, path.stat().st_size, 0, 0, scan.kind_of(path))
        scan.propose(item, {names.norm(n): n for n in known})
        return item.proposed, item.guess

    def test_video_names(self):
        self.assertEqual(self.proposed("dyhanie_i_son.mp4"), ("Дыхание и сон.mp4", True))
        self.assertEqual(self.proposed("krylova_massazh_stop.mp4", known=["Крылова"]),
                         ("Крылова. Массаж стоп.mp4", True))
        self.assertEqual(self.proposed("Healthy back.mp4")[0], "Healthy back.mp4")

    def test_pdf_with_the_author_inside(self):
        self.assertEqual(self.proposed("aptechka.pdf", known=["Крылова"], author="Крылова")[0],
                         "Крылова - Аптечка.pdf")

    def test_pdf_without_an_author(self):
        self.assertEqual(self.proposed("plan_pitaniya.pdf"), ("План питания.pdf", True))


if __name__ == "__main__":
    unittest.main()
