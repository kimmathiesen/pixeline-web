"""Installs the games whose own program is wrapped in SafeDisc, which does not run under Wine.
Each one gets an unprotected program that can play its files. The program is copied last, since
its presence marks a finished install."""
import glob, os, re, shutil, struct, subprocess, tempfile


def add_marker(source, target, frame, name):
    """Copy a little-endian Director film with one more frame marker in it."""
    film = bytearray(open(source, 'rb').read())
    if film[:4] != b'XFIR' or film[12:16] != b'pami':
        raise ValueError(f'{source}: not a film of the expected kind')
    index = struct.unpack_from('<I', film, 24)[0]
    header, size, _, used = struct.unpack_from('<HHII', film, index + 8)
    entries = [index + 8 + header + i * size for i in range(used)]
    entry = next(e for e in entries if film[e:e + 4] == b'BLWV')  # VWLB: the markers
    old = struct.unpack_from('<I', film, entry + 8)[0] + 8
    count = struct.unpack_from('>H', film, old)[0]
    marks = [struct.unpack_from('>HH', film, old + 2 + 4 * i) for i in range(count)]
    names = old + 2 + 4 * count + 4
    ends = [m[1] for m in marks[1:]] + [struct.unpack_from('>I', film, names - 4)[0]]
    markers = [(f, bytes(film[names + a:names + b])) for (f, a), b in zip(marks, ends)]
    head, text = struct.pack('>H', count + 1), b''
    for f, label in sorted(markers + [(frame, name)], key=lambda m: m[0]):
        head += struct.pack('>HH', f, len(text))
        text += label
    chunk = head + struct.pack('>I', len(text)) + text
    chunk += b'\0' * (len(chunk) % 2)
    film += b'\0' * (len(film) % 2)
    struct.pack_into('<II', film, entry + 4, len(chunk), len(film))
    film += b'BLWV' + struct.pack('<I', len(chunk)) + chunk
    struct.pack_into('<I', film, 4, len(film) - 8)
    with open(target, 'wb') as f:
        f.write(film)


def unpack_cab(disc, group, folder):
    subprocess.run(['unshield', '-d', folder, '-g', group, 'x', os.path.join(disc, 'data1.cab')],
                   check=True, stdout=subprocess.DEVNULL)


def rummet(disc, player_disc, exe):
    """Opdag rummet med Mik Mekanik is plain Director 9 films and casts, which any Director 9
    projector can play. The one from Pixeline - I det Vilde Westen opens `Scenes\\00` at the marker
    `splash`, so the films go in Scenes and the menu film becomes 00.dxr, with that marker added."""
    folder = os.path.dirname(exe)
    scenes = os.path.join(folder, 'Scenes')
    player = glob.glob(os.path.join(player_disc, '*', 'Pixeline 9 DK.exe'))[0]
    os.makedirs(os.path.join(folder, 'Data', 'General'), exist_ok=True)  # the player writes a test file here
    # The game looks for all its files next to its films. There must be only one Data.cst (the
    # saved players), or some scenes save in one copy and some in the other.
    for source, target in (('ToHD/Movies', scenes), ('Movies', scenes), ('ToHD/Sound', scenes + '/Sound'),
                           ('ToHD/Xtras', folder + '/Xtras')):
        shutil.copytree(os.path.join(disc, source), target, dirs_exist_ok=True)
    os.makedirs(os.path.join(scenes, 'Plugins'), exist_ok=True)
    shutil.copy(os.path.join(disc, 'ToHD/Data/Mulle.vst'), scenes)
    with tempfile.TemporaryDirectory() as tmp:
        unpack_cab(disc, 'App Executables', tmp)
        shutil.copy(glob.glob(tmp + '/**/Data.cst', recursive=True)[0], scenes)
    add_marker(os.path.join(scenes, 'LbMenu.dxr'), os.path.join(scenes, '00.dxr'), 1, b'splash')
    shutil.copy(player, exe)


def fly(disc, program, exe):
    """Byg fly med Mulle Meck: the German edition was published without SafeDisc, and the rest of
    its engine is the same, file for file. Its program plays the Danish disc's data."""
    folder = os.path.dirname(exe)
    with tempfile.TemporaryDirectory() as tmp:
        unpack_cab(disc, 'System Files', tmp)
        shutil.copytree(os.path.join(tmp, 'System_Files'), folder, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('*.exe'), copy_function=shutil.copyfile)
    for name in ('data.up', 'map.up', 'sounds.up'):  # half a gigabyte: point at the unpacked disc
        link = os.path.join(folder, name)
        if not os.path.lexists(link):
            os.symlink(os.path.join(disc, name), link)
    for name in ('User', 'Save'):  # without these the game silently saves nothing
        os.makedirs(os.path.join(folder, 'Data', name), exist_ok=True)
    config = os.path.join(folder, 'config.ini')
    with open(config, encoding='latin1') as f:
        text = f.read()
    with open(config, 'w', encoding='latin1') as f:  # skip the question about 3D graphics
        f.write(text.replace('setupwindow true', 'setupwindow false').replace('gtDirect3d', 'gtSoftware'))
    shutil.copy(program, exe)


# Programs on a disc or in its installer that are not the game itself.
HELPERS = re.compile(r'setup|install|launcher|autorun|cdmenu|_isdel|mkcapdir|mmsuper|ikernel|isbew|confman|directx|dxmedia|'
                     r'acro|quicktime|qt\d|unins|unifish|shockwave|flash|vcredist|\bupdate', re.I)
