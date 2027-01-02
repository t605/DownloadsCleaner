"""The three languages of the program. The Russian text is the key; tr() gives the chosen language."""

LANGUAGES = (("en", "English"), ("ru", "Русский"), ("he", "עברית"))
DEFAULT = "en"
_current = "ru"  # the language the keys are written in; the window sets the person's choice


def set_language(code: str):
    global _current
    _current = code if code in dict(LANGUAGES) else DEFAULT


def language() -> str:
    return _current


def is_rtl() -> bool:
    return _current == "he"


def isolate(text: str) -> str:
    """In Hebrew, a name in the middle of a sentence keeps its own direction."""
    return f"\u2068{text}\u2069" if is_rtl() and text else text


def tr(text: str, /, **values) -> str:
    if _current != "ru" and text in TABLE:
        text = TABLE[text][0 if _current == "en" else 1]
    if values and is_rtl():
        values = {name: isolate(value) if isinstance(value, str) else value for name, value in values.items()}
    return text.format(**values) if values else text


# Russian: (English, Hebrew). {names} in braces are filled in by the program.
TABLE = {
    # window
    "Очистка загрузок": ("Downloads Cleaner", "ניקוי הורדות"),
    "Очистка загрузок {version}": ("Downloads Cleaner {version}", "ניקוי הורדות {version}"),
    "Язык": ("Language", "שפה"),
    "Обычный запуск": ("Tidy the folder", "סידור התיקייה"),
    "На диск OnKey": ("Copy to OnKey disk", "העתקה לדיסק OnKey"),
    "Настройки": ("Settings", "הגדרות"),
    "Выбрать папку…": ("Choose folder…", "בחירת תיקייה…"),
    "Сканировать": ("Scan", "סריקה"),
    "Диск OnKey или папка на нём": ("OnKey disk or a folder on it", "דיסק OnKey או תיקייה בתוכו"),
    "Выбрать диск…": ("Choose disk…", "בחירת דיסק…"),
    "Диск:": ("Disk:", "דיסק:"),
    "Папка:": ("Folder:", "תיקייה:"),
    "Выберите папку и нажмите «Сканировать».": ("Choose a folder and press “Scan”.", "בחרו תיקייה ולחצו על «סריקה»."),
    "Только новые с прошлого запуска": ("Only new since the last run", "רק חדשים מאז ההפעלה הקודמת"),
    "Было": ("Before", "שם נוכחי"),
    "Станет (можно исправить)": ("After (you can edit it)", "שם חדש (אפשר לתקן)"),
    "Пометка": ("Note", "הערה"),
    "Подтвердить переименование": ("Confirm renaming", "אישור שינוי השמות"),
    "Переименование": ("Rename", "שינוי שמות"),
    "Удалить в Корзину": ("Move to Recycle Bin", "להעביר לסל המיחזור"),
    "Оставить": ("Keep", "להשאיר"),
    "Почему": ("Why", "למה"),
    "Файл": ("File", "קובץ"),
    "Похожий файл": ("Similar file", "קובץ דומה"),
    "Почему оставлены оба": ("Why both are kept", "למה שניהם נשארו"),
    "Подтвердить удаление": ("Confirm deletion", "אישור המחיקה"),
    "Похожие пары, где остаются оба файла": ("Alike pairs where both files are kept",
                                             "זוגות דומים שבהם שני הקבצים נשארים"),
    "Копии": ("Copies", "עותקים"),
    "Что": ("What", "מה"),
    "В папку": ("Into folder", "לתיקייה"),
    "Подтвердить раскладку": ("Confirm sorting", "אישור המיון"),
    "По папкам": ("By folders", "לפי תיקיות"),
    "Файл без автора": ("File without an author", "קובץ ללא מחבר"),
    "Вид": ("Type", "סוג"),
    "Видео → «Под вопросом»": ("Videos → “Под вопросом”",
                                "סרטונים ← \u2066«Под вопросом»\u2069\u200f"),
    "PDF → «Книги для сортировки»": ("PDF → “Книги для сортировки”",
                                    "PDF\u200f ← \u2066«Книги для сортировки»\u2069\u200f"),
    "Эти файлы переносятся только этими двумя кнопками.": ("These files are moved only by these two buttons.",
                                                           "הקבצים האלה עוברים רק בעזרת שני הכפתורים האלה."),
    "Без автора": ("No author", "ללא מחבר"),
    "Открыть журнал": ("Open the log", "פתיחת היומן"),
    "Журнал": ("Log", "יומן"),
    "название приведено в порядок, проверьте": ("the name was tidied, check it", "השם סודר, בדקו"),
    "название уже есть в имени, из файла не заменяется": (
        "the name already says what it is; not replaced from the file", "השם כבר אומר מה זה; לא מוחלף מתוך הקובץ"),
    "не удалось разобрать название, подробности в журнале": (
        "could not work out the name, details in the log", "לא ניתן היה לפענח את השם, פרטים ביומן"),
    "Ошибка: {text}. Подробности в журнале: кнопка «Журнал».": (
        "Error: {text}. Details are in the log: the “Log” button.", "שגיאה: {text}. הפרטים ביומן: כפתור ”יומן“."),
    "сверка копий": ("comparing copies", "השוואת עותקים"),
    "исправление опечаток": ("fixing typos", "תיקון שגיאות הקלדה"),
    "полные названия": ("writing names out", "כתיבת שמות מלאים"),
    "серии": ("series", "סדרות"),
    "имена копий": ("names of copies", "שמות העותקים"),
    "Не выполнено: {steps}. Остальное готово. Подробности в журнале: кнопка «Журнал».": (
        "Not done: {steps}. The rest is ready. Details are in the log: the “Log” button.",
        "לא בוצע: {steps}. השאר מוכן. הפרטים ביומן: כפתור ”יומן“."),
    "Итог": ("Summary", "סיכום"),
    "Выберите диск и нажмите «Сканировать». Копируется папка вместе с подпапками, кроме того, что "
    "пропускается по правилам; ничего не переносится и не удаляется.": (
        "Choose a disk and press “Scan”. The folder is copied with its subfolders, except what the rules leave out; "
        "nothing is moved or deleted.",
        "בחרו דיסק ולחצו על «סריקה». התיקייה מועתקת עם תיקיות המשנה, חוץ ממה שהכללים משאירים בחוץ; "
        "שום דבר לא מוזז ולא נמחק."),
    "Размер": ("Size", "גודל"),
    "Состояние": ("State", "מצב"),
    "Подтвердить копирование": ("Confirm copying", "אישור ההעתקה"),
    "Нажмите «Сканировать».": ("Press “Scan”.", "לחצו על «סריקה»."),
    "Папка загрузок": ("Downloads folder", "תיקיית ההורדות"),
    "Диск OnKey": ("OnKey disk", "דיסק OnKey"),
    "Настройки сохранены. Нажмите «Сканировать».": ("Settings saved. Press “Scan”.",
                                                    "ההגדרות נשמרו. לחצו על «סריקה»."),
    "Ошибка: {text}": ("Error: {text}", "שגיאה: {text}"),
    "Идёт работа. Дождитесь окончания или нажмите «Остановить».": (
        "Still working. Wait until it finishes, or press “Stop”.", "העבודה נמשכת. חכו לסיום או לחצו על «עצירה»."),
    "Остановить": ("Stop", "עצירה"),
    "Выбрать все / Снять все": ("Select all / Deselect all", "בחירת הכול / ביטול הכול"),
    "Скачать": ("Download", "להוריד"),
    "Не сейчас": ("Not now", "לא עכשיו"),
    "Скачиваю: {name}": ("Downloading: {name}", "מוריד: {name}"),
    "скачанный файл не совпал с ожидаемым: {name}": ("the downloaded file is not the expected one: {name}",
                                                     "הקובץ שהורד אינו הקובץ הצפוי: {name}"),
    "Названия найдены: {count} из {total}. Проверьте их и поставьте галочки.": (
        "Names found: {count} of {total}. Check them and tick the ones to rename.",
        "נמצאו שמות: {count} מתוך {total}. בדקו אותם וסמנו את אלה לשינוי."),
    "из видео (текст на экране), проверьте": ("from the video (text on screen), check",
                                               "מהסרטון (טקסט על המסך), לבדוק"),
    "из видео (речь), проверьте": ("from the video (speech), check", "מהסרטון (דיבור), לבדוק"),
    "название из текста файла, проверьте": ("title from the file's text, check", "השם מתוך הטקסט של הקובץ, לבדוק"),
    "название переведено из латиницы, проверьте": ("title turned from Latin letters into Russian, check",
                                                   "השם הומר מאותיות לטיניות לרוסית, לבדוק"),
    "На экране: {text}": ("On screen: {text}", "על המסך: {text}"),
    "Речь: {text}": ("Speech: {text}", "דיבור: {text}"),
    "Прочитать названия из файлов": ("Read names from the files", "קריאת שמות מתוך הקבצים"),
    "Для чтения файлов нужно один раз скачать модели распознавания (около 490 МБ). Ваши файлы никуда не отправляются. Скачать?": (
        "To read the files, recognition models have to be downloaded once (about 490 MB). Your files are not sent anywhere. Download?",
        "כדי לקרוא את הקבצים צריך להוריד פעם אחת את מודלי הזיהוי (בערך 490 מ״ב). הקבצים שלכם לא נשלחים לשום מקום. להוריד?"),
    "в файле название не найдено": ("no title found in the file", "לא נמצאה כותרת בקובץ"),
    "Читает название из самого файла: кадры и речь видео, первую страницу PDF. Чтобы прочитать определённые файлы, отметьте их.": (
        "Reads the name from the file itself: the pictures and speech of a video, the first page of a PDF. To read certain files, tick them.",
        "קורא את השם מתוך הקובץ עצמו: תמונות ודיבור בסרטון, העמוד הראשון ב־PDF. כדי לקרוא קבצים מסוימים, סמנו אותם."),
    "Читать нечего. Отметьте видео или PDF, название которых нужно прочитать из самого файла, и нажмите ещё раз.": (
        "Nothing to read. Tick the videos or PDFs whose names should be read from the files themselves, then press again.",
        "אין מה לקרוא. סמנו את הסרטונים או קובצי ה־PDF שאת שמם צריך לקרוא מתוך הקובץ, ולחצו שוב."),
    "ещё не прочитано": ("not read yet", "עדיין לא נקרא"),
    "докладчик из имени файла, проверьте": ("speaker from the file name, check", "המרצה מתוך שם הקובץ, לבדוק"),
    "автор из адреса сайта в имени, проверьте": ("author from the site address in the name, check", "המחבר מתוך כתובת האתר שבשם, לבדוק"),
    "название из первой страницы, проверьте": ("title from the first page, check", "כותרת מהעמוד הראשון, לבדוק"),
    "с картинки первой страницы, проверьте": ("read from the picture of the first page, check", "נקרא מתמונת העמוד הראשון, לבדוק"),
    "из часто звучащих в видео слов, проверьте": ("from words said often in the video, check", "ממילים שחוזרות בסרטון, לבדוק"),
    "название как у второй копии, проверьте": ("named like its other copy, check", "שם לפי העותק השני, לבדוק"),
    "это копия, см. вкладку «Копии»": ("a copy: see the “Copies” tab", "עותק: ראו בלשונית «עותקים»"),
    "Прочитано из видео:": ("Read from the videos:", "נקרא מתוך הסרטונים:"),
    "полная копия (md5) файла из папки": ("exact copy (md5) of a file in a folder",
                                          "עותק זהה (md5) של קובץ בתיקייה"),
    "у меньшего файла меньше звуковых дорожек": ("the smaller file has fewer sound tracks",
                                                 "בקובץ הקטן יש פחות פסקולים"),
    "те же видео и звук, но разные субтитры или вложения": (
        "same picture and sound, but different subtitles or attachments", "אותה תמונה ואותו קול, אבל כתוביות או קבצים מצורפים שונים"),
    "Остановлено. Удалено в Корзину: {done}.": ("Stopped. Moved to the Recycle Bin: {done}.",
                                                "נעצר. הועברו לסל המיחזור: {done}."),
    "Файл настроек не удалось прочитать: возможно, он занят другой программой. Пока он не прочитан, сканирование не запускается.": (
        "The settings file could not be read: another program may be holding it. Scanning waits until it can be read.",
        "לא ניתן היה לקרוא את קובץ ההגדרות: ייתכן שתוכנה אחרת משתמשת בו. עד שייקרא, הסריקה לא תתחיל."),
    "Останавливаю…": ("Stopping…", "עוצר…"),
    "Остановлено. Ничего не изменено.": ("Stopped. Nothing was changed.", "נעצר. שום דבר לא השתנה."),
    "Остановлено. Уже скопированные файлы остались на диске.": (
        "Stopped. The files already copied stay on the disk.", "נעצר. הקבצים שכבר הועתקו נשארו בדיסק."),
    "Файл настроек был повреждён и сохранён как settings.json.bad. Проверьте «Настройки»: исключения могли потеряться.": (
        "The settings file was damaged and is kept as settings.json.bad. Check “Settings”: exclusions may be lost.",
        "קובץ ההגדרות היה פגום ונשמר בשם settings.json.bad. בדקו את «הגדרות»: ייתכן שהחריגים אבדו."),
    "Непредвиденная ошибка: {text}. Подробности: {path}": (
        "Unexpected error: {text}. Details: {path}", "שגיאה לא צפויה: {text}. פרטים: {path}"),
    "Журнал не удалось записать: {error}": ("The log could not be written: {error}",
                                            "לא ניתן היה לכתוב את היומן: {error}"),
    "файл, который должен остаться, похоже обрывается раньше конца": (
        "the file that would stay seems to end early", "הקובץ שאמור להישאר נקטע כנראה לפני הסוף"),
    "автор из имени файла, проверьте": ("author from the file name, check", "המחבר משם הקובץ, לבדוק"),
    "сначала вкладка «Переименование»": ("rename it first: the “Rename” tab", "קודם לשנות שם: לשונית «שינוי שמות»"),
    "не удалось прочитать файл": ("the file could not be read", "לא ניתן היה לקרוא את הקובץ"),
    "это ссылка на другую папку": ("this folder is a link to another place", "התיקייה הזו היא קישור למקום אחר"),
    " Не удалось прочитать: {count}.": (" Could not be read: {count}.", " לא ניתן היה לקרוא: {count}."),
    " Пропущено по правилам: {count}.": (" Left out by the rules: {count}.", " לא נכללו בגלל כללים: {count}."),
    "Скопировано не всё. Причины показаны выше.": ("Not everything was copied. The reasons are shown above.",
                                                   "לא הכול הועתק. הסיבות מוצגות למעלה."),
    "Копии не стираются: они уходят в Корзину, откуда их можно вернуть.": (
        "Copies are not erased: they go to the Recycle Bin, where you can bring them back.",
        "העותקים לא נמחקים לתמיד: הם עוברים לסל המיחזור, ומשם אפשר להחזיר אותם."),
    "Переименовывать нечего.": ("Nothing to rename.", "אין מה לשנות."),
    "Копий не найдено.": ("No copies found.", "לא נמצאו עותקים."),
    "Раскладывать нечего.": ("Nothing to sort.", "אין מה למיין."),
    "Файлов без автора нет.": ("No files without an author.", "אין קבצים ללא מחבר."),
    "Всё уже есть на диске.": ("The disk already has everything.", "הכול כבר נמצא בדיסק."),
    "Папка не найдена. Нажмите «Выбрать папку…».": ("Folder not found. Press “Choose folder…”.",
                                                    "התיקייה לא נמצאה. לחצו על «בחירת תיקייה…»."),
    "Прошлый запуск: {last}. Новых файлов: {new}.": ("Last run: {last}. New files: {new}.",
                                                     "הפעלה קודמת: {last}. קבצים חדשים: {new}."),
    "Первый запуск для этой папки. Файлов: {new}.": ("First run for this folder. Files: {new}.",
                                                     "הפעלה ראשונה לתיקייה הזו. קבצים: {new}."),
    "Проверьте таблицы. Ничего ещё не изменено.": ("Check the tables. Nothing has been changed yet.",
                                                   "בדקו את הטבלאות. עדיין לא השתנה כלום."),
    "Выберите диск.": ("Choose a disk.", "בחרו דיסק."),
    "будет скопирован": ("will be copied", "יועתק"),
    "уже на диске": ("already on the disk", "כבר בדיסק"),
    "пропуск": ("skipped", "ידולג"),
    "не определена": ("unknown", "לא ידועה"),
    "Файловая система: {fs}. Уже на диске: {present}. Нужно скопировать: {need}, свободно: {free}.": (
        "File system: {fs}. Already on the disk: {present}. To copy: {need}, free: {free}.",
        "מערכת קבצים: {fs}. כבר בדיסק: {present}. להעתקה: {need}, פנוי: {free}."),
    " Это FAT32: файлы больше 4 ГБ на такой диск не поместятся.": (
        " This is FAT32: files over 4 GB do not fit on such a disk.",
        " זה FAT32: קבצים מעל 4GB לא ייכנסו לדיסק כזה."),
    " Места не хватает: снимите часть галочек.": (" Not enough space: untick some files.",
                                                  " אין מספיק מקום: בטלו חלק מהסימונים."),
    "Проверьте список. Ничего ещё не скопировано.": ("Check the list. Nothing has been copied yet.",
                                                     "בדקו את הרשימה. עדיין לא הועתק כלום."),
    "Б": ("B", "B"), "КБ": ("KB", "KB"), "МБ": ("MB", "MB"), "ГБ": ("GB", "GB"),
    "проверьте": ("check", "לבדוק"),
    "это копия, сначала вкладка «Копии»": ("a copy: see the “Copies” tab first", "עותק: בדקו קודם בלשונית «עותקים»"),
    "имя занято, будет пропущен": ("name is taken, will be skipped", "השם תפוס, ידולג"),
    "[папка курса] {name}": ("[course folder] {name}", "[תיקיית קורס] {name}"),
    "автор угадан по тексту, проверьте": ("author guessed from the text, check", "המחבר הוא ניחוש מהטקסט, כדאי לבדוק"),
    "имя ещё не изменено": ("not renamed yet", "השם עדיין לא שונה"),
    "новая папка": ("new folder", "תיקייה חדשה"),
    "одна серия": ("one series", "סדרה אחת"),
    "одно название для серии, проверьте": ("one name for the series, check it", "שם אחד לסדרה, בדקו"),
    "похоже на серию «{title}», проверьте": ("looks like the series «{title}», check it",
                                             "נראה כמו הסדרה «{title}», בדקו"),
    "сокращение не раскрыто: {words}": ("shortened word not resolved: {words}", "קיצור שלא פוענח: {words}"),
    "названия написаны полностью, проверьте": ("shortened words written out, check it", "הקיצורים נכתבו במלואם, בדקו"),
    "названия написаны полностью по содержимому, проверьте": (
        "written out from what the file says, check it", "נכתב במלואו לפי תוכן הקובץ, בדקו"),
    "исправлена опечатка, проверьте": ("a typo corrected, check it", "תוקנה שגיאת כתיב, בדקו"),
    "та же запись; файлы в папках программа не удаляет": (
        "same recording; the program does not delete files inside folders",
        "אותה הקלטה; התוכנה לא מוחקת קבצים בתוך תיקיות"),
    "та же запись, что и файл из папки (сверены звук и кадры)": (
        "same recording as the file in the folder (sound and pictures compared)",
        "אותה הקלטה כמו הקובץ שבתיקייה (הקול והתמונות הושוו)"),
    "Сверяю записи: {name}": ("Comparing recordings: {name}", "משווה הקלטות: {name}"),
    "разные записи: звук или кадры не совпадают": ("different recordings: the sound or the pictures differ",
                                                   "הקלטות שונות: הקול או התמונות שונים"),
    "не удалось проверить, одна ли это запись": ("could not tell whether this is one recording",
                                                 "לא ניתן לקבוע אם זו אותה הקלטה"),
    "та же запись (сверены звук и кадры): у удаляемой качество выше, {remove}p против {keep}p": (
        "same recording (sound and pictures compared): the deleted one is better, {remove}p against {keep}p",
        "אותה הקלטה (הקול והתמונות הושוו): זו שנמחקת טובה יותר, {remove}p מול {keep}p"),
    "та же запись (сверены звук и кадры): остаётся меньший файл с лучшим качеством": (
        "same recording (sound and pictures compared): the smaller, better file stays",
        "אותה הקלטה (הקול והתמונות הושוו): נשאר הקובץ הקטן והטוב יותר"),
    "та же запись (сверены звук и кадры): удаляется больший файл того же разрешения": (
        "same recording (sound and pictures compared): the bigger file of the same resolution goes",
        "אותה הקלטה (הקול והתמונות הושוו): נמחק הקובץ הגדול באותה רזולוציה"),
    "та же запись (сверены звук и кадры), качество одинаковое": (
        "same recording (sound and pictures compared), equal quality",
        "אותה הקלטה (הקול והתמונות הושוו), איכות זהה"),
    "лишние значки из названия убраны": ("stray codes removed from the name", "סימנים מיותרים הוסרו מהשם"),
    "На этом диске нет Корзины: Windows спросит, удалить ли навсегда. Чтобы сохранить файл, отвечайте «Нет».": (
        "This drive has no Recycle Bin: Windows will ask whether to delete for good. To keep a file, answer No.",
        "בכונן הזה אין סל מיחזור: Windows ישאל אם למחוק לצמיתות. כדי לשמור קובץ, ענו לא."),
    "одинаковые файлы в папках": ("identical files in the folders", "קבצים זהים בתיקיות"),
    "одна серия, новая папка": ("one series, new folder", "סדרה אחת, תיקייה חדשה"),
    "видео": ("video", "סרטון"),
    "исправлено вами": ("edited by you", "תוקן על ידכם"),
    "автор не найден": ("author not found", "המחבר לא נמצא"),
    " Пропущено всего: {skipped}, причины на вкладке «Итог».": (
        " Skipped in total: {skipped}, reasons on the “Summary” tab.",
        " דולגו בסך הכול: {skipped}, הסיבות בלשונית «סיכום»."),
    "Переименовано: {done}.": ("Renamed: {done}.", "שמות ששונו: {done}."),
    "Удалено в Корзину: {done}.": ("Moved to the Recycle Bin: {done}.", "הועברו לסל המיחזור: {done}."),
    "Перемещено: {done}.": ("Moved: {done}.", "הועברו: {done}."),
    "Отмечены только файлы, которые копировать нельзя.": ("Only files that cannot be copied are ticked.",
                                                          "סומנו רק קבצים שאי אפשר להעתיק."),
    "На диске не хватает места. Снимите часть галочек.": ("Not enough space on the disk. Untick some files.",
                                                          "אין מספיק מקום בדיסק. בטלו חלק מהסימונים."),
    "Копирую: {name}": ("Copying: {name}", "מעתיק: {name}"),
    "Скопировано: {copied} из {total}. Пропущено: {skipped}. Журнал: {path}": (
        "Copied: {copied} of {total}. Skipped: {skipped}. Log: {path}",
        "הועתקו: {copied} מתוך {total}. דולגו: {skipped}. יומן: {path}"),
    "Готово. Чтобы проверить, нажмите «Сканировать» ещё раз.": ("Done. To check, press “Scan” again.",
                                                                "סיימנו. לבדיקה לחצו שוב על «סריקה»."),
    "Переименовано: {count}": ("Renamed: {count}", "שמות ששונו: {count}"),
    "Перемещено файлов: {count}": ("Files moved: {count}", "קבצים שהועברו: {count}"),
    "Перемещено папок курсов: {count}": ("Course folders moved: {count}", "תיקיות קורסים שהועברו: {count}"),
    "Удалено в Корзину: {count}": ("Moved to the Recycle Bin: {count}", "הועברו לסל המיחזור: {count}"),
    "Без автора: {count}": ("No author: {count}", "ללא מחבר: {count}"),
    "Без автора, перенесены в отдельные папки: {count}": ("No author, moved to separate folders: {count}",
                                                          "ללא מחבר, הועברו לתיקיות נפרדות: {count}"),
    "Пропущено: {count}": ("Skipped: {count}", "דולגו: {count}"),
    "Неясные копии, оставлены оба файла: {count}": ("Unclear copies, both files kept: {count}",
                                                    "עותקים לא ברורים, שני הקבצים נשארו: {count}"),
    "  {a}  и  {b}: {why}": ("  {a}  and  {b}: {why}", "  {a}  וגם {b}: {why}"),
    "Не тронуто по правилам и исключениям: {count}": ("Left alone by rules and exclusions: {count}",
                                                      "לא נגענו בהם בגלל כללים וחריגים: {count}"),
    "Журнал: {path}": ("Log: {path}", "יומן: {path}"),
    "появится после первого действия": ("appears after the first action", "יופיע אחרי הפעולה הראשונה"),
    # settings
    "Не трогать совсем (часть имени или маска вроде *.zip), по одному в строке": (
        "Never touch (part of a name, or a mask like *.zip), one per line",
        "לא לגעת בכלל (חלק משם, או תבנית כמו *.zip), אחד בכל שורה"),
    "Не раскладывать по папкам (часть имени), по одному в строке": (
        "Do not sort into folders (part of a name), one per line", "לא למיין לתיקיות (חלק משם), אחד בכל שורה"),
    "Всегда не трогаются: файлы Coursera, exe, desktop.ini и недокачанные файлы.": (
        "Always left alone: Coursera files, exe, desktop.ini and unfinished downloads.",
        "תמיד לא נוגעים: קבצי Coursera, ‏exe, ‏desktop.ini והורדות שלא הסתיימו."),
    "Сохранить": ("Save", "שמירה"),
    "Отмена": ("Cancel", "ביטול"),
    # setup window
    "Очистка загрузок: удаление": ("Downloads Cleaner: removal", "ניקוי הורדות: הסרה"),
    "Очистка загрузок: установка": ("Downloads Cleaner: setup", "ניקוי הורדות: התקנה"),
    "Удалить программу с этого компьютера? Настройки и журналы останутся.": (
        "Remove the program from this computer? Settings and logs stay.",
        "להסיר את התוכנה מהמחשב? ההגדרות והיומנים יישארו."),
    "Программа установится только для вас, без прав администратора. Появятся значки на рабочем столе и в меню «Пуск».": (
        "The program is installed for you only, without administrator rights. "
        "Icons appear on the desktop and in the Start menu.",
        "התוכנה תותקן רק עבורכם, בלי הרשאות מנהל. יופיעו סמלים בשולחן העבודה ובתפריט «התחל»."),
    "Удалить": ("Remove", "הסרה"),
    "Установить": ("Install", "התקנה"),
    "Программа удалена.": ("The program has been removed.", "התוכנה הוסרה."),
    "Готово. Значок «DownloadsCleaner» есть на рабочем столе и в меню «Пуск».": (
        "Done. The “DownloadsCleaner” icon is on the desktop and in the Start menu.",
        "סיימנו. הסמל «DownloadsCleaner» נמצא בשולחן העבודה ובתפריט «התחל»."),
    "Запустить": ("Start", "הפעלה"),
    "Закрыть": ("Close", "סגירה"),
    "Не получилось: закройте программу «Очистка загрузок» и попробуйте ещё раз.": (
        "Could not finish: close the “Downloads Cleaner” program and try again.",
        "לא הצלחנו: סגרו את התוכנה «ניקוי הורדות» ונסו שוב."),
    "Не получилось: {error}": ("It did not work: {error}", "לא הצלחנו: {error}"),
    # scanning, copies, authors
    "Читаю: {name}": ("Reading: {name}", "קורא: {name}"),
    "из имени файла": ("from the file name", "משם הקובץ"),
    "автор из полей PDF": ("author from the PDF fields", "המחבר משדות ה־PDF"),
    "автор из текста PDF, проверьте": ("author from the PDF text, check", "המחבר מטקסט ה־PDF, לבדוק"),
    "; название из текста, проверьте": ("; title from the text, check", "; הכותרת מהטקסט, לבדוק"),
    "Сравниваю: {name}": ("Comparing: {name}", "משווה: {name}"),
    "Проверяю видео: {name}": ("Checking video: {name}", "בודק סרטון: {name}"),
    "полная копия (md5)": ("exact copy (md5)", "עותק זהה (md5)"),
    "те же видео и звук": ("same picture and sound", "אותה תמונה ואותו קול"),
    "большее разрешение при меньшем размере": ("higher resolution at a smaller size",
                                               "רזולוציה גבוהה יותר בקובץ קטן יותר"),
    "у меньшего файла нет звука": ("the smaller file has no sound", "לקובץ הקטן אין קול"),
    "то же видео: остаётся {keep}p, удаляется {remove}p": ("same video: {keep}p stays, {remove}p is deleted",
                                                           "אותו סרטון: {keep}p נשאר, {remove}p נמחק"),
    # disk and actions
    "Папка-источник не найдена.": ("The source folder was not found.", "תיקיית המקור לא נמצאה."),
    "Диск не найден. Подключите его и выберите заново.": ("Disk not found. Connect it and choose it again.",
                                                          "הדיסק לא נמצא. חברו אותו ובחרו מחדש."),
    "Папка-источник и диск не должны лежать друг в друге.": (
        "The source folder and the disk must not be one inside the other.",
        "תיקיית המקור והדיסק לא יכולים להיות אחד בתוך השני."),
    "на диске другой файл с этим именем": ("the disk has a different file with this name",
                                           "בדיסק יש קובץ אחר באותו שם"),
    "уже есть на диске: {twin}": ("already on the disk: {twin}", "כבר קיים בדיסק: {twin}"),
    "больше 4 ГБ, на FAT32 не поместится": ("over 4 GB, does not fit on FAT32", "מעל 4GB, לא ייכנס ל־FAT32"),
    "имя уже занято": ("the name is already taken", "השם כבר תפוס"),
    "копия не совпала с оригиналом": ("the copy did not match the original", "ההעתק לא תאם את המקור"),
    "недопустимое имя": ("this name is not allowed", "השם אינו מותר"),
    "файлы изменились после сканирования": ("the files changed after the scan", "הקבצים השתנו אחרי הסריקה"),
    "Корзина": ("Recycle Bin", "סל המיחזור"),
    "{reason}; остаётся: {name}": ("{reason}; kept: {name}", "{reason}; נשאר: {name}"),
    "в папке уже есть такое имя": ("the folder already has this name", "בתיקייה כבר יש שם כזה"),
    "Windows не переместила файл в Корзину": ("Windows did not move the file to the Recycle Bin",
                                              "Windows לא העבירה את הקובץ לסל המיחזור"),
    # log file
    "переименование": ("rename", "שינוי שם"),
    "удаление копии": ("delete copy", "מחיקת עותק"),
    "перемещение": ("move", "העברה"),
    "перемещение папки курса": ("move course folder", "העברת תיקיית קורס"),
    "копирование": ("copy", "העתקה"),
    "сделано": ("done", "בוצע"),
    "пропущено": ("skipped", "דולג"),
}
