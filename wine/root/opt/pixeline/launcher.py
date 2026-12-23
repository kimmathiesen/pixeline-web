"""Game picker shown in the Selkies stream. Unpacks the ISOs from /isos into /config/games the
first time, then starts the chosen game under Wine on its own 16-bit Xephyr screen and comes
back when the game quits."""
import ctypes, glob, os, re, shutil, subprocess, threading, time, traceback
import tkinter as tk
from PIL import ImageTk
import covers, installers, screen

ISO_DIR = os.environ.get('ISO_DIR', '/isos')
GAMES = '/config/games'
SIZE = os.environ.get('GAME_SIZE', '800x600')
LARGE = '1024x768'  # the whole screen, for the games that need it
WINSIZE = os.path.expanduser('~/.wine/drive_c/winsize.txt')  # see winsize.c
WINE_ENV = dict(os.environ, WINEPREFIX='/config/.wine', WINEDEBUG='-all',
                WINEDLLOVERRIDES='mscoree,mshtml=')
TITLE = os.environ.get('TITLE', 'CD-skuffen')
KEEP_FLAG = '/tmp/keep-game'  # read by on-disconnect
END_FLAG = '/tmp/end-game'  # made by on-disconnect when it ends the game
DRIVE_C = '/config/.wine/drive_c'
# Windows' temp folder, inside the container: with it on Unraid's user share (shfs), Director 9
# games stop with "Not enough memory available for attempted operation".
TEMP = '/tmp/wine'
PAGE = 12  # cards on one page of the menu
QUIT_KEY = 'F20'  # the page's Menu button sends it, see web/app.js

# Games that need more than "start the first exe on the disc", keyed by slug. The disc is then
# also shown to Wine as CD-ROM drive D: (folder plus ISO, so the volume label is right).
#   exe     installed game, as a path under C:  (missing -> `copy` or `setup` first)
#   copy    (file pattern on the disc, folder under C:) pairs that install the game; exe last
#   install function(disc, the thing in `needs` or `program`, exe) that installs the game, not `copy`
#   needs   slug of another game this one borrows files from; without it the game is not shown
#   program file next to the ISOs that the game runs with; without it the game is not shown
#   dirs    empty folders under C: that the game expects
#   setup   original installer to run from D:
#   drives  drive letters that show the disc (default d:)
#   win98   exe names that must be told they run on Windows 98
#   keep    leave the game running when the page is closed: it only saves from its own quit
#           button, and that button works
#   size    the game's own screen size, shown in the middle (default 800x600, or 1024x768 once
#           the game has opened a window of that size)
#   pointer True if the game adds up mouse movements itself, see pointer.py. Games that
#           are installed get only its nudge: Magnus og Myggen - Talbutikken needs it
#   capped  True if the game must be held at 60 pictures a second, see framecap.c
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
    # The game looks its own file name up in a list, where it is in capitals.
    'byg-baad-med-mulle-meck': dict(
        exe='Levende/Mullebad/MULLEBAD.EXE', drives=['b:', 'd:'], keep=True,
        dirs=['Levende/Mullebad/Skuder', 'Levende/Mullebad/Plugins'],
        copy=[('Xtras/*', 'Levende/Mullebad/Xtras'), ('Data/data.cst', 'Levende/Mullebad/Data'),
              ('Mullebad.hlp', 'Levende/Mullebad'), ('Mullebad.exe', 'Levende/Mullebad', 'MULLEBAD.EXE')]),
    'opdag-rummet-med-mik-mekanik': dict(
        exe='Levende/Mikrum/Rummet.exe', keep=True,
        install=installers.rummet, needs='pixeline-i-det-vilde-westen'),
    'byg-fly-med-mulle-meck': dict(
        exe='Levende/Mullefly/Fly.exe', keep=True, size='640x480', pointer=True, capped=True,
        install=installers.fly, program='MULLEMEC.EXE'),
}
# Processes of an InstallShield installer. They are told that they run on Windows 98, since many
# of them refuse to install under "Windows NT".
SETUP_PROGRAMS = ['setup.exe', 'ikernel.exe', '_ins5576._mp', '_ins5176._mp', '_ins0576._mp',
                  '_ins0432._mp', 'idriver.exe', 'idrivert.exe']
