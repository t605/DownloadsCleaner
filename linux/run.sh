#!/bin/bash
# DownloadsCleaner - launcher for Linux Mint / Ubuntu (bash run.sh).
# First run: installs what is missing (asks for your password), then makes its own
# Python environment. Later runs: just starts the program.

HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DATA/DownloadsCleaner"
VENV="$APP/venv"
STAMP="$APP/installed-requirements.txt"

fail() {
    echo
    echo "ОШИБКА: $*"
    command -v zenity >/dev/null 2>&1 && zenity --error --no-wrap --text="$*" 2>/dev/null
    [ -t 0 ] && read -r -p "Нажмите Enter, чтобы закрыть..." _
    exit 1
}

need=()
if ! command -v python3 >/dev/null 2>&1; then
    need=(python3 python3-venv)
else
    python3 -c 'import ensurepip, venv' >/dev/null 2>&1 || need+=(python3-venv)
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
    [ -t 0 ] || fail "Первый запуск: откройте терминал в папке программы и выполните:  bash run.sh"
    echo "Не хватает частей системы: ${need[*]}"
    echo "Они ставятся один раз, с вашим паролем."
    sudo apt-get install -y "${need[@]}" || fail "Не удалось установить: ${need[*]}"
fi

python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1 ||
    fail "Нужен Python 3.10 или новее (Linux Mint 21 или новее)."

mkdir -p "$APP" || fail "Не могу создать папку $APP"

prepare() {
    python3 -m venv --clear "$VENV" &&
        "$VENV/bin/python" -m pip install --quiet -r "$HERE/requirements.txt" &&
        cp "$HERE/requirements.txt" "$STAMP"
}

if ! cmp -s "$HERE/requirements.txt" "$STAMP" || ! "$VENV/bin/python" -c 'import PySide6.QtWidgets, av, pypdf, send2trash' >/dev/null 2>&1; then
    rm -f "$STAMP"
    echo "Первый запуск: готовлю программу (нужен интернет, несколько минут)..."
    if [ ! -t 0 ] && command -v zenity >/dev/null 2>&1; then
        # started from the menu: show that something is happening
        prepare 2>&1 | zenity --progress --pulsate --auto-close --no-cancel \
            --title="Очистка загрузок" --text="Первый запуск: скачиваю библиотеки..." 2>/dev/null
    else
        prepare
    fi
    [ -f "$STAMP" ] || fail "Не удалось подготовить программу. Проверьте интернет и запустите снова."
fi

exec "$VENV/bin/python" -B "$HERE/main.py" "$@"
