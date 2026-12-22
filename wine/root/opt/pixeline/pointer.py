"""Keeps the pointer of a game that adds up mouse movements in step with the real one.

Such a game misses movements while it loads, and from then on its pointer is off. It does stop at
the edge of the screen, though: a push into the top left corner and back puts it right. This does
that whenever the pointer has been still for a moment. The game also notices a button only when the
pointer moves, so every press and release gets a nudge. With the argument `nudge` it does only that,
for games that follow the pointer properly but ignore a tap where it already was. Runs until its
display (DISPLAY) closes."""
import ctypes, sys, time

x11 = ctypes.CDLL('libX11.so.6')
x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x11.XDefaultRootWindow.restype = ctypes.c_ulong
x11.XQueryPointer.argtypes = [ctypes.c_void_p, ctypes.c_ulong] + [ctypes.c_void_p] * 7
x11.XWarpPointer.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong] + [ctypes.c_int] * 6
x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
display = x11.XOpenDisplay(None)
root = x11.XDefaultRootWindow(display)
BUTTONS = 0x1f00
# seconds without movement; the later ones are for slow scene changes
STILL = () if 'nudge' in sys.argv else (0.7, 2, 4, 7, 11)


def state():
    ids, xy, mask = (ctypes.c_ulong * 2)(), (ctypes.c_int * 4)(), ctypes.c_uint()
    at = [ctypes.byref(ids, i * ctypes.sizeof(ctypes.c_ulong)) for i in range(2)]
    at += [ctypes.byref(xy, i * ctypes.sizeof(ctypes.c_int)) for i in range(4)]
    x11.XQueryPointer(display, root, *at, ctypes.byref(mask))
    return xy[0], xy[1], mask.value & BUTTONS


def warp(x, y):
    x11.XWarpPointer(display, 0, root, 0, 0, 0, 0, x, y)
    x11.XSync(display, 0)


def nudge(x, y):
    for _ in range(2):
        time.sleep(0.02)
        if state()[:2] != (x, y):  # moving already
            return
        warp(x - 1 if x else 1, y)
        time.sleep(0.02)
        warp(x, y)


last, since, step, landed = (0, 0, 0), time.time(), 0, True
while True:
    now = state()
    if now[2] != last[2]:
        nudge(*now[:2])
        landed = True
    elif now[:2] != last[:2]:
        landed = False
    elif not landed:  # it has just come to rest: let the game see what it is on before the press
        landed = True
        if not STILL:
            nudge(*now[:2])
    if now != last or now[2]:
        last, since, step = now, time.time(), 0
    elif step < len(STILL) and time.time() - since >= STILL[step]:
        step += 1
        warp(9999, 9999)  # from here the way to the corner is longer than any error
        time.sleep(0.06)
        warp(0, 0)
        time.sleep(0.12)  # the game must see the corner before the way back
        if state()[:2] == (0, 0):  # else the player has moved it meanwhile
            warp(*now[:2])
    time.sleep(0.01)
