# Downloads Cleaner

[![tests](https://github.com/t605/DownloadsCleaner/actions/workflows/tests.yml/badge.svg)](https://github.com/t605/DownloadsCleaner/actions/workflows/tests.yml)

A small desktop program that puts a full downloads folder in order. It renames files to **Author. Title**,
finds duplicate videos and documents, sorts them into one folder per author, and copies to an external disk
whatever is not on it yet.

**Nothing on disk changes until you press a Confirm button.** Nothing is ever overwritten, and deleting
always means the Recycle Bin.

Windows 10/11 and Linux Mint. Interface in **English** (default), **Russian** and **Hebrew** (right to left).
Your files never leave the computer. Built with Claude Code.

![The Rename tab: the old name, the proposed name and a note for every file](docs/screenshots/rename.png)

- [What it does](#what-it-does)
- [Install](#install)
- [How to use](#how-to-use)
- [Read names from the videos](#read-names-from-the-videos)
- [The rules it follows](#the-rules-it-follows)
- [Languages](#languages)
- [Tests](#tests)
- [Run from source and build](#run-from-source-and-build)
- [What it cannot do](#what-it-cannot-do)
- [What is new](#what-is-new)
- [Licence](#licence)

## What it does

| Tab | What you see | What the Confirm button does |
| --- | --- | --- |
| **Rename** | *Before → After* for every file whose name can be improved. Any new name can be typed over. A button reads the names from the files themselves. | Renames the ticked files. |
| **Copies** | Which file goes and which stays, why, and at which minutes they differ. Unclear cases are listed separately. | Shows the list once more, then moves the ticked copies to the Recycle Bin. |
| **By folders** | Which files and course folders go into which author folder, and which files of one course go into one folder. | Moves them. |
| **No author** | Files with no known author. | Moves videos or PDFs into a separate folder. |
| **Summary** | Counts, everything skipped with the reason, and the log. | |
| **Copy to OnKey disk** | What the external disk (or any chosen folder) does not have yet. | Copies it and checks every copy. |

![The Copies tab: what goes to the Recycle Bin, what stays and why](docs/screenshots/copies.png)

![The By folders tab](docs/screenshots/folders.png)

It was made for folders of downloaded courses, books and lessons. Author recognition is tuned for Russian
and Latin names.

## Install

### Windows

1. Download `DownloadsCleaner-<version>-Setup.exe` from the Releases page.
2. Run it and press **Install**. No administrator rights and no Python are needed.
   The program is not code-signed, so Windows may show "Windows protected your PC": press **More info**,
   then **Run anyway**.
3. To remove it: **Settings > Apps > Installed apps > Downloads Cleaner**. Your settings and logs stay.

Without installing: unzip `DownloadsCleaner-<version>.zip` and run `DownloadsCleaner-<version>.exe`.

### Linux Mint (21 or newer) and Ubuntu

Unpack `DownloadsCleaner-<version>-Linux.tar.gz`, then install the package or run it in place. The first start
downloads the libraries, so it needs internet. Python 3.10 or newer is required.

```bash
sudo apt install ./DownloadsCleaner-Setup.deb   # install, then open it from the menu
bash run.sh                                     # or run without installing
```

The package is built and self-checked on Ubuntu by the automatic tests. Version 1.7.1 has not been tried by
hand on a Linux computer yet.

## How to use

1. Check the **Folder** field. On Windows it starts at `D:\Downloads`, on Linux at your Downloads folder.
   **Choose folder…** picks another one.
2. The program scans the folder as soon as it opens (**Scan**, Enter or F5 scan again). Scanning changes
   nothing. **Stop** interrupts long work, including the reading of the files.
   **No box is ticked by the program**: tick the rows you want. **Select all / Deselect all** above every
   list ticks or clears them all at once. It also ticks the rows marked **check**, so read the notes first.
   **Only new since the last run** is off too: tick it to see only the new files.
3. **Copies** first: check what goes and what stays, tick what you want to delete, press
   **Confirm deletion**. If Windows asks to delete a file *permanently*, answer **No**.
4. **Rename**: tick the rows to rename. Double-click a cell in the **After** column to correct a name
   (a row you typed yourself is ticked). Write `Author. Title` for a
   video or `Author - Title` for a PDF. Press **Confirm renaming**.
5. **By folders**: check the folders, tick the rows, press **Confirm sorting**. For a file marked
   "rename it first", use the **Rename** tab before you move it.
6. **No author**: **Videos → "Под вопросом"** or **PDF → "Книги для сортировки"**. These two folder names
   are Russian in every language, so that a second set of folders is never created.
7. **Summary**: what was done and what was skipped. The **Log** button at the top, available at any moment,
   opens everything this run did.

The note next to a row says what the program is not sure about. In a table, the arrow keys move and Space
ticks.

### Read names from the files

Files in the folders inside the chosen one get new names too, each in its own folder: nothing is moved out or
deleted there. **Select all** on the Rename tab ticks them as well.

Every file is offered a proper name. A PDF called by a hash or one Latin word takes the heading of its first
page. When that is not enough, the program opens the file itself after the scan (the **Read names from the
files** button on the Rename tab does the same after you pressed Stop or said no to the download; with rows
ticked it reads just those files, also ones read before):

- a **scanned PDF**: it reads the text on the picture of the first pages (Tesseract, Russian and English);
- a **video** whose name does not say what it is (`webinar 2846281.mp4`, one Latin word, only a person and a
  date): it reads the text on a few pictures, then listens (Whisper, "small" model): first for a phrase such
  as "тема вебинара ...", and if no topic is said, for the words spoken again and again.

Each name appears as soon as its file is read, with a note saying where it came from: check it, correct it,
then tick it. Hover over the row, or open the **Summary** tab, to see what was read. A copy gets a name too,
with a number; what to do with it is decided on the **Copies** tab.

The first time, it downloads the models once (about 490 MB, from GitHub and Hugging Face). Everything is
then done on your computer. **Stop** keeps what was already read, and a file is not read twice. Listening
takes about half a minute for each minute of speech, so a big folder takes long.

It cannot understand a video. Small or handwritten text and speech over music are not read, and a name made
from repeated words is only a hint. If nothing at all is found, the **After** cell stays empty.

### Copy to an OnKey disk

Connect the disk, press **Copy to OnKey disk**, choose the source folder and the disk, press **Scan**,
then **Confirm copying**. Subfolders are copied too and the source is never changed.

- A file with the same name, size and date is already there. If only the date differs, the contents are compared.
- The same content under another name is not copied again.
- A different file with the same name stays as it is and is reported.
- On a FAT32 disk, files over 4 GB are reported instead of copied.
- Each copy is read back and compared with the original. An interrupted copy leaves no half file.

## The rules it follows

### Names written out

- A shortened word (`крепк.`, `орг-ма`) becomes the full one only when another name in the folder, or the text
  and speech of the file itself, says which word it is. Otherwise it stays, and the note says so.
- A slip of the keyboard is corrected when exactly one word fits. A short day mark (`д.2`) becomes `День 2`.
- Numbered files whose names differ only in such ways get one and the same name. A day, a part or a lesson
  follows the title: `Title. День 2`.
- The folder of a course says how its shortened names read, and no second folder is offered for a course
  that has one.
- A name that already says what the file is about is tidied (one dot before the extension, no time of a
  webinar or web-page leftovers) and never replaced by a title read from the file.
- All of these are suggestions: nothing is renamed without a tick.

### Large folders

The first run reads every video that has to be compared, which takes long on hundreds of gigabytes. What was
found out is kept, so a stopped or repeated run does not read those files again. Full fingerprints are taken
only of files whose sizes match.

### Where the author and title come from

1. The chosen folder, when it carries one author's surname: that word in a name is the author.
2. The file name: `Author. Title`, `Author - Title`, `Title - Name Surname` or `Title (Name Surname)`.
   In a video name, a person's name before the first `. ` is the author.
3. For a PDF, then its Author field and its first pages.
4. The name of an author folder that already exists, found anywhere in the file name. A two-letter
   surname counts only as the first word, capitalised.

Guesses (an author read from the text of a PDF, or a single word that may be an adjective) are marked
**check**.

### When a file counts as a copy

| Case | Condition | What is kept |
| --- | --- | --- |
| Exact copy | Same size and same MD5. Compared once more just before deleting. | The clearest, oldest name. |
| Same data | Identical video and sound data, only the labels differ. With different subtitles or attachments both are kept. | The clearest, oldest name. |
| Already filed | Same size and MD5 as a file in one of the subfolders. | The file in the subfolder. |
| One recording, encoded again or saved twice | Of one length: **the whole sound** of one file is found in the other, ten seconds at a time, and a picture every minute matches. | **The smaller file**, when it is complete. |
| A copy that was cut off | One file is shorter, and everything in it is in the longer one. Found by equal titles or by the same sound at one place. | The longer, complete file. |

Nothing else proves a copy: not the name, not the day number in it, not the length. Silent videos are never offered.

- **The whole comparison** runs after the tables are shown and can take several minutes for one pair of long
  recordings. **Stop** keeps what is already compared; the next scan does the rest.
- **Differences are shown by their time.** Where a stretch of a few minutes differs, the pair is still listed,
  with the minutes; **Show the differences** opens a short piece of either file at that place. The program does
  not decide whether a difference matters. "Select all" leaves such pairs unticked.
- Differences shorter than about a second can go unnoticed, and a picture is compared only once a minute.
- The file that stays must have sound, no fewer sound tracks, the same subtitles, and must not be cut off or holed.
- **A list first.** "Confirm deletion" opens a list of exactly what would go, what stays, how it was checked and
  what differs. Nothing is sent to the Recycle Bin until the button in that list is pressed; rows can be unticked.
- Copies that lie in subfolders are listed too, and one of them always stays.
- When the file that stays has the worse name or place, it takes those of the one that went. The list says so
  beforehand. Nothing is ever overwritten.

Other alike pairs are listed with the reason why both stay. Empty files, and videos and PDFs that do not open,
are marked at the top of the **Rename** table.

### Sorting into folders

- One folder per surname. An existing author folder is used.
- Two people with the same surname and different first names get separate folders.
- Course folders (`Surname - Course name`) are moved only when the same author has two or more of them.
- A link or junction to another place is never used as a target.
- A file is never offered the folder it already lies in: in an author's own folder, nothing goes into one more.
- Two or more numbered files of one course ("День 1", "2-й день", "д.3", "Часть 4") are offered one folder with
  the course's title. Inside a folder, that new folder is made within it.

### What is never touched

Files in subfolders are renamed where they lie and never sorted by author; only the files of one course
can go into a folder of their own inside the same subfolder, and only a proven copy can be deleted there, after
it was ticked and confirmed in the list. Hidden and system files and folders, Coursera files, `.exe` files,
shortcuts, saved web pages (`*_files` folders), `desktop.ini`, `~$` files, `*_links_*.txt` and unfinished downloads.

In **Settings** you can add your own:

- **Never touch**: part of a name, or a mask like `*.zip`. Such files are not renamed, moved or deleted,
  and neither is a file whose new name or author would match.
- **Do not sort into folders**: these stay where they are. They can still be renamed, and copies of them
  are still offered for deletion.

## Languages

Pick English, Russian or Hebrew in the list at the top of the window or in the setup window. The choice is
remembered. Changing it clears the tables, so press **Scan** again. The messages of the Linux launcher
follow the system language.

![The program in Hebrew, right to left](docs/screenshots/hebrew.png)

## Where it keeps its data

Settings, the date of the last run and the logs are in `%LOCALAPPDATA%\DownloadsCleaner`
(Linux: `~/.local/share/DownloadsCleaner`). The log of each run, `logs\run-<date>-<time>-<number>.txt`,
holds every step, every proposed name, every action and every error with the place it happened. It contains
the names of your files, stays on your computer and is never sent anywhere. A damaged settings file is kept as `settings.json.bad` and
the program tells you.

## Tests

All tests use small made-up files in temporary folders. They never touch your files or the real Recycle Bin.
GitHub Actions runs them for every pull request.

| ID | What is checked | Where |
| --- | --- | --- |
| A-01 | Names, authors, duplicates, sorting, disk copy, install logic | Windows, Linux |
| A-02 | A scan shows *before → after*, also for hundreds of files | Windows, Linux |
| A-03 | Nothing changes without a Confirm button | Windows, Linux |
| A-04 | Renaming, typed names, no overwriting | Windows, Linux |
| A-05 | Duplicates: look-alike titles, cut-off files, changed files, unticked rows | Windows, Linux |
| A-06 | Sorting, exclusions, same surnames, links to other folders | Windows, Linux |
| A-07 | Disk copy: source untouched, conflicts, Stop, unplugged disk | Windows, Linux |
| A-08 | "Only new since the last run" | Windows, Linux |
| A-09 | Three languages, English by default, the choice is saved | Windows, Linux |
| A-10 | Hebrew is right to left | Windows, Linux |
| A-11 | Every text exists in all three languages | Windows, Linux |
| A-12 | Empty folder, broken files, damaged settings, full disk | Windows, Linux |
| A-13 | No e-mail addresses, user folders, keys or personal files in the repository | Windows, Linux |
| A-14 | The `.exe` builds and passes its own check | Windows |
| A-15 | The Setup file installs, starts and removes itself | Windows |
| A-16 | The Linux package installs with `apt`, starts and is removed | Linux |
| A-17 | The built program downloads the models and reads text and speech | Windows |

## Run from source and build

On Windows, `DownloadsCleaner.bat` finds Python, installs the libraries into a private environment and
starts the program. On Linux, `bash linux/run.sh`. By hand:

```bash
pip install -r requirements.txt
python main.py
python -m unittest discover -s tests -t .       # all tests
python tools/make_test_folder.py <empty folder>   # a made-up folder to try the program on
```

A built program checks itself with `DownloadsCleaner.exe --selftest` (exit code 0).
`--install --quiet` and `--uninstall --quiet` install and remove it without windows.
`build.bat` runs the tests and builds `DownloadsCleaner-<version>-Setup.exe`, `DownloadsCleaner-<version>.zip`\nand the Linux package. Ready files of older versions in the release folder go to the Recycle Bin.

```text
core/     names, metadata, duplicates, sorting, copying, settings, translations
ui/       the windows and the Dark SaaS Glass look
tests/    the automatic tests
tools/    icon, Linux package, test folder
linux/    the launcher for Linux
```

## What it cannot do

It does not understand videos or documents: see [Read names from the files](#read-names-from-the-files)
for what it can and cannot find there. When a name says nothing and nothing was found, the **After** cell
stays empty and the note says so.

## What is new

**1.7.1**

- Shortened words are written out by what stands beside them ("оздор.", "позв.", "кот."), in the form the
  sentence asks for; a name starts with a capital letter; a series written as its initials gets its full title.
  Codes that no other name explains stay and are pointed out.
- The scan no longer stops with "list index out of range", and one file or check that fails does not stop
  the rest: the window says which part was not done.
- Every run has its own log of everything the program did; the **Log** button opens it.
- A meaningful name is tidied and written out, never replaced by a title read from the video.
- Recordings are compared **from start to end** (the whole sound, a picture every minute) before either is
  offered for deletion. Earlier versions compared eight short samples and could miss minutes that differ.
- The minutes that differ are shown, and either file can be opened there.
- A list of what will go is shown before anything goes to the Recycle Bin; copies in subfolders are included.
- A smaller copy takes the better name and place. Cut-off copies are found. Empty files and files that do not
  open are marked.
- Exactly one dot before the extension; the day follows the title as `День N`.
- The author's own folder, initials and course folders are understood; a series gets one title.
- Letters saved as two signs (`й`) are no longer "corrected".

**1.6.1**

- A waiting screen, an advert or a sentence cut in the middle is no longer offered as a video's title.
- When the first pictures give no sure title, the program looks further into the recording and listens for
  the announced topic. Reading such a video takes longer.
- Stray signs that text recognition finds in a picture never get into a name.
- Videos and scanned PDFs read by 1.6.0 are read again.
- Files of one course are offered one folder, however the day is written; an author's own folder is no longer
  offered to the files that are already in it.
- Videos of one length are compared by their sound and pictures, so the program says whether they are one
  recording. Identical files in different folders are shown.
- Codes such as `&quot;` leave the names, and a drive without a Recycle Bin is announced.
- Names shortened or misspelt by hand are written out, when another name in the folder or the file itself
  confirms the words; what cannot be confirmed is pointed out. The days of one course get one name.
- Recordings in folders inside are compared too. What was already compared is kept for the next run.

**1.6.0**

- Files in the folders inside the chosen one are renamed too, where they lie.
- Tick any video or PDF and the **Read names from the files** button reads it, also again. The button is no
  longer greyed out.
- Names that a browser gives by itself, such as `videoplayback`, are read without asking.

**1.5.0**

- A proper name is offered for every file, also for a copy.
- PDF files named by a hash or one word take the heading of their first page; scanned pages are read too.
- More videos are read, and when no topic is announced, the words said most often are offered.
- Fixed: a person's site in a name, a title cut off after a short word, noise read as a speaker's name.
- Each name appears as soon as its file is read, and large folders are much faster.

**1.4.2**

- The version is part of the name of every ready file, so that you can tell which one you have.
- The build moves ready files of older versions to the Recycle Bin.
- The build no longer fails its text recognition test on a computer where the program was already used.

**1.4.1**

- Every box starts unticked, on every tab: the program only suggests, you tick. This includes **Only new
  since the last run**.

**1.4.0**

- **Select all / Deselect all** above every list with ticks, so that picking one file out of many is quick.

**1.3.1**

- Russian titles typed in Latin letters are offered in Russian (`aptechka` becomes `Аптечка`, `dyhanie i son`
  becomes `Дыхание и сон`): from the words inside the file where they are found, otherwise from a Russian word
  list. English titles are kept. A name made from the letters alone is not ticked.

**1.3.0**

- The program scans your folder as soon as it opens. Nothing is changed without your confirm button.
- **Read names from the videos:** text on the pictures and speech, on your computer, for videos with unclear
  or webinar names.
- A top-level file that is already in one of the folders (same MD5) is shown on the Copies tab.

**1.2.1**

- Webinar recordings: a two-letter surname at the start of a name finds its author folder, and a name that
  says nothing is marked for you to type instead of being offered unchanged.
- Brackets at the end of a title are kept when the author is taken out of a file name.

**1.2.0**

- Safer duplicate search: titles must match exactly, a cut-off file is never the one that stays, exact
  copies and both files of a pair are checked again before deleting.
- A **Stop** button, progress by size while copying, and clear messages when something fails.
- Damaged settings are kept and reported instead of silently replaced by empty ones.
- Separate folders for different people with the same surname.
- Keyboard use, focus outlines, and fixes to the Hebrew and English texts.
- Automatic tests on Windows and Linux.

## Licence

The source code is under the [MIT licence](LICENSE).

The Windows files also contain Qt, FFmpeg with x264 and x265, and other libraries. Because of the GPL parts,
each Windows file as a whole is distributed under the
[GNU GPL version 3](licenses/GPL-3.0.txt). The libraries, their licences and where to get their source code
are listed in [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt).
