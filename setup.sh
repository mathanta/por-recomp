#!/bin/sh
# Opens the setup window on Linux. usage: ./setup.sh
here=$(dirname "$(readlink -f "$0")")
command -v python3 >/dev/null || { echo "Install Python 3 first."; exit 1; }
python3 -c 'import tkinter' 2>/dev/null || { echo "Install Tk for Python first (Ubuntu: sudo apt install python3-tk, Fedora: sudo dnf install python3-tkinter, Arch: sudo pacman -S tk)."; exit 1; }
exec python3 -B "$here/tools/setup_window.py"
