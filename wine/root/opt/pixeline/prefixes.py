"""One Wine environment (prefix) per game and player, in /config/wine/<slug> or <slug>@<player>. A game's install, registry and
saved games touch no other game, and deleting its folder makes it as new.

They are copies of a template made at the first start. Most of a prefix is Wine's own programs and
libraries (1.4 GB); in the template those are links to the ones in the image, so a copy is small.

Until 2026-12-23 all games shared /config/.wine. A game that was there already gets its files,
registry and saved games from it the first time it is started here. The old folder is only read."""
import filecmp, glob, hashlib, json, os, shutil, signal, subprocess, time
import discs

HOME = '/config/wine'
TEMPLATE = os.path.join(HOME, '.template')
KNOWN = os.path.join(HOME, '.old-games.json')  # the games that may have something in the old prefix
OLD = '/config/.wine'
OLD_C = os.path.join(OLD, 'drive_c')
WINE_FILES = ('/usr/lib/x86_64-linux-gnu/wine', '/usr/lib/i386-linux-gnu/wine')
NOTE = 'cd-skuffen.txt'  # in a prefix: the installed game's program, as a path under C:
# Windows' temp folder, inside the container: with it on Unraid's user share (shfs), Director 9
# games stop with "Not enough memory available for attempted operation".
TEMP = '/tmp/wine'
ENV = dict(os.environ, WINEDEBUG='-all', WINEDLLOVERRIDES='mscoree,mshtml=')
# Processes of an InstallShield installer. They are told that they run on Windows 98, since many
# of them refuse to install under "Windows NT".
SETUP_PROGRAMS = ['setup.exe', 'ikernel.exe', '_ins5576._mp', '_ins5176._mp', '_ins0576._mp',
                  '_ins0432._mp', 'idriver.exe', 'idrivert.exe']


def path(slug, who=''):
    return os.path.join(HOME, f'{slug}@{who}' if who else slug)


def drive_c(prefix):
    return os.path.join(prefix, 'drive_c')


def run(prefix, *command, **more):
    return subprocess.run(command, env=dict(ENV, WINEPREFIX=prefix, **more), stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL)


def members(prefix):
    """The processes that run in this prefix, with whether each is Wine's server."""
    found, mark = [], b'\0WINEPREFIX=' + os.fsencode(prefix) + b'\0'
    for pid in filter(str.isdigit, os.listdir('/proc')):
        try:
            with open(f'/proc/{pid}/environ', 'rb') as f:
                if mark not in b'\0' + f.read() + b'\0':
                    continue
            with open(f'/proc/{pid}/comm') as f:
                found.append((int(pid), f.read().startswith('wineserver')))
        except OSError:  # gone already, or another user's
            pass
    return found


def signal_all(prefix, what, server_first):
    done = set()
    for _ in range(5):  # one may have started another meanwhile
        new = [m for m in members(prefix) if m not in done]
        if not new:
            return
        for pid, server in sorted(new, key=lambda m: m[1] != server_first):
            try:
                os.kill(pid, what)
            except ProcessLookupError:
                pass
        done.update(new)
        time.sleep(0.05)


def freeze(prefix):
    """Stop a game where it is. It takes no processor time, only its memory, until thaw()."""
    signal_all(prefix, signal.SIGSTOP, server_first=False)


def thaw(prefix):
    signal_all(prefix, signal.SIGCONT, server_first=True)


def prepare():
    """At every start: what must be there before a game can be played."""
    os.makedirs(HOME, exist_ok=True)
    os.makedirs(TEMP, exist_ok=True)
    for left in glob.glob(os.path.join(HOME, '*.new')):  # the container stopped during an install
        shutil.rmtree(left)
    if not os.path.exists(KNOWN):
        known = [f[:-5] for f in os.listdir(discs.GAMES) if f.endswith('.done')] if os.path.isdir(OLD_C) else []
        write(KNOWN, json.dumps(sorted(known)))
    if not os.path.isdir(TEMPLATE):
        make_template()


def write(target, text):
    with open(target + '.part', 'w', encoding='utf-8') as f:
        f.write(text)
    os.replace(target + '.part', target)


def make_template():
    new = TEMPLATE + '.part'
    shutil.rmtree(new, ignore_errors=True)
    run(new, 'wineboot', '-i')
    settings = [(r'HKCU\Environment', name, 'Z:' + TEMP.replace('/', '\\')) for name in ('TEMP', 'TMP')]
    settings.append((r'HKLM\Software\Wine\Drives', 'd:', 'cdrom', '/reg:64'))
    win98 = {n.lower() for c in discs.SPECIAL.values() for n in c.get('win98', [])} | set(SETUP_PROGRAMS)
    settings += [(r'HKCU\Software\Wine\AppDefaults' + '\\' + name, 'Version', 'win98') for name in sorted(win98)]
    for key, name, value, *view in settings:
        if run(new, 'wine', 'reg', 'add', key, '/v', name, '/d', value, *view, '/f').returncode:
            raise RuntimeError('Wine kunne ikke gøres klar')
    run(new, 'wineserver', '-w')
    link_wine_files(new)
    os.rename(new, TEMPLATE)


