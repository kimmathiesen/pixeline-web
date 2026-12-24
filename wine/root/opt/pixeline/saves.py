"""Copies of saved games: one is taken whenever a game ends or is put on pause and something has
changed, and the player can go back to any of the last KEEP. Games save in two places: in their own
prefix, and some in the folder of their disc in /config/games. All players share that folder, so what
a player's game has written there is swapped when another one plays it.

/config/saves/<player>/<slug>/<time>.json lists the files of one copy, and blobs/ beside it holds each
different file once, compressed, by its SHA-1. The first player, who has no name, is called NOBODY there."""
import glob, gzip, hashlib, json, os, re, shutil, subprocess, threading, time
import prefixes

HOME = '/config/saves'
NOBODY = '_'
KEEP = 20
LIMIT = 64 << 20  # no saved game is larger
REGISTRY = ('user.reg', 'system.reg', 'userdef.reg')
PROGRAM = ('.exe', '.dll', '.ocx', '.x32', '.lnk', '.url')
lock = threading.RLock()


def folder(slug, who):
    return os.path.join(HOME, who or NOBODY, slug)


def times(slug, who):
    """The copies there are, oldest first."""
    try:
        return sorted(f[:-5] for f in os.listdir(folder(slug, who)) if re.fullmatch(r'\d+\.json', f))
    except FileNotFoundError:
        return []


def manifest(slug, who, when):
    with open(os.path.join(folder(slug, who), when + '.json'), encoding='utf-8') as f:
        return json.load(f)


def latest(slug, who):
    found = times(slug, who)
    return manifest(slug, who, found[-1]) if found else None


# --- what counts as saved ------------------------------------------------------------------

def changed_since(stat, moment):
    # some discs have files from the year 2113
    return moment < stat.st_mtime < time.time() + 86400 and stat.st_size <= LIMIT


def files_under(top, skip=lambda rel, name: False):
    for here, dirs, files in os.walk(top):
        rel = os.path.relpath(here, top)
        rel = '' if rel == '.' else rel
        dirs[:] = [d for d in dirs if not skip(rel, d)]
        for name in files:
            path = os.path.join(here, name)
            if not os.path.islink(path):
                try:
                    yield os.path.join(rel, name), os.stat(path)
                except FileNotFoundError:
                    pass


def disc_files(disc):
    """{path in the disc's folder: stat} of what games have written there since it was unpacked."""
    unpacked = os.path.getmtime(disc + '.done')
    return {rel: s for rel, s in files_under(disc) if changed_since(s, unpacked) and rel != '.windows-label'}


def made(prefix):
    """When the game was ready in this prefix; what is newer, the game has written."""
    for name in (prefixes.NOTE, '.update-timestamp'):
        if os.path.exists(os.path.join(prefix, name)):
            return os.path.getmtime(os.path.join(prefix, name))
    return 0


def prefix_files(prefix):
    """The same for a prefix, with all its small files: a game that came from the old shared prefix
    has saves that are older than the prefix. Old games keep .ini files directly in C:\\windows."""
    ready = made(prefix)
    found = {}
    for rel, s in files_under(prefixes.drive_c(prefix),
                              lambda rel, name: rel == 'windows' or name.lower() == 'temp'):
        if rel != 'winsize.txt' and (changed_since(s, ready) or
                                     s.st_size <= 256 << 10 and not rel.lower().endswith(PROGRAM)):
            found[rel] = s
    return found


def own_registry(data):
    """The games' own part of a registry file; Wine itself changes the rest all the time."""
    parts = re.split(rb'\n(?=\[)', data)
    mine = [p for p in parts if re.match(rb'\[Software\\\\(?!Wine|Microsoft|Classes|Wow6432Node\\\\(Microsoft|Classes))', p)]
    return b'\n'.join(re.sub(rb'^(\[.*\]) \d+|^#time=.*$', rb'\1', p, flags=re.M) for p in mine)


# --- taking a copy ---------------------------------------------------------------------------

def sha1(data):
    return hashlib.sha1(data).hexdigest()


def take(slug, who, prefix, disc):
    """Take a copy, unless nothing has changed since the last one. True if there is a new one."""
    with lock:
        home = folder(slug, who)
        blobs = os.path.join(home, 'blobs')
        last = latest(slug, who) or dict(prefix={}, disc={}, registry={})
        os.makedirs(blobs, exist_ok=True)

        def keep(data):
            name = sha1(data)
            path = os.path.join(blobs, name)
            if not os.path.exists(path):
                with open(path + '.part', 'wb') as f:
                    f.write(gzip.compress(data, 6))
                os.replace(path + '.part', path)
            return name

        def collect(top, files, before):
            result = {}
            for rel, s in files.items():
                old = before.get(rel)
                if old and old[1:] == [s.st_size, s.st_mtime_ns]:
                    result[rel] = old
                    continue
                try:
                    with open(os.path.join(top, rel), 'rb') as f:
                        result[rel] = [keep(f.read()), s.st_size, s.st_mtime_ns]
                except OSError as e:
                    print(f'{slug}: {rel} kom ikke med i sikkerhedskopien: {e}', flush=True)
            return result
        new = dict(prefix=collect(prefixes.drive_c(prefix), prefix_files(prefix), last['prefix']),
                   disc=collect(disc, disc_files(disc), last['disc']) if holder(slug) == who else last['disc'],
                   registry={}, own={})
        for name in REGISTRY:
            path = os.path.join(prefix, name)
            if os.path.exists(path):
                with open(path, 'rb') as f:
                    data = f.read()
                new['registry'][name], new['own'][name] = keep(data), sha1(own_registry(data))

        def content(m):
            return {part: {rel: f[0] for rel, f in m[part].items()} for part in ('prefix', 'disc')}, m.get('own')
        if times(slug, who) and content(new) == content(last):
            tidy(slug, who)
            return False
        write(slug, who, new)
        tidy(slug, who)
        return True


