# Downloads Cleaner

Puts a downloads folder in order: renames files to "Author. Title", finds duplicate videos and documents,
sorts them into one folder per author, and copies to an external disk whatever is not on it yet.
**Nothing changes until you press a Confirm button.**

Windows and Linux Mint. Interface in English (default), Russian and Hebrew (right to left).

Built with Claude Code.

## What it does

- **Rename:** reads the author and title from the file name or from the PDF, and shows *Before → After*. You can edit any name.
- **Copies:** finds exact copies, videos with the same picture and sound, and the same video in two qualities.
  Only proven copies are offered for deletion, and they go to the Recycle Bin. Unclear cases are listed and left alone.
- **By folders:** moves files and course folders into a folder per author.
- **No author:** files without a known author can be moved into separate folders.
- **Copy to OnKey disk:** copies what the disk (or any chosen folder) does not have yet. Nothing on the disk is overwritten.
- **Summary and log:** what was done, what was skipped and why.

It was made for folders of downloaded courses with Russian names. Author recognition is tuned for Russian and Latin names.

## Install

### Windows

1. Download `DownloadsCleaner-Setup.exe` from the Releases page.
2. Run it and press **Install**. No administrator rights and no Python are needed.
   If Windows shows "Windows protected your PC", press **More info**, then **Run anyway**
   (the program is not code-signed).
3. To remove it: **Settings > Apps > Installed apps > Downloads Cleaner**.

Without installing: unzip `DownloadsCleaner.zip` and run `DownloadsCleaner.exe`.

### Linux Mint

Unpack `DownloadsCleaner-Linux.tar.gz`, then either install the package or run it in place
(the first start downloads the libraries, so internet is needed):

```bash
sudo apt install ./DownloadsCleaner-Setup.deb   # install, then open it from the menu
bash run.sh                                     # or run without installing
```

The Linux build of version 1.1.0 has not been tried on a Linux computer yet (version 1.0.1 was checked on Ubuntu 24.04).

## How to use

1. Check the **Folder** field (on Windows it starts at `D:\Downloads`; on Linux at your Downloads folder).
   Use **Choose folder…** for another one.
2. Press **Scan**. Scanning changes nothing.
3. **Copies** tab: check what is deleted and what stays, untick what you want to keep, press **Confirm deleting**.
   If Windows asks to delete a file *permanently*, answer **No**.
4. **Rename** tab: double-click a cell in the **After** column to correct a name. Write `Author. Title` for a video
   or `Author - Title` for a PDF. Press **Confirm renaming**.
5. **By folders** tab: check the folders and press **Confirm sorting**.
6. **No author** tab: **Videos → "Под вопросом"** or **PDF → "Книги для сортировки"**. These two folder names are
   Russian in every language, so that a second set of folders is never created.
7. **Summary** tab: the counts and the reasons for anything skipped. **Open the log** shows every action.

### Copy to an OnKey disk

Connect the disk, press **Copy to OnKey disk** at the top, choose the source folder and the disk,
press **Scan**, then **Confirm copying**. Subfolders are copied too. The source is not changed.

### Settings

- **Never touch:** files and folders the program skips (part of a name, or a mask like `*.zip`).
- **Do not sort into folders:** files that stay where they are.

Always skipped: Coursera files, `.exe` files, `desktop.ini` and unfinished downloads.

### Language

Pick it in the list at the top of the window or in the setup window. It is remembered.
Changing it clears the tables, so press **Scan** again. The messages of the Linux launcher follow the system language.

## What it cannot do

It does not listen to speech or look at video frames. For a video named with random letters and digits, or
transliterated, the author is usually "not found": type the name yourself. Copies are searched only at the top level
of the folder, not inside the author folders.

## Where it keeps its data

Settings, the date of the last run and the logs: `%LOCALAPPDATA%\DownloadsCleaner`
(Linux: `~/.local/share/DownloadsCleaner`). Nothing is sent anywhere.

## Run from source, test, build

On Windows, `DownloadsCleaner.bat` finds Python, installs the libraries and starts the program.
On Linux, `bash linux/run.sh`. By hand:

```bash
pip install -r requirements.txt
python main.py
python -m unittest discover -s tests -t .       # tests, on made-up files only
python tools/make_test_folder.py <empty folder>   # a folder to try the program on
```

The tests cover names and authors, duplicates, sorting, copying, the window in the English default,
a rename in the Hebrew window, and that every text has all three translations.
A built program checks itself with `DownloadsCleaner.exe --selftest` (exit code 0).
`build.bat` runs the tests and builds the Windows files and the Linux package.

## Licence

[MIT](LICENSE). The libraries it uses keep their own licences: [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt).
