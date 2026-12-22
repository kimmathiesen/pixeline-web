"""Game picker shown in the Selkies stream. Unpacks the ISOs from /isos into /config/games the
first time, then starts the chosen game under Wine on its own 16-bit Xephyr screen and comes
back when the game quits."""
import glob, os, re, shutil, subprocess, threading, time
import tkinter as tk

ISO_DIR = os.environ.get('ISO_DIR', '/isos')
GAMES = '/config/games'
SIZE = os.environ.get('GAME_SIZE', '800x600')
WINE_ENV = dict(os.environ, WINEPREFIX='/config/.wine', WINEDEBUG='-all',
                WINEDLLOVERRIDES='mscoree,mshtml=')
RED, YELLOW = '#c8102e', '#ffd800'
TITLE = os.environ.get('TITLE', 'CD-skuffen')
KEEP_FLAG = '/tmp/keep-game'  # read by on-disconnect
DRIVE_C = '/config/.wine/drive_c'

# Games that need more than "start the first exe on the disc", keyed by slug. The disc is then
# also shown to Wine as CD-ROM drive D: (folder plus ISO, so the volume label is right).
#   exe     installed game, as a path under C:  (missing -> `copy` or `setup` first)
#   copy    (file pattern on the disc, folder under C:) pairs that install the game; exe last
#   dirs    empty folders under C: that the game expects
#   setup   original installer to run from D:
#   drives  drive letters that show the disc (default d:)
#   win98   exe names that must be told they run on Windows 98
#   keep    leave the game running when the page is closed: it only saves from its own quit
#           button, and that button works
#   depth   colour depth of the game's Xephyr screen (default 16)
SPECIAL = {
    'skumlesens-haevn': dict(
        exe='Program Files (x86)/IVANOFF Interactive/Skumlesens hævn/mm3run.exe',
        setup='SETUP.EXE', win98=['SETUP.EXE', '_INS5576._MP'], depth=24),
    # Same layout as the original installer makes. Only FILEIO belongs in Xtras: the game opens
    # and closes the others from the disc itself, and fails if they are loaded already. It takes
    # the first removable drive as its CD, so the disc is shown on B: too.
    'byg-bil-med-mulle-meck': dict(
        exe='Levende/Mulle/MULLE32.EXE', drives=['b:', 'd:'], keep=True,
        dirs=['Levende/Mulle/Biler', 'Levende/Mulle/Plugins'],
        copy=[('DATA/FILEIO.X32', 'Levende/Mulle/Xtras'), ('DATA/DATA.CST', 'Levende/Mulle/Data'),
              ('MULLE.HLP', 'Levende/Mulle'), ('DATA/MULLE32.EXE', 'Levende/Mulle')]),
}
# Discs that do not run under Wine yet (see TODO.md); kept out of the menu.
HIDDEN = {'thomas-og-tim', 'thomas-og-tim-2', 'magnus-myggen-leg-og-laer'}


def slugify(s):
    s = s.lower().replace('æ', 'ae').replace('ø', 'oe').replace('å', 'aa')
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def title_of(iso):
    """'Pixeline - og Kong Gulerod' reads as one name, 'Pixeline - Syng, leg og lær' as two parts."""
    t = re.sub(r'^Pixeline\s*-\s*(?=[a-zæøå])', 'Pixeline ', os.path.splitext(iso)[0])
    return re.sub(r'^Pixeline\s*-\s*', 'Pixeline: ', t)


def find_exe(folder):
    for d, _, files in sorted(os.walk(folder)):
        if d.count(os.sep) - folder.count(os.sep) > 1:
            continue
        for f in sorted(files):
            if f.lower().endswith('.exe') and not re.search(r'install|setup', f, re.I):
                return os.path.join(d, f)
    return None


