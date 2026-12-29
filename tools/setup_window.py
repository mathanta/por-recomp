#!/usr/bin/env python3
"""The Linux setup window (the Windows one is setup.ps1). setup.sh opens it."""
import os, pathlib, re, shlex, shutil, signal, subprocess, sys, tkinter as tk
from tkinter import filedialog, messagebox, ttk
from build import find_compiler

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOG = ROOT / 'setup.log'
GAME = ROOT / 'play' / 'PathOfRadiance'
# Package lists for the three common families; the first package manager found is used.
INSTALL = {
    'apt-get': 'apt-get update && apt-get install -y git cmake ninja-build g++ g++-14 python3-venv pkg-config libvulkan1 '
               'libx11-dev libxext-dev libxrandr-dev libxcursor-dev libxi-dev libxfixes-dev libxss-dev libxtst-dev libwayland-dev libxkbcommon-dev '
               'libasound2-dev libpulse-dev libudev-dev libdbus-1-dev libgl-dev libcurl4-openssl-dev libssl-dev zlib1g-dev libpng-dev',
    'dnf': 'dnf install -y git cmake ninja-build gcc-c++ python3 pkgconf vulkan-loader libX11-devel libXext-devel '
           'libXrandr-devel libXcursor-devel libXi-devel libXfixes-devel libXScrnSaver-devel libXtst-devel wayland-devel libxkbcommon-devel alsa-lib-devel '
           'pulseaudio-libs-devel systemd-devel dbus-devel mesa-libGL-devel libcurl-devel openssl-devel zlib-devel libpng-devel',
    'pacman': 'pacman -S --needed --noconfirm git cmake ninja gcc python pkgconf vulkan-icd-loader libx11 libxext '
              'libxrandr libxcursor libxi libxfixes libxss libxtst wayland libxkbcommon alsa-lib libpulse dbus mesa curl openssl zlib libpng',
}


def missing_tools():
    missing = [t for t in ('git', 'cmake', 'ninja') if not shutil.which(t)]
    if not find_compiler():
        missing.append('GCC 14 or newer')
    try:
        import ensurepip, venv  # noqa: F401
    except ImportError:
        missing.append('Python venv')
    return missing


