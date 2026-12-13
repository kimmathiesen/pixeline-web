"""Game picker shown in the Selkies stream. Unpacks the ISOs from /isos into /config/games the
first time, then starts the chosen game under Wine on its own 16-bit Xephyr screen and comes
back when the game quits."""
import os, re, subprocess, threading, time
import tkinter as tk

ISO_DIR = os.environ.get('ISO_DIR', '/isos')
GAMES = '/config/games'
SIZE = os.environ.get('GAME_SIZE', '800x600')
WINE_ENV = dict(os.environ, WINEPREFIX='/config/.wine', WINEDEBUG='-all',
                WINEDLLOVERRIDES='mscoree,mshtml=')
RED, YELLOW = '#c8102e', '#ffd800'


def slugify(s):
    s = s.lower().replace('æ', 'ae').replace('ø', 'oe').replace('å', 'aa')
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def title_of(iso):
    t = re.sub(r'^Pixelines?\s*(-\s*)?', '', os.path.splitext(iso)[0])
    return t[:1].upper() + t[1:]


def find_exe(folder):
    for d, _, files in sorted(os.walk(folder)):
        if d.count(os.sep) - folder.count(os.sep) > 1:
            continue
        for f in sorted(files):
            if f.lower().endswith('.exe') and not re.search(r'install|setup', f, re.I):
                return os.path.join(d, f)
    return None


def game_running(name):
    """True while the game process runs: Wine shows its Windows exe name as argv[0]. (Wine's
    explorer.exe keeps the name among its own arguments, so match argv[0] only.)"""
    for pid in os.listdir('/proc'):
        try:
            with open(f'/proc/{pid}/cmdline', 'rb') as f:
                if f.read().split(b'\0')[0].endswith(name.encode()):
                    return True
        except (OSError, ValueError):
            pass
    return False


class Launcher:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title('Pixeline')
        self.root.configure(bg='black')
        self.root.attributes('-fullscreen', True)
        self.status = tk.Label(self.root, text='', bg='black', fg='#aaa', font=('Liberation Sans', 14))
        self.grid = tk.Frame(self.root, bg='black')
        tk.Label(self.root, text='Pixeline', bg='black', fg=YELLOW,
                 font=('Liberation Sans', 30, 'bold')).pack(pady=(14, 6))
        self.grid.pack(expand=True, fill='both', padx=16, pady=6)
        self.status.pack(pady=6)
        threading.Thread(target=self.prepare, daemon=True).start()

    def prepare(self):
        os.makedirs(GAMES, exist_ok=True)
        if not os.path.isdir('/config/.wine'):
            self.say('Gør Wine klar …')
            subprocess.run(['wineboot', '-i'], env=dict(WINE_ENV, DISPLAY=':1'),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        games = []
        isos = sorted(f for f in os.listdir(ISO_DIR) if f.lower().endswith('.iso')) if os.path.isdir(ISO_DIR) else []
        for i, iso in enumerate(isos):
            dest = os.path.join(GAMES, slugify(os.path.splitext(iso)[0]))
            if not os.path.exists(dest + '.done'):
                self.say(f'Pakker spil ud ({i + 1}/{len(isos)}): {title_of(iso)} …')
                subprocess.run(['7z', 'x', '-y', '-o' + dest, os.path.join(ISO_DIR, iso)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                open(dest + '.done', 'w').close()
            exe = find_exe(dest)
            if exe:
                games.append((title_of(iso), exe))
        self.root.after(0, self.show, games)

    def say(self, text):
        self.root.after(0, lambda: self.status.config(text=text))

    def show(self, games):
        self.status.config(text='' if games else f'Ingen spil fundet. Læg ISO-filerne i mappen der er koblet til {ISO_DIR}.')
        for i, (title, exe) in enumerate(sorted(games)):
            b = tk.Button(self.grid, text=title, bg=RED, fg=YELLOW, activebackground='#e0283f',
                          activeforeground=YELLOW, font=('Liberation Sans', 18, 'bold'), relief='flat',
                          wraplength=340, command=lambda e=exe: self.play(e))
            b.grid(row=i // 2, column=i % 2, sticky='nsew', padx=6, pady=6)
        for c in range(2):
            self.grid.columnconfigure(c, weight=1)
        for r in range((len(games) + 1) // 2):
            self.grid.rowconfigure(r, weight=1)

    def play(self, exe):
        self.root.withdraw()
        threading.Thread(target=self.run_game, args=(exe,), daemon=True).start()

    def run_game(self, exe):
        xephyr = subprocess.Popen(['Xephyr', ':2', '-screen', SIZE + 'x16', '-fullscreen',
                                   '-no-host-grab', '-nolisten', 'tcp', '-title', 'Pixeline'],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            if os.path.exists('/tmp/.X11-unix/X2'):
                break
            time.sleep(0.1)
        env = dict(WINE_ENV, DISPLAY=':2')
        name = os.path.basename(exe)
        subprocess.Popen(['wine', 'explorer', '/desktop=pixeline,' + SIZE, name],
                         cwd=os.path.dirname(exe), env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # Wine's desktop window outlives the game, so wait for the game process itself
        started = time.time()
        seen = False
        while True:
            running = game_running(name)
            seen = seen or running
            if (seen and not running) or (not seen and time.time() - started > 120):
                break
            time.sleep(1)
        subprocess.run(['wineserver', '-k'], env=env)
        xephyr.terminate()
        xephyr.wait()
        self.root.after(0, self.root.deiconify)


if __name__ == '__main__':
    Launcher().root.mainloop()