# Discs that do not run under Wine yet (see TODO.md); kept out of the menu. Copy-protected ones are
# left out by installers.protection().
HIDDEN = {'pixeline-skolehjaelp-goer-laering-til-leg', 'pixeline-syng-og-leg', 'pixeline-jungleskatten',
          'bamse-og-soeroeverskatten', 'rasmus-klump-3-spil-paa-n-cd',
          'thomas-og-tim', 'thomas-og-tim-2', 'magnus-myggen-leg-og-laer'}


# With more games than fit on one page, the menu opens with one card per series: (its name, what
# the titles of its games contain). The first match counts.
SERIES = [('Pixeline Skolehjælp', 'pixeline skolehjælp'), ('Pixeline', 'pixeline'),
          ('Magnus og Myggen', 'magnus og myggen|magnus-myggen|skumlesen'),
          ('Mulle Meck og Mik Mekanik', 'mulle meck|mik mekanik'), ('Bamse', 'bamse'),
          ('Kaj og Andrea', 'kaj og andrea')]
OTHER = 'Andre spil'


def slugify(s):
    s = s.lower().replace('æ', 'ae').replace('ø', 'oe').replace('å', 'aa')
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def title_of(iso):
    """'Pixeline - og Kong Gulerod' reads as one name, 'Pixeline - Syng, leg og lær' as two parts."""
    t = re.sub(r'^Pixeline\s*-\s*(?=[a-zæøå])', 'Pixeline ', os.path.splitext(iso)[0])
    return re.sub(r'^Pixeline\s*-\s*', 'Pixeline: ', t)


def series_of(title):
    for name, pattern in SERIES:
        if re.search(pattern, title, re.I):
            return name
    return title.split(' - ')[0] if ' - ' in title else OTHER


def short(title, series):
    """A game's title without the name of the series it is shown under."""
    rest = re.sub('^' + re.escape(series) + r'\b\s*[-:]?\s*(og )?', '', title, flags=re.I)
    return rest[:1].upper() + rest[1:] if rest else title


def data_track(image):
    """How a disc image is laid out: (bytes per sector, where a sector's data starts), or None if
    it is not a data disc. Plain ISO files have (2048, 0); .bin, .img and .mdf files are raw."""
    with open(image, 'rb') as f:
        for size in (2048, 2352, 2448):
            for start in (0, 16, 24):
                f.seek(16 * size + start)
                if f.read(6) == b'\x01CD001':
                    return size, start
    return None


def is_disc(image):
    """True for a data disc; one that cannot be read must not keep the others out of the menu."""
    try:
        return data_track(image) is not None
    except OSError as e:
        print(f'{os.path.basename(image)}: kan ikke læses: {e}', flush=True)
        return False


def as_iso(image, iso):
    """The image itself if it is an ISO file, else `iso`, made from its data track if need be."""
    size, start = data_track(image)
    if size == 2048:
        return image
    if not os.path.exists(iso):
        try:
            with open(image, 'rb') as f, open(iso + '.tmp', 'wb') as out:
                f.seek(16 * size + start + 80)
                sectors = int.from_bytes(f.read(4), 'little')  # after these come audio tracks, if any
                f.seek(0)
                for _ in range(sectors):
                    out.write(f.read(size)[start:start + 2048])
            os.rename(iso + '.tmp', iso)
        except OSError:  # disk full: do not leave half a disc behind on it
            if os.path.exists(iso + '.tmp'):
                os.remove(iso + '.tmp')
            raise
    return iso


