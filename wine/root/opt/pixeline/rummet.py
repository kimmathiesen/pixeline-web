"""Installs Opdag rummet med Mik Mekanik without its own start program.

Mikrum.exe on the disc is wrapped in SafeDisc, which does not run under Wine. The game itself is
plain Director 9 films and casts, and any Director 9 projector can play them. The one from
Pixeline - I det Vilde Westen is not protected; it opens `Scenes\\00` at the marker `splash`, so the
game's films go in Scenes and its menu film becomes 00.dxr, with that marker added."""
import glob, os, shutil, struct, subprocess, tempfile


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


def install(disc, player_disc, exe):
    """Lay the game out around `exe`, which is copied last: it marks a finished install."""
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
        subprocess.run(['unshield', '-d', tmp, '-g', 'App Executables', 'x', os.path.join(disc, 'data1.cab')],
                       check=True, stdout=subprocess.DEVNULL)
        shutil.copy(glob.glob(tmp + '/**/Data.cst', recursive=True)[0], scenes)
    add_marker(os.path.join(scenes, 'LbMenu.dxr'), os.path.join(scenes, '00.dxr'), 1, b'splash')
    shutil.copy(player, exe)
