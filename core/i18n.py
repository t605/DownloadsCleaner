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


def tr(text: str, **values) -> str:
    if _current != "ru" and text in TABLE:
        text = TABLE[text][0 if _current == "en" else 1]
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
    "Подтвердить удаление": ("Confirm deleting", "אישור המחיקה"),
    "Неясные случаи: программа их не удаляет": ("Unclear cases: the program does not delete them",
                                                "מקרים לא ברורים: התוכנה לא מוחקת אותם"),
    "Копии": ("Copies", "עותקים"),
    "Что": ("What", "מה"),
    "В папку": ("Into folder", "לתיקייה"),
    "Подтвердить раскладку": ("Confirm sorting", "אישור המיון"),
    "По папкам": ("By folders", "לפי תיקיות"),
    "Файл без автора": ("File without an author", "קובץ ללא מחבר"),
    "Вид": ("Type", "סוג"),
    "Видео → «Под вопросом»": ("Videos → “Под вопросом”", "סרטונים ← «Под вопросом»"),
    "PDF → «Книги для сортировки»": ("PDF → “Книги для сортировки”", "PDF ← «Книги для сортировки»"),
    "Эти файлы переносятся только этими двумя кнопками.": ("These files are moved only by these two buttons.",
                                                           "הקבצים האלה עוברים רק בעזרת שני הכפתורים האלה."),
    "Без автора": ("No author", "ללא מחבר"),
    "Открыть журнал": ("Open the log", "פתיחת היומן"),
    "Итог": ("Summary", "סיכום"),
    "Выберите диск и нажмите «Сканировать». Копируется всё из папки вместе с подпапками; "
    "ничего не переносится и не удаляется.": (
        "Choose a disk and press “Scan”. Everything in the folder is copied, subfolders included; "
        "nothing is moved or deleted.",
        "בחרו דיסק ולחצו על «סריקה». כל מה שבתיקייה מועתק, כולל תיקיות משנה; שום דבר לא מוזז ולא נמחק."),
    "Размер": ("Size", "גודל"),
    "Состояние": ("State", "מצב"),
    "Подтвердить копирование": ("Confirm copying", "אישור ההעתקה"),
    "Нажмите «Сканировать».": ("Press “Scan”.", "לחצו על «סריקה»."),
    "Папка загрузок": ("Downloads folder", "תיקיית ההורדות"),
    "Диск OnKey": ("OnKey disk", "דיסק OnKey"),
    "Настройки сохранены. Нажмите «Сканировать».": ("Settings saved. Press “Scan”.",
                                                    "ההגדרות נשמרו. לחצו על «סריקה»."),
    "Ошибка: {text}": ("Error: {text}", "שגיאה: {text}"),
    "Идёт работа. Дождитесь окончания и закройте окно.": (
        "Still working. Wait until it finishes, then close the window.", "העבודה נמשכת. חכו לסיום ואז סגרו את החלון."),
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
        " זו FAT32: קבצים מעל 4GB לא ייכנסו לדיסק כזה."),
    " Места не хватает: снимите часть галочек.": (" Not enough space: untick some files.",
                                                  " אין מספיק מקום: בטלו חלק מהסימונים."),
    "Проверьте список. Ничего ещё не скопировано.": ("Check the list. Nothing has been copied yet.",
                                                     "בדקו את הרשימה. עדיין לא הועתק כלום."),
    "Б": ("B", "B"), "КБ": ("KB", "KB"), "МБ": ("MB", "MB"), "ГБ": ("GB", "GB"),
    "проверьте": ("check", "לבדוק"),
    "это копия, сначала вкладка «Копии»": ("a copy: see the “Copies” tab first", "זה עותק: קודם לשונית «עותקים»"),
    "имя занято, будет пропущен": ("name is taken, will be skipped", "השם תפוס, ידולג"),
    "[папка курса] {name}": ("[course folder] {name}", "[תיקיית קורס] {name}"),
    "автор угадан по тексту, проверьте": ("author guessed from the text, check", "המחבר נוחש מהטקסט, לבדוק"),
    "имя ещё не изменено": ("not renamed yet", "השם עדיין לא שונה"),
    "новая папка": ("new folder", "תיקייה חדשה"),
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
    "  {a}  и  {b}: {why}": ("  {a}  and  {b}: {why}", "  {a}  ו־  {b}: {why}"),
    "Не тронуто по правилам и исключениям: {count}": ("Left alone by rules and exclusions: {count}",
                                                      "לא נגענו לפי כללים וחריגים: {count}"),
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
        "התוכנה תותקן רק עבורכם, בלי הרשאות מנהל. יופיעו סמלים בשולחן העבודה ובתפריט התחל."),
    "Удалить": ("Remove", "הסרה"),
    "Установить": ("Install", "התקנה"),
    "Программа удалена.": ("The program has been removed.", "התוכנה הוסרה."),
    "Готово. Значок «DownloadsCleaner» есть на рабочем столе и в меню «Пуск».": (
        "Done. The “DownloadsCleaner” icon is on the desktop and in the Start menu.",
        "סיימנו. הסמל «DownloadsCleaner» נמצא בשולחן העבודה ובתפריט התחל."),
    "Запустить": ("Start", "הפעלה"),
    "Закрыть": ("Close", "סגירה"),
    "Не получилось: закройте программу «Очистка загрузок» и попробуйте ещё раз.": (
        "It did not work: close the “Downloads Cleaner” program and try again.",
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
    "одна длительность, но разные названия": ("same length but different titles", "אותו אורך אבל כותרות שונות"),
    "похожи, но разрешение одинаковое, а файлы разные": ("alike, same resolution, but the files differ",
                                                         "דומים, אותה רזולוציה, אבל הקבצים שונים"),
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
        "The source folder and the disk must not be inside each other.",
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
