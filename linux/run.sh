#!/bin/bash
# DownloadsCleaner - launcher for Linux Mint / Ubuntu (bash run.sh).
# First run: installs what is missing (asks for your password), then makes its own
# Python environment. Later runs: just starts the program.

HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
[ -f "$HERE/main.py" ] || HERE="$(dirname "$HERE")"   # in the source folder this file is in linux/
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DATA/DownloadsCleaner"
VENV="$APP/venv"
STAMP="$APP/installed-requirements.txt"

# the launcher speaks the language of the system: English, Russian or Hebrew
say() {
    case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in
        ru*) printf '%s' "$2" ;;
        he*|iw*) printf '%s' "$3" ;;
        *) printf '%s' "$1" ;;
    esac
}

fail() {
    echo
    echo "$(say ERROR ОШИБКА שגיאה): $*"
    command -v zenity >/dev/null 2>&1 && zenity --error --no-wrap --text="$*" 2>/dev/null
    [ -t 0 ] && read -r -p "$(say "Press Enter to close..." "Нажмите Enter, чтобы закрыть..." "לחצו Enter לסגירה...")" _
    exit 1
}

need=()
if ! command -v python3 >/dev/null 2>&1; then
    need=(python3 python3-venv)
else
    python3 -I -c 'import ensurepip, venv' >/dev/null 2>&1 || need+=(python3-venv)
fi
# system files the window library needs: "file:package"
PATH="$PATH:/sbin:/usr/sbin"
for pair in libxcb-cursor.so.0:libxcb-cursor0 libxcb-icccm.so.4:libxcb-icccm4 \
            libxcb-keysyms.so.1:libxcb-keysyms1 libxcb-image.so.0:libxcb-image0 \
            libxcb-render-util.so.0:libxcb-render-util0 libxcb-shape.so.0:libxcb-shape0 \
            libxcb-xkb.so.1:libxcb-xkb1 libxkbcommon-x11.so.0:libxkbcommon-x11-0 \
            libEGL.so.1:libegl1 libGL.so.1:libgl1; do
    ldconfig -p 2>/dev/null | grep -qF "${pair%:*}" || need+=("${pair#*:}")
done

if [ ${#need[@]} -gt 0 ]; then
    [ -t 0 ] || fail "$(say "First start: open a terminal in the program folder and run:  bash run.sh" "Первый запуск: откройте терминал в папке программы и выполните:  bash run.sh" "הפעלה ראשונה: פתחו מסוף בתיקיית התוכנה והריצו:  bash run.sh")"
    echo "$(say "Missing system parts" "Не хватает частей системы" "חסרים רכיבי מערכת"): ${need[*]}"
    say "They are installed once, with your password." "Они ставятся один раз, с вашим паролем." "הם מותקנים פעם אחת, עם הסיסמה שלכם."; echo
    sudo apt-get install -y "${need[@]}" || fail "$(say "Could not install" "Не удалось установить" "ההתקנה נכשלה"): ${need[*]}"
fi

python3 -I -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1 ||
    fail "$(say "Python 3.10 or newer is needed (Linux Mint 21 or newer)." "Нужен Python 3.10 или новее (Linux Mint 21 или новее)." "נדרש Python 3.10 ומעלה (Linux Mint 21 ומעלה).")"

mkdir -p "$APP" || fail "$(say "Cannot create the folder" "Не могу создать папку" "אי אפשר ליצור את התיקייה") $APP"

prepare() {
    python3 -m venv --clear "$VENV" &&
        "$VENV/bin/python" -m pip install --quiet -r "$HERE/requirements.txt" &&
        cp "$HERE/requirements.txt" "$STAMP"
}

if ! cmp -s "$HERE/requirements.txt" "$STAMP" || ! "$VENV/bin/python" -I -c 'import PySide6.QtWidgets, av, pypdf, send2trash, tesserocr, faster_whisper, wordfreq' >/dev/null 2>&1; then
    rm -f "$STAMP"
    say "First start: preparing the program (needs internet, a few minutes)..." "Первый запуск: готовлю программу (нужен интернет, несколько минут)..." "הפעלה ראשונה: מכין את התוכנה (דרוש אינטרנט, כמה דקות)..."; echo
    if [ ! -t 0 ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v zenity >/dev/null 2>&1; then
        # started from the menu: show that something is happening
        prepare 2>&1 | zenity --progress --pulsate --auto-close --no-cancel \
            --title="$(say "Downloads Cleaner" "Очистка загрузок" "ניקוי הורדות")" \
            --text="$(say "First start: downloading libraries..." "Первый запуск: скачиваю библиотеки..." "הפעלה ראשונה: מוריד ספריות...")" 2>/dev/null
    else
        prepare
    fi
    [ -f "$STAMP" ] || fail "$(say "Could not prepare the program. Check the internet and start again." "Не удалось подготовить программу. Проверьте интернет и запустите снова." "לא הצלחנו להכין את התוכנה. בדקו את האינטרנט והפעילו שוב.")"
fi

cd "$HERE" || fail "$(say "Cannot open the program folder" "Не могу открыть папку программы" "אי אפשר לפתוח את תיקיית התוכנה")"
exec "$VENV/bin/python" -B "$HERE/main.py" "$@"