# File groups of an InstallShield cabinet that a Danish player does not need.
OTHER_GROUPS = re.compile(r'^<|direct ?x|superstarter|acrobat|quicktime|engine files|'
                          r' (N|S|D|F|NO|SE|SF|FI|UK|US|DE|NL|EN)$|norw|swed|finn|germ|dutch|engl', re.I)


def cabinet(disc):
    """The disc's InstallShield cabinet, or None."""
    for folder, dirs, files in os.walk(disc):
        if folder.count(os.sep) - disc.count(os.sep) >= 2:
            dirs[:] = []
        for f in files:
            if f.lower() == 'data1.cab':
                return os.path.join(folder, f)
    return None


def setup_program(disc):
    """The disc's own installer: the one next to its InstallShield cabinet, else the first program
    that is called something with setup or install (or its .msi file), else one that kind() knows.
    None if there is none."""
    cab = cabinet(disc)
    folders = [os.path.dirname(cab)] if cab else [disc, *(e.path for e in os.scandir(disc) if e.is_dir())]
    for folder in folders:
        found = [f for f in sorted(os.listdir(folder)) if re.search(r'(setup|install).*\.exe$', f, re.I)
                 and not re.search(r'unins|directx|acro|quicktime|flash|shockwave', f, re.I)]
        if found:
            found += [f for f in os.listdir(folder) if f.lower().endswith('.msi') and not cab]
            return os.path.join(folder, min(found, key=lambda f: (not f.lower().endswith('.msi'), f.lower() != 'setup.exe')))
    return next((p for folder in folders for p in sorted(glob.glob(os.path.join(glob.escape(folder), '*.[eE][xX][eE]')))
                 if not HELPERS.search(os.path.basename(p)) and kind(p)), None)


def kind(program):
    """What an installer was made with, for those that can run without questions; None for others."""
    with open(program, 'rb') as f:
        start = f.read(3 << 20)
    return 'inno' if b'Inno Setup' in start else 'advanced' if b'Caphyon' in start else None


def command(setup):
    """How to run an installer; the kinds that can do without questions are told to."""
    name = os.path.basename(setup)
    if name.lower().endswith('.msi'):
        return ['msiexec', '/i', name, '/qn']
    silent = {'inno': ['/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'], 'advanced': ['/exenoui', '/qn']}
    return [name] + silent.get(kind(setup), [])


def protection(disc):
    """The copy protection that keeps the game from running from an image of its disc, or None."""
    marks = {'secdrv.sys': 'SafeDisc', '00000001.tmp': 'SafeDisc', 'cdcops.dll': 'CD-Cops', 'protect.exe': 'StarForce'}
    for folder, dirs, files in os.walk(disc):
        if folder.count(os.sep) - disc.count(os.sep) >= 1:
            dirs[:] = []
        for f in files:
            if f.lower() in marks:
                return marks[f.lower()]
            if f.lower().endswith('.exe'):
                with open(os.path.join(folder, f), 'rb') as program:
                    if b'.securom' in program.read(4096):  # the name of a section
                        return 'SecuROM'
    return None


def autorun(disc):
    """The program the disc itself starts when it is put in, unless that is a helper such as an installer."""
    try:
        inf = next(e.path for e in os.scandir(disc) if e.name.lower() == 'autorun.inf')
        with open(inf, encoding='cp1252', errors='replace') as f:
            name = re.search(r'^\s*open\s*=\s*"?([^"\r\n]+?\.exe)', f.read(), re.I | re.M).group(1)
    except (StopIteration, OSError, AttributeError):
        return None
    wanted = name.replace('\\', '/').lstrip('./').lower()
    return next((p for p in programs(disc) if os.path.relpath(p, disc).lower() == wanted), None)


def programs(folder):
    """The programs in a folder that may be a game."""
    return [os.path.join(d, f) for d, _, files in os.walk(folder) for f in files
            if f.lower().endswith('.exe') and not HELPERS.search(os.path.relpath(os.path.join(d, f), folder))
            and not kind(os.path.join(d, f))]


def program_in(folder):
    """The game's program: the biggest one that is not a helper."""
    return max(programs(folder), key=os.path.getsize, default=None)


def installshield(disc, folder):
    """Install a game without its installer: unpack the cabinet's file groups on top of each other
    in one folder, the way the installer does. Danish groups last, so that they win."""
    cab = cabinet(disc)
    listing = subprocess.run(['unshield', 'g', cab], stdout=subprocess.PIPE).stdout.decode('latin1')
    groups = [g for g in listing.splitlines()[1:] if g.strip() and not OTHER_GROUPS.search(g)]
    partial = folder + '.tmp'
    shutil.rmtree(partial, ignore_errors=True)
    for group in sorted(groups, key=lambda g: bool(re.search(r'DK|DA$|danish', g))):
        with tempfile.TemporaryDirectory(dir=os.path.dirname(folder)) as tmp:
            subprocess.run(['unshield', '-g', group, '-d', tmp, 'x', cab], stdout=subprocess.DEVNULL)
            for unpacked in os.listdir(tmp):
                shutil.copytree(os.path.join(tmp, unpacked), partial, dirs_exist_ok=True,
                                copy_function=shutil.move)
    if not program_in(partial):
        raise RuntimeError('intet spil i ' + cab)
    os.rename(partial, folder)