def write(slug, who, new):
    when = max(int(time.time()), int((times(slug, who) or ['0'])[-1]) + 1)
    prefixes.write(os.path.join(folder(slug, who), f'{when}.json'), json.dumps(new))


def tidy(slug, who):
    """Keep the newest copies, and the files they need."""
    home = folder(slug, who)
    for when in times(slug, who)[:-KEEP]:
        os.remove(os.path.join(home, when + '.json'))
    used = set()
    for when in times(slug, who):
        m = manifest(slug, who, when)
        used |= {f[0] for part in ('prefix', 'disc') for f in m[part].values()} | set(m['registry'].values())
    for name in set(os.listdir(os.path.join(home, 'blobs'))) - used:
        os.remove(os.path.join(home, 'blobs', name))


# --- putting files back -------------------------------------------------------------------------

def content_to(blobs, name, path):
    with gzip.open(os.path.join(blobs, name)) as blob, open(path, 'wb') as f:
        shutil.copyfileobj(blob, f)


def put(blobs, top, rel, file):
    name, _, mtime = file
    path = os.path.join(top, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    content_to(blobs, name, path + '.cd-part')
    os.utime(path + '.cd-part', ns=(mtime, mtime))
    os.replace(path + '.cd-part', path)


def put_disc(slug, who, disc, iso, files):
    """Make the disc's folder as it was unpacked, but for these files."""
    for rel in disc_files(disc):
        if rel not in files:
            os.remove(os.path.join(disc, rel))
            # a file that is on the disc itself comes back as it was; 7z does nothing for others
            subprocess.run(['7z', 'x', '-y', '-spd', '-o' + disc, iso, rel], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for rel, file in files.items():
        put(os.path.join(folder(slug, who), 'blobs'), disc, rel, file)


def holder_file(slug):
    return os.path.join(HOME, '.disc', slug)


def holder(slug):
    """Whose files are in the disc's folder. A name after '>' was still being put there."""
    try:
        with open(holder_file(slug), encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return ''


def forget(who):
    """Their files in the discs' folders are nobody's now, not even a new player's with the same name."""
    for file in glob.glob(os.path.join(HOME, '.disc', '*')):
        slug = os.path.basename(file)
        if holder(slug) == who:
            prefixes.write(file, '>' + who)


def insert(slug, who, disc, iso):
    """Before a game starts: put this player's files in the disc's folder."""
    with lock:
        now = holder(slug)
        if now == who:
            return
        # there may be files from before the game got a prefix of its own
        if not now.startswith('>') and (os.path.isdir(prefixes.path(slug, now)) or disc_files(disc)):
            take(slug, now, prefixes.path(slug, now), disc)
        os.makedirs(os.path.dirname(holder_file(slug)), exist_ok=True)
        prefixes.write(holder_file(slug), '>' + who)
        put_disc(slug, who, disc, iso, (latest(slug, who) or {}).get('disc', {}))
        prefixes.write(holder_file(slug), who)


def restore(slug, who, when, disc, iso):
    """Go back to a copy. How it is now is kept as a copy too, so this can be undone."""
    with lock:
        prefix = prefixes.path(slug, who)
        if when not in times(slug, who) or not os.path.isdir(prefix):
            return False
        old = manifest(slug, who, when)
        take(slug, who, prefix, disc)
        c, blobs, ready = prefixes.drive_c(prefix), os.path.join(folder(slug, who), 'blobs'), made(prefix)
        # take() may just have dropped the oldest copy: then its files are gone too
        if not all(os.path.exists(os.path.join(blobs, name)) for name in
                   [f[0] for part in ('prefix', 'disc') for f in old[part].values()] + list(old['registry'].values())):
            return False
        for rel, s in prefix_files(prefix).items():
            # a copy without a registry is from before there was a prefix, and says nothing about it
            if old['registry'] and rel not in old['prefix'] and changed_since(s, ready):
                os.remove(os.path.join(c, rel))
        for rel, file in old['prefix'].items():
            put(blobs, c, rel, file)
        for name, blob in old['registry'].items():
            content_to(blobs, blob, os.path.join(prefix, name))
        if holder(slug) == who:
            put_disc(slug, who, disc, iso, old['disc'])
        write(slug, who, old)  # the newest copy is what insert() puts in the disc's folder
        tidy(slug, who)
        return True
