"""Makes a game fill the tablet. The stream is 1024x768, but the menu and most games use only the
middle 800x600 of it; the page (web/app.js) shows just that part, enlarged. Many games even draw
640x480 in the middle of 800x600 with a plain border around it. Watch that border, and tell the page
to show still less while it is empty. Making the stream itself smaller does not work: Selkies does not
make it larger again before the player reconnects."""
import ctypes, time

FULL, SMALL = (800, 600), (640, 480)
# read by the page once a second
NOTE = '/usr/share/selkies/web/cd-screen.txt'

x11 = ctypes.CDLL('libX11.so.6')
x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XDefaultRootWindow.argtypes = x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
x11.XDefaultRootWindow.restype = ctypes.c_ulong
x11.XGetImage.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
                          ctypes.c_uint, ctypes.c_ulong, ctypes.c_int]


class XImage(ctypes.Structure):
    _fields_ = [(n, ctypes.c_int) for n in ('width', 'height', 'xoffset', 'format')] + [
        ('data', ctypes.POINTER(ctypes.c_char))] + [
        (n, ctypes.c_int) for n in ('byte_order', 'bitmap_unit', 'bitmap_bit_order', 'bitmap_pad',
                                    'depth', 'bytes_per_line', 'bits_per_pixel')]


x11.XGetImage.restype = ctypes.POINTER(XImage)
x11.XFree.argtypes = [ctypes.c_void_p]


def show(size):
    """Tell the page how much of the middle of the screen to show."""
    try:
        with open(NOTE, 'w') as f:
            f.write('%dx%d' % size)
    except OSError as e:
        print('skærmstørrelse:', e, flush=True)


class Border:
    """The part of the game's screen outside the middle 640x480."""
    def __init__(self, display=':2'):
        self.display = x11.XOpenDisplay(display.encode())
        self.root = x11.XDefaultRootWindow(self.display) if self.display else 0

    def pixels(self, x, y, w, h):
        image = x11.XGetImage(self.display, self.root, x, y, w, h, 0xffffffff, 2)
        i, step = image.contents, image.contents.bits_per_pixel // 8
        data = b''.join(i.data[n * i.bytes_per_line:n * i.bytes_per_line + w * step] for n in range(h))
        x11.XFree(i.data)
        x11.XFree(image)
        return {data[n:n + step] for n in range(0, len(data), step)}

    def empty(self, small):
        """True if the border is one colour and the middle is not just that same colour. For a game
        already known to be small the border is enough: a dark scene may be dark up to its edge."""
        (w, h), (sw, sh) = FULL, SMALL
        dx, dy = (w - sw) // 2, (h - sh) // 2
        ox, oy = dx - 4, dy - 4  # some games have a thin line around their picture
        border = set()
        for part in ((0, 0, w, oy), (0, h - oy, w, oy), (0, oy, ox, h - 2 * oy), (w - ox, oy, ox, h - 2 * oy)):
            border |= self.pixels(*part)
            if len(border) > 1:
                return False
        if small:
            return True
        # its outermost lines tell a game that fills 640x480 from a small box on an empty screen
        edge = self.pixels(dx, dy + 40, 8, sh - 80), self.pixels(w - dx - 8, dy + 40, 8, sh - 80)
        return all(len(e - border) > 0 for e in edge)

    def close(self):
        x11.XCloseDisplay(self.display)


def watch(running, screen):
    """Until running() is false: keep the page informed of the size of the game's picture. `screen` is
    the size of the game's own screen, as text."""
    screen = tuple(int(n) for n in screen.split('x'))
    if screen != FULL:
        show(screen)
        while running():
            time.sleep(0.5)
        show(FULL)
        return
    border, shown, seen = Border(), FULL, 0
    if not border.display:
        return
    while running():
        time.sleep(0.5)
        size = SMALL if border.empty(shown == SMALL) else FULL
        seen = seen + 1 if size != shown else 0
        # go back at once when something is drawn in the border; go in only when it stays empty
        if seen >= (1 if size == FULL else 4):
            show(size)
            shown, seen = size, 0
    border.close()
    show(FULL)
