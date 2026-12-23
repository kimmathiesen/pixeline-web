"""Plays one game at a time: installs it if need be, starts it under Wine on its own Xephyr screen,
and notices when it is over. `state` is the one place that says what is going on; the page asks
for it (see launcher.py) and shows the menu, a waiting picture or the stream."""
import glob, os, re, shutil, subprocess, threading, time, traceback
import covers, discs, installers, prefixes, screen

SIZE = '800x600'
LARGE = '1024x768'  # the whole screen, for the games that need it
LEAVE_SECONDS = float(os.environ.get('LEAVE_SECONDS') or 600)


class Stopped(Exception):
    """The player has asked for the menu."""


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


class Player:
    def __init__(self, stage):
        self.stage = stage  # function(size) that returns an X window for the game, see launcher.py
        self.lock = threading.Lock()
        # state: menu, installing, starting, setup (an installer the player clicks through), playing
        self.state = dict(state='menu', slug=None, title=None, error=None, size=SIZE)
        self.quit, self.leaving = threading.Event(), None
        self.game = self.prefix = self.xephyr = self.fitting = None

    def tell(self, **news):
        with self.lock:
            self.state = dict(self.state, **news)

    # --- what the page asks for ---

    def play(self, game):
        """Start a game; False if one is running already."""
        with self.lock:
            if self.state['state'] != 'menu':
                return False
            self.state = dict(state='starting', slug=game['slug'], title=game['title'], error=None, size=SIZE)
            self.game = game
            self.quit.clear()
        threading.Thread(target=self.run, args=(game,), daemon=True).start()
        return True

    def stop(self):
        """End the game, whatever it is doing. It is over when the state is `menu` again."""
        if self.state['state'] != 'menu':
            self.quit.set()
            self.kill()

    def left(self):
        """The page was closed. A tablet that locks, or a quick look at another app, does that too, so
        the game waits a while. Games that would lose the player's progress (keep) stay."""
        self.came()
        self.leaving = threading.Timer(LEAVE_SECONDS, self.leave)
        self.leaving.daemon = True
        self.leaving.start()

    def came(self):
        if self.leaving:
            self.leaving.cancel()
            self.leaving = None

    def leave(self):
        if not (self.state['state'] == 'playing' and self.game.get('keep')):
            self.stop()

    # --- the game ---

    def run(self, game):
        """Play the game; whatever happens, end at the menu."""
        error = None
        try:
            self.play_through(game)
        except Stopped:
            pass
        except Exception as e:
            print(f"{game['slug']}: {e!r}", flush=True)
            traceback.print_exc()
            error = 'Spillet kunne ikke installeres.' if self.state['state'] == 'installing' else 'Spillet kunne ikke startes.'
        finally:
            try:
                self.kill()
                self.close_display()
                if os.path.isdir(prefixes.path(game['slug']) + '.new'):
                    prefixes.run(self.prefix, 'wineserver', '-w')
                    shutil.rmtree(prefixes.path(game['slug']) + '.new', ignore_errors=True)
            finally:
                self.prefix = None
                self.tell(state='menu', slug=None, title=None, error=None if self.quit.is_set() else error)

    def kill(self):
        if self.prefix:
            prefixes.run(self.prefix, 'wineserver', '-k')

    def check(self):
        if self.quit.is_set():
            raise Stopped

    def play_through(self, game):
        large = os.path.join(discs.GAMES, game['slug'] + '.large')
        depth, size = game.get('depth', 16), game.get('size', LARGE if os.path.exists(large) else SIZE)
        home = prefixes.path(game['slug'])
        if not os.path.isdir(home):
            self.first_time(game, depth)
        self.prefix = home
        self.insert_disc(game)
        exe = game['exe'] if os.path.isabs(game.get('exe', '')) else prefixes.installed(home)
        if not exe or not os.path.isfile(exe):
            raise RuntimeError('spillets program mangler')
        winsize = os.path.join(prefixes.drive_c(home), 'winsize.txt')  # see winsize.c
        while True:
            self.check()
            if os.path.exists(winsize):
                os.remove(winsize)
            self.tell(state='starting')
            self.display(size, depth)
            self.start(os.path.basename(exe), os.path.dirname(exe), size,
                       **({'LD_PRELOAD': '/opt/pixeline/framecap.so'} if game.get('capped') else {}))
            if game.get('pointer') or game.get('auto'):
                subprocess.Popen(['python3', '/opt/pixeline/pointer.py', *([] if game.get('pointer') else ['nudge'])],
                                 env=dict(os.environ, DISPLAY=':2'), stderr=subprocess.DEVNULL)
            self.fit(size)
            probe = size == SIZE and 'size' not in game
            self.wait_for([os.path.basename(exe)], 'playing', winsize,
                          None if covers.picture_file(game['slug']) else game['slug'],
                          (lambda: self.start('winsize.exe', '/opt/pixeline', SIZE)) if probe else None)
            self.check()
            if not os.path.exists(winsize):
                return
            open(large, 'w').close()  # the game needs a larger screen: start it again on one
            self.kill()
            prefixes.run(home, 'wineserver', '-w')
            size = LARGE

    def first_time(self, game, depth):
        """Make the game's own prefix, and install the game in it if it is not played from the disc."""
        self.tell(state='installing')
        self.prefix = new = prefixes.create(game)
        self.check()
        if not os.path.isabs(game.get('exe', '')) and not prefixes.installed(new):
            self.insert_disc(game)
            c = prefixes.drive_c(new)
            exe = os.path.join(c, game['exe']) if 'exe' in game else None
            if 'install' in game:
                other = os.path.join(discs.GAMES, game['needs']) if 'needs' in game else \
                    os.path.join(discs.ISO_DIR, game['program'])
                game['install'](game['disc'], other, exe)
            elif 'copy' in game:
                for folder in game.get('dirs', []):
                    os.makedirs(os.path.join(c, folder), exist_ok=True)
                for pattern, folder, *name in game['copy']:
                    folder = os.path.join(c, folder)
                    os.makedirs(folder, exist_ok=True)
                    for f in glob.glob(os.path.join(glob.escape(game['disc']), pattern)):
                        shutil.copy(f, os.path.join(folder, *name))
            elif 'setup' in game:  # the original installer, clicked through by the player
                self.display(SIZE, depth)
                self.start(game['setup'], game['disc'], SIZE)
                self.wait_for([game['setup']] + game.get('win98', []), 'setup')
                self.tell(state='installing')
            else:
                exe = self.auto_install(game, new, depth)
            self.check()
            if not os.path.isfile(exe):
                raise RuntimeError('intet spil efter installationen')
            prefixes.write(os.path.join(new, prefixes.NOTE), os.path.relpath(exe, c))
        prefixes.keep(new)

    def auto_install(self, game, prefix, depth):
        """Run the disc's installer, and do its job if it does not work. Returns the game's program:
        the largest of the new ones."""
        c = prefixes.drive_c(prefix)
        before = set(installers.programs(c))
        self.display(LARGE, depth)  # some installers refuse to run on a smaller screen
        self.auto_setup(game['disc'])
        self.check()
        new = [p for p in installers.programs(c) if p not in before]
        if new:
            return max(new, key=os.path.getsize)
        print(f"{game['slug']}: installationsprogrammet virkede ikke", flush=True)
        if not installers.cabinet(game['disc']):
            raise RuntimeError('intet spil efter installationen')
        folder = os.path.join(c, 'Spil', game['slug'])
        os.makedirs(os.path.dirname(folder), exist_ok=True)
        installers.installshield(game['disc'], folder)
        return installers.program_in(folder)

    def auto_setup(self, disc):
        """Run the disc's own installer and answer every question with its default (Enter). Some
        games only count as bought, not as a trial, when their installer has run. One that is still
        there after five minutes is ended, unless it is busy writing files."""
        setup = installers.setup_program(disc)
        if not setup:
            return
        names = prefixes.SETUP_PROGRAMS + ['msiexec.exe', os.path.basename(setup)]
        self.start(installers.command(setup), os.path.dirname(setup), LARGE)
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
                self.press_enter()
        # whatever the installer opened when it was done: a readme, a shop, the game itself
        self.kill()
        prefixes.run(self.prefix, 'wineserver', '-w')

    @staticmethod
    def press_enter():
        """Enter for the frontmost dialog, after a click on it: it does not always have the
        keyboard. xwininfo lists the windows from the front."""
        env = dict(os.environ, DISPLAY=':2')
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

    def insert_disc(self, game):
        """Show the disc to Wine as a CD-ROM drive."""
        for drive in game.get('drives', ['d:']):
            for name, target in ((drive, game['disc']), (drive + ':', game['iso'])):
                link = os.path.join(self.prefix, 'dosdevices', name)
                if os.path.lexists(link):
                    os.remove(link)
                os.symlink(target, link)

    def start(self, command, cwd, size, **env):
        words = [command] if isinstance(command, str) else command
        subprocess.Popen(['wine', 'explorer', '/desktop=pixeline,' + size, *words], cwd=cwd,
                         env=dict(prefixes.ENV, WINEPREFIX=self.prefix, DISPLAY=':2', **env),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def wait_for(self, names, state, winsize=None, slug=None, then=None):
        """Wine's desktop window outlives the program, so wait for the program processes
        themselves: until one has been seen and none is left for 5 s, or none showed up in 120 s (or
        there is none, once the player has asked to leave), or the game turned out to need a larger
        screen (`winsize` has come). Once one is seen, the page is told `state`. With `slug`, take that game's cover
        picture meanwhile. `then` is called when the game has run for 5 s: two programs that start at the
        same time get in each other's way in creating Wine's desktop."""
        started, seen, gone, tick, best, alive = time.time(), False, 0, 0, 0, 0
        while True:
            running = processes(names)
            if running and not seen:
                self.tell(state=state)
            seen = seen or running
            gone = 0 if running else gone + 1
            if winsize and os.path.exists(winsize):
                return
            if gone and (self.quit.is_set() or (gone >= 5 if seen else time.time() - started > 120)):
                if not seen and not self.quit.is_set():
                    raise RuntimeError('programmet kom ikke i gang')
                return
            tick += 1
            alive = alive + 1 if running else 0
            if then and alive == 5:
                then()
                then = None
            if slug and running and tick % 15 == 0 and tick <= 300:
                best = covers.snapshot(slug, best)
            self.quit.wait(1) if not self.quit.is_set() else time.sleep(0.3)

    # --- its screen ---

    def display(self, size, depth):
        """Start the game's own X screen :2, in place of the last one."""
        self.close_display()
        self.xephyr = subprocess.Popen(['Xephyr', ':2', '-parent', str(self.stage(size)), '-screen', f'{size}x{depth}',
                                        '-no-host-grab', '-nolisten', 'tcp', '-title', 'CD-skuffen'],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            if os.path.exists('/tmp/.X11-unix/X2'):
                return
            time.sleep(0.1)
        raise RuntimeError('spillets skærm kunne ikke startes')

    def close_display(self):
        if self.fitting:
            done, thread = self.fitting
            done.set()
            thread.join()
            self.fitting = None
        if self.xephyr:
            self.xephyr.terminate()
            self.xephyr.wait()
            self.xephyr = None

    def fit(self, size):
        """Let the game's picture fill the page while it runs."""
        done = threading.Event()
        thread = threading.Thread(target=screen.watch, daemon=True,
                                  args=(lambda: not done.is_set(), size, lambda s: self.tell(size='%dx%d' % s)))
        self.fitting = done, thread
        thread.start()