def unpack(iso, dest):
    """Unpack a disc; True if all of it came out. 7z also reports an error for a disc with odd
    headers that unpacks fine (Magnus og Myggen - Leg og lær), so then compare the amount of data."""
    if subprocess.run(['7z', 'x', '-y', '-o' + dest, iso],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode <= 1:
        return True
    listing = subprocess.run(['7z', 'l', '-slt', iso], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
    listed = sum(int(n) for n in re.findall(rb'^Size = (\d+)', listing, re.M))
    found = sum(os.path.getsize(os.path.join(d, f)) for d, _, files in os.walk(dest) for f in files)
    return 0 < listed <= found


def find_exe(folder):
    named = installers.autorun(folder)
    if named:
        return named
    for d, _, files in sorted(os.walk(folder)):
        if d.count(os.sep) - folder.count(os.sep) > 1:
            continue
        for f in sorted(files):
            if (f.lower().endswith('.exe') and not installers.HELPERS.search(os.path.relpath(os.path.join(d, f), folder))
                    and not installers.kind(os.path.join(d, f))):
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


def processes(names):
    """The processes of these programs: Wine shows the Windows exe name as argv[0]. (Wine's
    explorer.exe keeps the name among its own arguments, so match argv[0] only.)"""
    ends, found = tuple(n.lower() for n in names), []
    for pid in filter(str.isdigit, os.listdir('/proc')):
        try:
            with open(f'/proc/{pid}/cmdline', 'rb') as f:
                if f.read().split(b'\0')[0].decode('utf-8', 'replace').lower().endswith(ends):
                    found.append(pid)
        except OSError:  # gone already
            pass
    return found


def written(pids):
    """How many bytes these processes have written so far."""
    total = 0
    for pid in pids:
        try:
            with open(f'/proc/{pid}/io') as f:
                total += int(re.search(r'^wchar: (\d+)', f.read(), re.M).group(1))
        except (OSError, AttributeError):
            pass
    return total


def undo_install(before):
    """Remove the programs an interrupted installer left, so that none of them is taken for the
    game. `before` is a file that lists the programs from before it ran, with a last line of `.`:
    without that the list is not complete, and nothing is removed."""
    with open(before, encoding='utf-8', errors='surrogateescape') as f:
        old = f.read().split('\n')
    for program in installers.programs(DRIVE_C) if old[-1] == '.' else []:
        if program not in old and not program.startswith(DRIVE_C + '/windows/'):  # those are Wine's own
            os.remove(program)
    os.remove(before)


class Launcher:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(TITLE)
        self.root.attributes('-fullscreen', True)
        self.size = tuple(int(n) for n in SIZE.split('x'))
        self.root.configure(bg=covers.GROUND)
        self.canvas = tk.Canvas(self.root, width=self.size[0], height=self.size[1], bg=covers.GROUND,
                                highlightthickness=0)
        self.canvas.place(relx=0.5, rely=0.5, anchor='center')  # the page shows only this part
        self.images = {'': ImageTk.PhotoImage(covers.background(self.size, TITLE))}
        self.canvas.create_image(0, 0, image=self.images[''], anchor='nw')
        self.status = self.canvas.create_text(self.size[0] / 2, self.size[1] / 2, fill='white', text='',
                                              width=600, justify='center', font=('Liberation Sans', 16))
        self.games, self.page, self.busy, self.cover, self.playing = [], 0, False, None, False
        self.series = None  # the one that is open
        self.fitting, self.xephyr, self.quit = None, None, threading.Event()
        threading.Thread(target=self.prepare, daemon=True).start()
        threading.Thread(target=self.watch_quit_key, daemon=True).start()

    def prepare(self):
        os.makedirs(GAMES, exist_ok=True)
        if not os.path.isdir('/config/.wine'):
            self.say('Gør Wine klar …')
            subprocess.run(['wineboot', '-i'], env=dict(WINE_ENV, DISPLAY=':1'),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.makedirs(TEMP, exist_ok=True)
        for name in ('TEMP', 'TMP'):
            wine_reg(r'HKCU\Environment', '/v', name, '/d', 'Z:' + TEMP.replace('/', '\\'))
        if SPECIAL:
            wine_reg(r'HKLM\Software\Wine\Drives', '/v', 'd:', '/d', 'cdrom', '/reg:64')
            for name in {n.lower() for c in SPECIAL.values() for n in c.get('win98', [])} | set(SETUP_PROGRAMS):
                wine_reg(r'HKCU\Software\Wine\AppDefaults' + '\\' + name, '/v', 'Version', '/d', 'win98')
            subprocess.run(['wineserver', '-w'], env=WINE_ENV)
        for before in glob.glob(os.path.join(DRIVE_C, 'Spil', '*.before')):  # the container stopped meanwhile
            try:
                undo_install(before)
            except OSError as e:
                print(f'{before}: {e}', flush=True)
        games = []
        isos = sorted(f for f in os.listdir(ISO_DIR) if f.lower().endswith(('.iso', '.bin', '.img', '.mdf'))
                      and is_disc(os.path.join(ISO_DIR, f))) if os.path.isdir(ISO_DIR) else []
        for i, iso in enumerate(isos):
            try:
                self.add(games, iso, f'{i + 1}/{len(isos)}')
            except Exception:  # one bad disc must not keep the others out of the menu
                print(f'{iso}: sprunget over', flush=True)
                traceback.print_exc()
        slugs = {game['slug'] for _, game in games}
        games = [(t, g) for t, g in games if g.get('needs', g['slug']) in slugs]
        self.root.after(0, self.show, games)

    def add(self, games, iso, number):
        """Unpack one disc if need be, and add its game to the list unless it cannot run."""
        dest = os.path.join(GAMES, slugify(os.path.splitext(iso)[0]))
        disc = os.path.join(ISO_DIR, iso)
        if not os.path.exists(dest + '.done'):
            self.say(f'Pakker spil ud ({number}): {title_of(iso)} …')
            try:
                complete = unpack(as_iso(disc, dest + '.iso'), dest)
            except OSError:
                complete = False
            if not complete:  # disk full, bad ISO, still being copied: retry next start
                if os.path.exists(dest + '.iso'):
                    os.remove(dest + '.iso')
                print(f'{iso}: kunne ikke pakkes helt ud', flush=True)
                return
            open(dest + '.done', 'w').close()
        disc = as_iso(disc, dest + '.iso')
        slug = os.path.basename(dest)
        if slug in HIDDEN or any(g['slug'] == slug for _, g in games):  # the same disc as .iso and .bin
            return
        cfg = SPECIAL.get(slug)
        if cfg and 'program' in cfg and not os.path.exists(os.path.join(ISO_DIR, cfg['program'])):
            return
        if cfg:
            games.append((title_of(iso), dict(cfg, slug=slug, disc=dest, iso=disc)))
        elif (lock := installers.protection(dest)):
            print(f'{iso}: kopibeskyttet med {lock}, kan kun spilles fra den rigtige disk', flush=True)
        elif (exe := find_exe(dest)):
            games.append((title_of(iso), dict(exe=exe, slug=slug, disc=dest, iso=disc)))
        elif installers.setup_program(dest):  # the game is inside its installer, which runs at the first tap
            games.append((title_of(iso), dict(cab='Spil/' + slug, slug=slug, disc=dest,
                                              iso=disc)))
        else:
            print(f'{iso}: fandt intet spil på disken', flush=True)

    def watch_quit_key(self):
        """End the game when QUIT_KEY is pressed. The key goes to the game's own screen, so ask the
        X server which keys are down. A game that reports itself closed brings the menu back."""
        x11 = ctypes.CDLL('libX11.so.6')
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XStringToKeysym.restype = ctypes.c_ulong
        x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        x11.XQueryKeymap.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        display, keys = x11.XOpenDisplay(None), ctypes.create_string_buffer(32)
        keysym = x11.XStringToKeysym(QUIT_KEY.encode())
        while True:
            time.sleep(0.1)
            if os.path.exists(END_FLAG):  # on-disconnect has ended it: do not start it again
                os.remove(END_FLAG)
                if self.busy:
                    self.quit.set()
            x11.XQueryKeymap(display, keys)
            if not self.busy or not any(keys.raw):
                continue
            # Selkies gives a key that the layout lacks a code when it is first used, and Xlib
            # remembers the old layout, so look it up on a new connection
            fresh = x11.XOpenDisplay(None)
            code = x11.XKeysymToKeycode(fresh, keysym) & 0xff
            x11.XCloseDisplay(fresh)
            if code and keys.raw[code // 8] >> code % 8 & 1:
                self.quit.set()
                subprocess.run(['wineserver', '-k'], env=WINE_ENV)
                time.sleep(2)

    def say(self, text):
        self.root.after(0, lambda: self.canvas.itemconfig(self.status, text=text))

    def show(self, games):
        self.games = sorted(games, key=lambda g: g[0])
        self.canvas.itemconfig(self.status, text='' if games else
                               f'Ingen spil fundet. Læg ISO-filerne i mappen der er koblet til {ISO_DIR}.')
        self.draw()

    def cards(self):
        """What the menu shows now: (title, game) pairs, or (series, [its games]) on the front page."""
        if len(self.games) <= PAGE:
            return self.games
        groups = {}
        for title, game in self.games:
            groups.setdefault(series_of(title), []).append((title, game))
        for name in [n for n, g in groups.items() if len(g) == 1 and n != OTHER]:
            groups.setdefault(OTHER, []).extend(groups.pop(name))
        if self.series in groups:
            return sorted(((short(t, self.series), g) for t, g in groups[self.series]), key=lambda g: g[0])
        return sorted(groups.items(), key=lambda g: (g[0] == OTHER, g[0]))

    def draw(self):
        """Lay out one page of cards, up to 4 x 3; more get arrows to the other pages."""
        self.canvas.delete('page')
        (w, h), gap, top = covers.CARD, 12, 72
        cards = self.cards()
        pages = max(1, -(-len(cards) // PAGE))
        self.page %= pages
        shown = cards[self.page * PAGE:self.page * PAGE + PAGE]
        for i, (title, what) in enumerate(shown):
            row, col = divmod(i, 4)
            columns = min(4, len(shown))
            x = (self.size[0] - columns * w - (columns - 1) * gap) // 2 + col * (w + gap)
            y = top + row * (h + gap)
            if isinstance(what, list):
                slug = next((g['slug'] for _, g in what if covers.picture_file(g['slug'])), '')
                key, picture = 'series ' + title, covers.card(slug, title, count=len(what))
            else:
                key, picture = what['slug'], covers.card(what['slug'], title)
            self.images[key] = ImageTk.PhotoImage(picture)
            item = self.canvas.create_image(x, y, image=self.images[key], anchor='nw', tags='page')
            self.canvas.tag_bind(item, '<Button-1>', (lambda e, t=title: self.open(t)) if isinstance(what, list)
                                 else (lambda e, i=item, t=title, g=what: self.play(i, t, g)))
        buttons = [(690, '◀', lambda e: self.turn(-1)), (760, '▶', lambda e: self.turn(1))] if pages > 1 else []
        if self.series:
            self.images['back'] = ImageTk.PhotoImage(covers.pill('Alle spil'))
            item = self.canvas.create_image(20, 37, image=self.images['back'], anchor='w', tags='page')
            self.canvas.tag_bind(item, '<Button-1>', lambda e: self.open(None))
        for x, arrow, action in buttons:
            item = self.canvas.create_text(x, 37, text=arrow, fill=covers.YELLOW, tags='page',
                                           font=('Noto Sans Symbols2', 32))
            self.canvas.tag_bind(item, '<Button-1>', action)

    def turn(self, step):
        if not self.busy:
            self.page += step
            self.draw()

    def open(self, series):
        """Show the games of a series, or the front page."""
        if not self.busy:
            self.series, self.page = series, 0
            self.draw()

    def play(self, item, title, game):
        if self.busy:
            return
        self.busy = True
        self.images['busy'] = ImageTk.PhotoImage(covers.card(game['slug'], title, busy=True))
        self.canvas.itemconfig(item, image=self.images['busy'])
        threading.Thread(target=self.run_game, args=(game,), daemon=True).start()

    def stage(self, size):
        """Cover the menu with black and return the X window in the middle of it for the game."""
        ready, made = threading.Event(), []

        def make():
            old, self.cover = self.cover, tk.Frame(self.root, bg='black')
            self.cover.place(x=0, y=0, relwidth=1, relheight=1)
            w, h = (int(n) for n in size.split('x'))
            frame = tk.Frame(self.cover, width=w, height=h, bg='black')
            frame.place(relx=0.5, rely=0.5, anchor='center')
            self.root.update_idletasks()
            made.append(frame.winfo_id())
            if old:
                old.destroy()
            self.root.focus_force()
            ready.set()
        self.root.after(0, make)
        ready.wait()
        return made[0]

    def display(self, size, depth):
        """Start the game's own X screen :2, in place of the last one."""
        self.close_display()
        self.xephyr = subprocess.Popen(['Xephyr', ':2', '-parent', str(self.stage(size)), '-screen', f'{size}x{depth}',
                                        '-no-host-grab', '-nolisten', 'tcp', '-title', TITLE],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            if os.path.exists('/tmp/.X11-unix/X2'):
                break
            time.sleep(0.1)

    def close_display(self):
        self.playing = False
        if self.fitting:
            self.fitting.join()
            self.fitting = None
        if self.xephyr:
            self.xephyr.terminate()
            self.xephyr.wait()
            self.xephyr = None

    def fit(self, size):
        """Let the game's picture fill the page while it runs."""
        self.playing = True
        self.fitting = threading.Thread(target=screen.watch, args=(lambda: self.playing, size), daemon=True)
        self.fitting.start()

    def back(self):
        if self.cover:
            self.cover.destroy()
            self.cover = None
        self.busy = False
        self.draw()
        self.root.deiconify()

    def run_game(self, game):
        """Play the game; whatever happens, end at the menu."""
        try:
            self.play_through(game)
        except Exception:
            print(f"{game['slug']}: stoppet af en fejl", flush=True)
            traceback.print_exc()
        finally:
            try:
                subprocess.run(['wineserver', '-k'], env=WINE_ENV)
                self.close_display()
            finally:
                self.root.after(0, self.back)

    def play_through(self, game):
        self.quit.clear()
        if game.get('keep'):
            open(KEEP_FLAG, 'w').close()
        elif os.path.exists(KEEP_FLAG):
            os.remove(KEEP_FLAG)
        large = os.path.join(GAMES, game['slug'] + '.large')
        depth, size = game.get('depth', 16), game.get('size', LARGE if os.path.exists(large) else SIZE)
        new = 'cab' in game and not os.path.exists(os.path.join(DRIVE_C, game['cab']) + '.txt')
        # some installers refuse to run on a smaller screen
        self.display(LARGE if new else size, depth)
        env = dict(WINE_ENV, DISPLAY=':2')
        if game.get('capped'):
            env['LD_PRELOAD'] = '/opt/pixeline/framecap.so'
        exe = game.get('exe', '')
        if 'disc' in game:
            for drive in game.get('drives', ['d:']):
                link(game['disc'], drive)
                link(game['iso'], drive + ':')
            exe = os.path.join(DRIVE_C, exe)
            if 'cab' in game:
                try:
                    exe = self.installed(game, env, LARGE if new else size)
                except Exception as e:  # back to the menu below; a new tap tries again
                    print(f"{game['slug']}: kunne ikke installeres: {e!r}", flush=True)
                if new and size != LARGE and not self.quit.is_set():
                    self.display(size, depth)
            if not os.path.exists(exe) and 'install' in game:
                try:
                    other = os.path.join(GAMES, game['needs']) if 'needs' in game else os.path.join(ISO_DIR, game['program'])
                    game['install'](game['disc'], other, exe)
                except Exception as e:  # back to the menu below; a new tap tries again
                    print(f"{game['slug']}: kunne ikke installeres: {e!r}", flush=True)
            elif not os.path.exists(exe):
                for folder in game.get('dirs', []):
                    os.makedirs(os.path.join(DRIVE_C, folder), exist_ok=True)
                for pattern, folder, *name in game.get('copy', []):
                    folder = os.path.join(DRIVE_C, folder)
                    os.makedirs(folder, exist_ok=True)
                    for f in glob.glob(os.path.join(game['disc'], pattern)):
                        shutil.copy(f, os.path.join(folder, *name))
            if not os.path.exists(exe) and game.get('setup'):
                # First time: the original installer, clicked through by the player
                self.start(env, game['setup'], game['disc'], size)
                self.wait_for([game['setup']] + game.get('win98', []))
                if self.quit.is_set() and os.path.exists(exe):  # perhaps only half installed
                    os.remove(exe)
        while os.path.isfile(exe) and not self.quit.is_set():
            self.start(env, os.path.basename(exe), os.path.dirname(exe), size)
            if game.get('pointer') or 'cab' in game:
                subprocess.Popen(['python3', '/opt/pixeline/pointer.py', *([] if game.get('pointer') else ['nudge'])], env=env, stderr=subprocess.DEVNULL)
            self.fit(size)
            if os.path.exists(WINSIZE):
                os.remove(WINSIZE)
            self.wait_for([os.path.basename(exe)], None if covers.picture_file(game['slug']) else game['slug'],
                          size == SIZE and 'size' not in game and (lambda: self.start(env, 'winsize.exe', '/opt/pixeline', SIZE)))
            subprocess.run(['wineserver', '-k'], env=env)
            if not os.path.exists(WINSIZE) or self.quit.is_set():
                break
            open(large, 'w').close()  # the game needs a larger screen: start it again on one
            subprocess.run(['wineserver', '-w'], env=env)
            size = LARGE
            self.display(size, depth)

    def installed(self, game, env, size):
        """The program of a game that comes in an InstallShield installer, installed if need be.
        The path is kept in a file next to where the game would be unpacked."""
        folder = os.path.join(DRIVE_C, game['cab'])
        note = folder + '.txt'
        if os.path.exists(note):
            with open(note, encoding='utf-8') as f:
                exe = f.read().strip()
            if os.path.exists(exe):
                return exe
        os.makedirs(os.path.dirname(folder), exist_ok=True)
        before = set(installers.programs(DRIVE_C))
        with open(folder + '.before', 'w', encoding='utf-8', errors='surrogateescape') as f:
            f.write('\n'.join([*before, '.']))
        try:
            self.auto_setup(game['disc'], env, size)
            if self.quit.is_set():
                raise RuntimeError('installationen blev afbrudt')
        except Exception:
            undo_install(folder + '.before')
            raise
        new = [p for p in installers.programs(DRIVE_C) if p not in before]
        os.remove(folder + '.before')
        exe = max(new, key=os.path.getsize, default=None)
        if not exe:  # the installer did not work: do its job
            print(f"{game['slug']}: installationsprogrammet virkede ikke", flush=True)
            if not installers.cabinet(game['disc']):
                raise RuntimeError('intet spil efter installationen')
            if not os.path.isdir(folder):
                installers.installshield(game['disc'], folder)
            exe = installers.program_in(folder)
        with open(note, 'w', encoding='utf-8') as f:
            f.write(exe)
        return exe

    def auto_setup(self, disc, env, size):
        """Run the disc's own installer and answer every question with its default (Enter). Some
        games only count as bought, not as a trial, when their installer has run. One that is still
        there after five minutes is ended, unless it is busy writing files."""
        setup = installers.setup_program(disc)
        if not setup:
            return
        names = SETUP_PROGRAMS + ['msiexec.exe', os.path.basename(setup)]
        self.start(env, installers.command(setup), os.path.dirname(setup), size)
        started, seen, gone = time.time(), False, 0
        amount, busy = 0, started
        while (time.time() - started < 300 or time.time() - busy < 30) and gone < 3 and not self.quit.is_set():
            time.sleep(1.5)
            running = processes(names)
            now = written(running)
            if abs(now - amount) > 1 << 20:  # less than that is only talk with Wine
                amount, busy = now, time.time()
            seen = seen or running
            gone = 0 if running or (not seen and time.time() - started < 60) else gone + 1
            if running:
                self.press_enter(env)
        # whatever the installer opened when it was done: a readme, a shop, the game itself
        subprocess.run(['wineserver', '-k'], env=env)
        subprocess.run(['wineserver', '-w'], env=env)

    @staticmethod
    def press_enter(env):
        """Enter for the frontmost dialog, after a click on it: it does not always have the
        keyboard. xwininfo lists the windows from the front."""
        tree = subprocess.run(['xwininfo', '-root', '-tree'], env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL).stdout.decode('latin1')
        click = []
        for w, h, x, y in re.findall(r'^ +0x\w+ ".*\.\w+" ".*"\) +(\d+)x(\d+)\S+ +\+(-?\d+)\+(-?\d+)$', tree, re.M):
            if 100 < int(w) < 780 and 60 < int(h) < 580:
                w, h, x, y = int(w), int(h), int(x), int(y)
                # Next on the wizard's pages, which are 504x359; OK in a message box
                x, y = (x + 364, y + 333) if (w, h) == (504, 359) else (x + w // 2, y + h - 22)
                click = ['mousemove', str(x), str(y), 'click', '1', 'sleep', '0.3']
                break
        subprocess.run(['xdotool', *click, 'key', 'Return'], env=env, stderr=subprocess.DEVNULL)

    @staticmethod
    def start(env, name, cwd, size):
        words = [name] if isinstance(name, str) else name
        subprocess.Popen(['wine', 'explorer', '/desktop=pixeline,' + size, *words], cwd=cwd, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def wait_for(self, names, slug=None, then=None):
        """Wine's desktop window outlives the program, so wait for the program processes
        themselves: until one has been seen and none is left for 5 s, or none showed up in 120 s (or
        there is none, once the player has asked to leave),
        or the game turned out to need a larger screen. With `slug`, take that game's cover picture meanwhile.
        `then` is called when the game has run for 5 s: two programs that start at the same time get in
        each other's way in creating Wine's desktop."""
        started, seen, gone, tick, best, alive = time.time(), False, 0, 0, 0, 0
        while True:
            running = processes(names)
            seen = seen or running
            gone = 0 if running else gone + 1
            if os.path.exists(WINSIZE):
                return
            if gone and (self.quit.is_set() or (gone >= 5 if seen else time.time() - started > 120)):
                return
            tick += 1
            alive = alive + 1 if running else 0
            if then and alive == 5:
                then()
                then = None
            if slug and running and tick % 15 == 0 and tick <= 300:
                best = covers.snapshot(slug, best)
            time.sleep(1)


if __name__ == '__main__':
    Launcher().root.mainloop()
