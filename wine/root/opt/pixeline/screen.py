"""Makes a game fill the tablet. Most of the games draw 640x480 in the middle of an 800x600 screen
with a plain border around it. Watch that border; while it is empty, the stream shows only the
middle, and the browser scales that up."""
import ctypes, os, subprocess, time

FULL, SMALL = (800, 600), (640, 480)
SELKIES = '/opt/selkies/bin/selkies'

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


def resize(size):
    subprocess.run([SELKIES, 'resize', '%dx%d' % size], env=dict(os.environ, DISPLAY=':1'),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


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

    def empty(self):
        """True if the border is one colour and the middle is not just that same colour."""
        (w, h), (sw, sh) = FULL, SMALL
        dx, dy = (w - sw) // 2, (h - sh) // 2
        ox, oy = dx - 4, dy - 4  # some games have a thin line around their picture
        border = set()
        for part in ((0, 0, w, oy), (0, h - oy, w, oy), (0, oy, ox, h - 2 * oy), (w - ox, oy, ox, h - 2 * oy)):
            border |= self.pixels(*part)
            if len(border) > 1:
                return False
        # its outermost lines tell a game that fills 640x480 from a small box on an empty screen
        edge = self.pixels(dx, dy + 40, 8, sh - 80), self.pixels(w - dx - 8, dy + 40, 8, sh - 80)
        return all(len(e - border) > 0 for e in edge)

    def close(self):
        x11.XCloseDisplay(self.display)


def watch(running, current, show):
    """Until running() is false: call show(size) whenever the game's picture changes size.
    current() is the size the stream has now: Selkies sets it back when a player reconnects."""
    border, wanted, seen = Border(), FULL, 0
    if not border.display:
        return
    while running():
        time.sleep(0.5)
        size = SMALL if border.empty() else FULL
        seen = seen + 1 if size != wanted else 0
        # go back at once when something is drawn in the border; go in only when it stays empty
        if seen >= (1 if size == FULL else 4):
            wanted, seen = size, 0
        if current() != wanted:
            show(wanted)
            time.sleep(1)
    border.close()