def link_wine_files(prefix):
    """Replace the prefix's copies of Wine's own files with links to the files in the image."""
    def content(file):
        with open(file, 'rb') as f:
            return hashlib.sha1(f.read()).digest()
    originals = {content(e.path): e.path for folder in WINE_FILES for sub in os.scandir(folder)
                 if sub.name.endswith('-windows') for e in os.scandir(sub.path) if e.is_file()}
    for folder, _, files in os.walk(os.path.join(drive_c(prefix), 'windows')):
        for name in files:
            file = os.path.join(folder, name)
            if not os.path.islink(file) and (original := originals.get(content(file))):
                os.remove(file)
                os.symlink(original, file)


def create(game, who=''):
    """A new prefix for this game. It is called <slug>.new until keep(), so that one that was not
    finished is never played."""
    new = path(game['slug'], who) + '.new'
    shutil.rmtree(new, ignore_errors=True)
    subprocess.run(['cp', '-a', '--reflink=auto', TEMPLATE, new], check=True)
    exe = None if who else from_old(game, new)  # the old saved games are nobody else's
    if exe:
        write(os.path.join(new, NOTE), exe)
    return new


def keep(new):
    run(new, 'wineserver', '-k')
    run(new, 'wineserver', '-w')
    os.rename(new, new.removesuffix('.new'))


def installed(prefix):
    """The program of a game that was installed in this prefix, or None."""
    try:
        with open(os.path.join(prefix, NOTE), encoding='utf-8') as f:
            exe = os.path.join(drive_c(prefix), f.read().strip())
    except FileNotFoundError:
        return None
    return exe if os.path.isfile(exe) else None


# --- from the shared prefix --------------------------------------------------------------

def old_programs():
    """{slug: program under C:} of the games that are installed in the old prefix."""
    found = {slug: c['exe'] for slug, c in discs.SPECIAL.items()}
    for note in glob.glob(os.path.join(OLD_C, 'Spil', '*.txt')):
        with open(note, encoding='utf-8') as f:
            exe = f.read().strip()
        if exe.startswith(OLD_C + '/'):
            found[os.path.basename(note)[:-4]] = os.path.relpath(exe, OLD_C)
    return {slug: exe for slug, exe in found.items() if os.path.isfile(os.path.join(OLD_C, exe))}


def from_old(game, new):
    """Bring over what the game may have in the old prefix: everything but Wine's own files and the
    other games. Returns the installed program, if the game has one."""
    slug = game['slug']
    if not os.path.isdir(OLD_C) or not os.path.exists(KNOWN):
        return None
    with open(KNOWN, encoding='utf-8') as f:
        if slug not in json.load(f):
            return None
    programs = old_programs()
    mine = programs.get(slug)
    if not mine and (slug in discs.SPECIAL or game.get('auto')):
        return None  # was never installed there
    own = os.path.dirname(mine) + '/' if mine else None
    others = {os.path.dirname(exe) for s, exe in programs.items() if s != slug} - {''}
    others = {o for o in others if not own or not (own.startswith(o + '/') or (o + '/').startswith(own))}
    for folder, dirs, files in os.walk(OLD_C):
        rel = os.path.relpath(folder, OLD_C)
        rel = '' if rel == '.' else rel
        # links to folders are in dirs, but walk does not enter them
        files += [d for d in dirs if os.path.islink(os.path.join(folder, d))]
        dirs[:] = [d for d in dirs if os.path.join(rel, d) not in others]
        target = os.path.join(drive_c(new), rel)
        os.makedirs(target, exist_ok=True)
        for name in files:
            source, copy = os.path.join(folder, name), os.path.join(target, name)
            if rel == 'Spil' and name.endswith(('.txt', '.before')):
                continue
            if os.path.lexists(copy):
                if os.path.islink(source) or same(source, copy, rel):
                    continue
                os.remove(copy)
            shutil.copy2(source, copy, follow_symlinks=False)
    for name in ('system.reg', 'user.reg', 'userdef.reg'):
        shutil.copy2(os.path.join(OLD, name), new)
    return mine


def same(source, copy, rel):
    # reading all of Wine's 1.4 GB twice would take long; there the size is enough
    if rel.split('/')[0] == 'windows' and os.path.islink(copy):
        return os.path.getsize(source) == os.path.getsize(copy)
    return filecmp.cmp(source, copy, shallow=False)
