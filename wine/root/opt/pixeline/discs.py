"""The discs: unpacks the ISOs from /isos into /config/games the first time, and finds out which game
is on each and how it is started."""
import os, re, subprocess, traceback
import installers

ISO_DIR = os.environ.get('ISO_DIR', '/isos')
GAMES = '/config/games'

# Games that need more than "start the first exe on the disc", keyed by slug. The disc is then
# also shown to Wine as CD-ROM drive D: (folder plus ISO, so the volume label is right).
#   exe     installed game, as a path under C:  (missing -> `copy` or `setup` first)
#   copy    (file pattern on the disc, folder under C:) pairs that install the game; exe last
#   install function(disc, the thing in `needs` or `program`, exe) that installs the game, not `copy`
#   needs   slug of another game this one borrows files from; without it the game is not shown
#   program file next to the ISOs that the game runs with; without it the game is not shown
#   dirs    empty folders under C: that the game expects
#   setup   original installer to run from D:
#   auto    True if the disc's installer must run, with Enter for every question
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
    # the disc has the program in six languages, but it only runs once its installer has been there
    'rollercoaster-tycoon': dict(auto=True, size='640x480'),
}
# Discs that do not run under Wine yet (see TODO.md); kept out of the menu. Copy-protected ones are
# left out by installers.protection().
HIDDEN = {'pixeline-skolehjaelp-goer-laering-til-leg', 'pixeline-syng-og-leg', 'pixeline-jungleskatten',
          'bamse-og-soeroeverskatten', 'rasmus-klump-3-spil-paa-n-cd',
          'thomas-og-tim', 'thomas-og-tim-2', 'magnus-myggen-leg-og-laer'}


# The menu shows the games by series: (its name, what the titles of its games contain). The first
# match counts.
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


def add(games, iso, say=lambda text: None):
    """Unpack one disc if need be, and add its game to the dict {slug: game} unless it cannot run."""
    dest = os.path.join(GAMES, slugify(os.path.splitext(iso)[0]))
    slug, title, disc = os.path.basename(dest), title_of(iso), os.path.join(ISO_DIR, iso)
    if not os.path.exists(dest + '.done'):
        say(title)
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
    if slug in HIDDEN or slug in games:  # the same disc as .iso and .bin
        return
    game = dict(slug=slug, title=title, disc=dest, iso=as_iso(disc, dest + '.iso'))
    cfg = SPECIAL.get(slug)
    if cfg:
        if 'program' not in cfg or os.path.exists(os.path.join(ISO_DIR, cfg['program'])):
            games[slug] = dict(cfg, **game)
    elif (lock := installers.protection(dest)):
        print(f'{iso}: kopibeskyttet med {lock}, kan kun spilles fra den rigtige disk', flush=True)
    elif (exe := find_exe(dest)):
        games[slug] = dict(game, exe=exe)
    elif installers.setup_program(dest):  # the game is inside its installer, which runs at the first tap
        games[slug] = dict(game, auto=True)
    else:
        print(f'{iso}: fandt intet spil på disken', flush=True)


def load(say, publish):
    """Go through all the discs; `publish` gets the games found so far after each."""
    os.makedirs(GAMES, exist_ok=True)
    isos = sorted(f for f in os.listdir(ISO_DIR) if f.lower().endswith(('.iso', '.bin', '.img', '.mdf'))
                  and is_disc(os.path.join(ISO_DIR, f))) if os.path.isdir(ISO_DIR) else []
    games = {}
    for i, iso in enumerate(isos):
        try:
            add(games, iso, lambda title: say(f'Pakker spil ud ({i + 1}/{len(isos)}): {title} …'))
        except Exception:  # one bad disc must not keep the others out of the menu
            print(f'{iso}: sprunget over', flush=True)
            traceback.print_exc()
        publish({slug: g for slug, g in games.items() if g.get('needs', slug) in games})


def menu(games):
    """The games as the menu shows them: [(series, [(short title, game), ...]), ...]."""
    groups = {}
    for game in games.values():
        groups.setdefault(series_of(game['title']), []).append(game)
    for name in [n for n, g in groups.items() if len(g) == 1 and n != OTHER]:
        groups.setdefault(OTHER, []).extend(groups.pop(name))
    return [(name, sorted(((short(g['title'], name), g) for g in groups[name]), key=lambda x: x[0]))
            for name in sorted(groups, key=lambda n: (n == OTHER, n))]