class Window:
    def __init__(self, root):
        self.root, self.build, self.install = root, None, None
        root.title('Path of Radiance PC Setup')
        frame = ttk.Frame(root, padding=16)
        frame.grid(sticky='nsew')
        root.columnconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.disc, self.tools, self.status = tk.StringVar(), tk.StringVar(), tk.StringVar(value='Not started.')
        self.shortcut, self.fullscreen = tk.BooleanVar(value=True), tk.BooleanVar(value=True)
        row = iter(range(20))

        def put(widget, column=0, at=None, **options):
            at = next(row) if at is None else at
            widget.grid(row=at, column=column, sticky=options.pop('sticky', 'w'), pady=3, **options)
            return at

        put(ttk.Label(frame, text='1. Your disc file (USA version: .iso, .rvz, .ciso or .gcm)'))
        at = put(ttk.Entry(frame, textvariable=self.disc, width=62), sticky='ew')
        put(ttk.Button(frame, text='Browse...', command=self.browse), 1, at, padx=(8, 0))
        put(ttk.Label(frame, text='2. Build tools'))
        at = put(ttk.Label(frame, textvariable=self.tools, wraplength=430))
        self.install_button = ttk.Button(frame, text='Install', command=self.install_tools)
        put(self.install_button, 1, at, padx=(8, 0))
        put(ttk.Label(frame, text='3. Build the game'))
        self.build_button = ttk.Button(frame, text='Build', command=self.start_build)
        put(self.build_button)
        self.bar = ttk.Progressbar(frame, maximum=13)
        put(self.bar, sticky='ew', columnspan=2)
        at = put(ttk.Label(frame, textvariable=self.status, wraplength=430))
        put(ttk.Button(frame, text='Show log', command=self.show_log), 1, at, padx=(8, 0))
        put(ttk.Label(frame, text='4. Options'))
        put(ttk.Checkbutton(frame, text='Add it to the applications menu', variable=self.shortcut))
        put(ttk.Checkbutton(frame, text='Start in fullscreen', variable=self.fullscreen))
        self.play_button = ttk.Button(frame, text='Play', command=self.play)
        put(self.play_button, sticky='ew', columnspan=2)
        put(ttk.Label(frame, wraplength=520, foreground='gray',
                      text='Made with NWiiRecomp by Volodymyr Vovchok (BlackLine Interactive), non-commercial use only, '
                           'and Aurora by Luke Street. No game files are included. Not affiliated with or endorsed by '
                           'Nintendo or Intelligent Systems.'), columnspan=2)
        self.disc.trace_add('write', lambda *_: self.update())
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.update()
        self.tick()

    def update(self):
        missing = missing_tools()
        self.tools.set(f"Missing: {', '.join(missing)}" if missing else 'All installed.')
        busy = self.build or self.install
        self.install_button.state(['!disabled' if missing and not busy else 'disabled'])
        self.build_button.state(['!disabled' if not missing and not busy and self.disc.get() else 'disabled'])
        self.play_button.state(['!disabled' if not self.build and GAME.exists() else 'disabled'])

    def browse(self):
        name = filedialog.askopenfilename(filetypes=[('GameCube disc', '*.iso *.rvz *.ciso *.gcm *.wia *.gcz'), ('All files', '*')])
        if name:
            self.disc.set(name)

    def install_tools(self):
        manager = next((m for m in INSTALL if shutil.which(m)), None)
        if not manager or not shutil.which('pkexec'):
            command = f"sudo sh -c {shlex.quote(INSTALL[manager])}" if manager else 'git, cmake, ninja, GCC 14'
            messagebox.showinfo('Install these yourself', command)
            return
        with open(ROOT / 'install.log', 'w') as log:
            self.install = subprocess.Popen(['pkexec', 'sh', '-c', INSTALL[manager]], stdout=log, stderr=subprocess.STDOUT)
        self.status.set('Installing the build tools...')
        self.update()

    def start_build(self):
        disc = self.disc.get().strip().strip('"\'')
        if not os.path.isfile(disc):
            self.status.set('That disc file was not found.')
            return
        with open(LOG, 'w') as log:
            self.build = subprocess.Popen([sys.executable, '-u', str(ROOT / 'tools' / 'build.py'), disc],
                                          stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        self.bar['value'] = 0
        self.status.set('Starting...')
        self.update()

    def show_log(self):
        if LOG.exists():
            subprocess.Popen(['xdg-open', str(LOG)])

    def tick(self):
        if self.install and self.install.poll() is not None:
            self.status.set('Installed.' if self.install.returncode == 0 else 'Installing failed. See install.log.')
            self.install = None
            self.update()
        if self.build:
            text = LOG.read_text(errors='replace')
            steps = re.findall(r'^STEP (\d+)/\d+: (.*)', text, re.M)
            if steps:
                self.bar['value'] = int(steps[-1][0]) - 1
                self.status.set(steps[-1][1])
            if self.build.poll() is not None:
                if self.build.returncode == 0:
                    self.bar['value'] = 13
                    self.status.set('Built. Press Play.')
                else:
                    problems = re.findall(r'^ERROR: (.*)', text, re.M)
                    self.status.set('Failed: ' + problems[-1] if problems else 'Failed. See the log.')
                self.build = None
                self.update()
        self.root.after(1000, self.tick)

    def play(self):
        settings = ROOT / 'play' / 'por-settings.ini'
        lines = [l for l in settings.read_text().splitlines() if not l.startswith('fullscreen=')] if settings.exists() else []
        settings.write_text('\n'.join(lines + [f'fullscreen={int(self.fullscreen.get())}']) + '\n')
        if self.shortcut.get():
            entry = pathlib.Path.home() / '.local' / 'share' / 'applications' / 'path-of-radiance.desktop'
            entry.parent.mkdir(parents=True, exist_ok=True)
            entry.write_text('[Desktop Entry]\nType=Application\nName=Path of Radiance\nCategories=Game;\n'
                             f'Exec="{GAME}" "{ROOT / "game"}"\nPath={GAME.parent}\n')
        subprocess.Popen([str(GAME), str(ROOT / 'game')], cwd=GAME.parent, start_new_session=True)
        self.close()

    def close(self):
        if self.build and self.build.poll() is None:
            os.killpg(self.build.pid, signal.SIGTERM)
        self.root.destroy()


if __name__ == '__main__':
    window = tk.Tk()
    Window(window)
    window.mainloop()
