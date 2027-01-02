Downloads Cleaner (DownloadsCleaner), Version 1.7.0
Built with Claude Code.

CONTENTS
  1. What it does
  2. What you need
  3. Installation
  4. How to use
  5. Troubleshooting
  6. What it cannot do
  7. Files in this package

1. WHAT IT DOES
Puts your downloads folder in order: renames files to "Author. Title", finds copies, sorts files into a
folder per author, and copies to an external disk what is not on it yet.
Nothing changes until you press a Confirm button.
Languages: English (default), Russian, Hebrew. Pick one in the list at the top of the window.

2. WHAT YOU NEED
Windows 10 or 11. Python is not needed.
Linux Mint: internet for the first start (the libraries are downloaded).

3. INSTALLATION
Windows:
  a. Run DownloadsCleaner-<version>-Setup.exe and press Install.
     Icons appear on the desktop and in the Start menu.
     If Windows shows "Windows protected your PC", press "More info", then "Run anyway".
  b. To remove it: Settings > Apps > Installed apps > Downloads Cleaner.
Without installing: unzip DownloadsCleaner-<version>.zip into a folder of your own and run
DownloadsCleaner-<version>.exe.
Linux Mint: unpack DownloadsCleaner-<version>-Linux.tar.gz, open a terminal in the unpacked folder, then
  sudo apt install ./DownloadsCleaner-Setup.deb     (install, then open it from the menu)
  bash run.sh                                       (or run without installing)
Linux Mint 21 or newer (Python 3.10 or newer).
The Linux build of version 1.7.0 has not been tried by hand on a Linux computer yet.

4. HOW TO USE
  1. Check the "Folder" field (on Windows it starts at D:\Downloads). "Choose folder..." picks another one.
  2. Press "Scan". Scanning changes nothing. "Stop" interrupts long work.
     No box is ticked when a list appears: tick the rows you want, or use "Select all".
     "Select all" also ticks the rows marked "check", so read the notes first.
     "Only new since the last run" is off too: tick it to see only the new files.
  3. "Copies" tab: check what is deleted and what stays, tick what to delete, press "Confirm deletion".
     A list opens: what goes, what stays, how it was checked, what differs. Nothing is deleted until you
     press "Send to the Recycle Bin" there. If Windows asks to delete PERMANENTLY, answer "No".
     Before a recording is listed, it is compared from start to end; this takes several minutes for long
     ones and "Stop" keeps what is done. Where two copies differ, the minutes are shown, and "Show the
     differences" opens a piece of either file there. Differences under about a second can be missed.
     Copies in subfolders are listed too. A smaller copy takes the better name and place of the other.
  4. "Rename" tab: tick the rows to rename. Double-click a cell in "After" to correct a name. Write it as
     "Author. Title" (video) or "Author - Title" (PDF). Press "Confirm renaming".
  5. "By folders" tab: check the folders, tick the rows and press "Confirm sorting".
     Numbered files of one course are offered one folder with the course's title.
     Shortened or misspelt names are written out when the folder or the file confirms the words.
     A large folder takes long the first time; what was compared is kept for the next run.
  6. "No author" tab: use one of the two buttons to move these files into a separate folder.
     Until you press it, they stay where they are.
  7. "Summary" tab: what was done, what was skipped and why. The "Log" button at the top opens everything this run did.

Names from the files: every file is offered a proper name, a copy too. When the name does not say what is
inside, the program reads the file itself: the heading or the scanned first page of a PDF, the pictures and
the speech of a video. The first time it downloads the recognition models (about 490 MB); after that it
works without internet. Every such name is a suggestion without a tick: check it, then tick it. The same can
be started with the button "Read names from the files" on the "Rename" tab. With rows ticked, the button
reads just those files, also ones read before. Each name appears as soon as
its file is read; a big folder takes long, and "Stop" keeps what was already read.

Russian names typed in Latin letters: "aptechka" is offered as "Аптечка", "dyhanie i son" as
"Дыхание и сон". The words come from inside the file when they are there, otherwise the letters are turned
back into Russian with the help of a word list. English titles are kept. Check, then tick.

Select all / Deselect all: every list with ticks has this box above it. One click ticks the rows,
the next click clears them, so picking one file out of many takes two or three clicks. It leaves alone
rows that cannot be done (a file that already is on the disk, a copy that is to be sorted only after the
Copies tab) and
never touches the file that is kept on the Copies tab.

Copy to an OnKey disk: connect the disk, press "Copy to OnKey disk" at the top, choose the folder and the
disk, press "Scan", then "Confirm copying". Files are only copied. Nothing on the disk is overwritten.

Settings (button at the top): "Never touch" and "Do not sort into folders".
Always skipped: Coursera files, exe, shortcuts, desktop.ini, hidden files, unfinished downloads.

5. TROUBLESHOOTING
- "Folder not found": press "Choose folder..." and pick your downloads folder.
- Setup says it did not work: close the program and press Install again.
- The program's data (settings, date of the last run, logs): %LOCALAPPDATA%\DownloadsCleaner
  Linux: ~/.local/share/DownloadsCleaner

6. WHAT IT CANNOT DO
It does not understand a video: it takes the largest words on the screen, phrases such as "the topic of the
webinar is ...", or the words said again and again. Handwriting, small text and unclear speech are not read,
and the author is often not found. If nothing at all is found, the "After" cell stays empty.
In folders inside the chosen one, files are renamed, never deleted or moved out. Files of one course
can go into a folder of their own inside the same folder.

7. FILES IN THIS PACKAGE
  DownloadsCleaner-<version>.exe   the program
  README.txt               this file
  LICENSE                  licence of the program's source code (MIT)
  THIRD-PARTY-NOTICES.txt  the libraries inside and their licences
  licenses                 the full licence texts