def wine_reg(*args):
    subprocess.run(['wine', 'reg', 'add', *args, '/f'], env=WINE_ENV,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def link(target, name):
    path = os.path.join('/config/.wine/dosdevices', name)
    if os.path.islink(path) or os.path.exists(path):
        os.remove(path)
    os.symlink(target, path)


def game_running(name):
    """True while the game process runs: Wine shows its Windows exe name as argv[0]. (Wine's
    explorer.exe keeps the name among its own arguments, so match argv[0] only.)"""
    for pid in os.listdir('/proc'):
        try:
            with open(f'/proc/{pid}/cmdline', 'rb') as f:
                if f.read().split(b'\0')[0].lower().endswith(name.lower().encode()):
                    return True
        except (OSError, ValueError):
            pass
    return False


class Launcher:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(TITLE)
        self.root.configure(bg='black')
        self.root.attributes('-fullscreen', True)
        self.status = tk.Label(self.root, text='', bg='black', fg='#aaa', font=('Liberation Sans', 14))
        self.grid = tk.Frame(self.root, bg='black')
        tk.Label(self.root, text=TITLE, bg='black', fg=YELLOW,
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
        if SPECIAL:
            wine_reg(r'HKLM\Software\Wine\Drives', '/v', 'd:', '/d', 'cdrom', '/reg:64')
            for cfg in SPECIAL.values():
                for name in cfg.get('win98', []):
                    wine_reg(r'HKCU\Software\Wine\AppDefaults' + '\\' + name, '/v', 'Version', '/d', 'win98')
            subprocess.run(['wineserver', '-w'], env=WINE_ENV)
        games = []
        isos = sorted(f for f in os.listdir(ISO_DIR) if f.lower().endswith('.iso')) if os.path.isdir(ISO_DIR) else []
        for i, iso in enumerate(isos):
            dest = os.path.join(GAMES, slugify(os.path.splitext(iso)[0]))
            if not os.path.exists(dest + '.done'):
                self.say(f'Pakker spil ud ({i + 1}/{len(isos)}): {title_of(iso)} …')
                subprocess.run(['7z', 'x', '-y', '-o' + dest, os.path.join(ISO_DIR, iso)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                open(dest + '.done', 'w').close()
            slug = os.path.basename(dest)
            if slug in HIDDEN:
                continue
            cfg = SPECIAL.get(slug)
            if cfg:
                games.append((title_of(iso), dict(cfg, disc=dest, iso=os.path.join(ISO_DIR, iso))))
            elif (exe := find_exe(dest)):
                games.append((title_of(iso), dict(exe=exe)))
        self.root.after(0, self.show, games)

    def say(self, text):
        self.root.after(0, lambda: self.status.config(text=text))

    def show(self, games):
        self.status.config(text='' if games else f'Ingen spil fundet. Læg ISO-filerne i mappen der er koblet til {ISO_DIR}.')
        for i, (title, game) in enumerate(sorted(games, key=lambda g: g[0])):
            b = tk.Button(self.grid, text=title, bg=RED, fg=YELLOW, activebackground='#e0283f',
                          activeforeground=YELLOW, font=('Liberation Sans', 18, 'bold'), relief='flat',
                          wraplength=340, command=lambda g=game: self.play(g))
            b.grid(row=i // 2, column=i % 2, sticky='nsew', padx=6, pady=6)
        for c in range(2):
            self.grid.columnconfigure(c, weight=1)
        for r in range((len(games) + 1) // 2):
            self.grid.rowconfigure(r, weight=1)

    def play(self, game):
        self.root.withdraw()
        threading.Thread(target=self.run_game, args=(game,), daemon=True).start()

    def run_game(self, game):
        if game.get('keep'):
            open(KEEP_FLAG, 'w').close()
        elif os.path.exists(KEEP_FLAG):
            os.remove(KEEP_FLAG)
        depth = str(game.get('depth', 16))
        xephyr = subprocess.Popen(['Xephyr', ':2', '-screen', SIZE + 'x' + depth, '-fullscreen',
                                   '-no-host-grab', '-nolisten', 'tcp', '-title', TITLE],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            if os.path.exists('/tmp/.X11-unix/X2'):
                break
            time.sleep(0.1)
        env = dict(WINE_ENV, DISPLAY=':2')
        exe = game['exe']
        if 'disc' in game:
            for drive in game.get('drives', ['d:']):
                link(game['disc'], drive)
                link(game['iso'], drive + ':')
            exe = os.path.join(DRIVE_C, exe)
            if not os.path.exists(exe):
                for folder in game.get('dirs', []):
                    os.makedirs(os.path.join(DRIVE_C, folder), exist_ok=True)
                for pattern, folder in game.get('copy', []):
                    folder = os.path.join(DRIVE_C, folder)
                    os.makedirs(folder, exist_ok=True)
                    for f in glob.glob(os.path.join(game['disc'], pattern)):
                        shutil.copy(f, folder)
            if not os.path.exists(exe) and game.get('setup'):
                # First time: the original installer, clicked through by the player
                self.start(env, game['setup'], game['disc'])
                self.wait_for([game['setup']] + game.get('win98', []))
        if os.path.exists(exe):
            self.start(env, os.path.basename(exe), os.path.dirname(exe))
            self.wait_for([os.path.basename(exe)])
        subprocess.run(['wineserver', '-k'], env=env)
        xephyr.terminate()
        xephyr.wait()
        self.root.after(0, self.root.deiconify)

    @staticmethod
    def start(env, name, cwd):
        subprocess.Popen(['wine', 'explorer', '/desktop=pixeline,' + SIZE, name], cwd=cwd, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @staticmethod
    def wait_for(names):
        """Wine's desktop window outlives the program, so wait for the program processes
        themselves: until one has been seen and none is left for 5 s, or none showed up in 120 s."""
        started, seen, gone = time.time(), False, 0
        while True:
            running = any(game_running(n) for n in names)
            seen = seen or running
            gone = 0 if running else gone + 1
            if (seen and gone >= 5) or (not seen and time.time() - started > 120):
                return
            time.sleep(1)


if __name__ == '__main__':
    Launcher().root.mainloop()
