#!/usr/bin/env python3
"""See and drive one X11 window, found by its title. Touches no other window and not the real mouse.

  xwin.py TITLE shot OUT.png
  xwin.py TITLE click X Y [N] [ctrl] [shift]  (pixels from the window's top left; N clicks in a row)
  xwin.py TITLE down X Y         (press and hold the left button; then `motion`, then `up`)
  xwin.py TITLE motion X Y       (move with the left button held; X and Y may be outside)
  xwin.py TITLE up X Y
  xwin.py TITLE scroll X Y N [shift]  (N wheel notches at X Y; positive scrolls down)
  xwin.py TITLE type TEXT
  xwin.py TITLE key NAME [ctrl] [shift]   (X11 key names: Return, BackSpace, Left, z)
  xwin.py TITLE lag X Y W H N  (type N letters, timing how long each takes to show in that area)

TITLE@2 is the second oldest window with that title.
Start the app with WAYLAND_DISPLAY unset, or it opens a Wayland window this cannot find.
"""
import ctypes as C
import sys
import time

from PIL import Image, ImageChops

X = C.CDLL("libX11.so.6")
W, P, I, U, L = C.c_ulong, C.c_void_p, C.c_int, C.c_uint, C.c_ulong


class XImage(C.Structure):
    _fields_ = [("w", I), ("h", I), ("xo", I), ("fmt", I), ("data", P), ("bo", I), ("bu", I),
                ("bbo", I), ("pad", I), ("depth", I), ("bpl", I), ("bpp", I)]


class Input(C.Structure):  # XKeyEvent, XButtonEvent and XMotionEvent share this layout
    _fields_ = [("type", I), ("serial", L), ("send_event", I), ("display", P), ("window", W),
                ("root", W), ("subwindow", W), ("time", L), ("x", I), ("y", I), ("x_root", I),
                ("y_root", I), ("state", U), ("detail", U), ("same_screen", I)]


class Event(C.Union):
    _fields_ = [("input", Input), ("pad", C.c_long * 24)]


def sig(name, res, *args):
    f = getattr(X, name)
    f.restype, f.argtypes = res, args


sig("XOpenDisplay", P, C.c_char_p)
sig("XDefaultRootWindow", W, P)
sig("XQueryTree", I, P, W, C.POINTER(W), C.POINTER(W), C.POINTER(C.POINTER(W)), C.POINTER(U))
sig("XFetchName", I, P, W, C.POINTER(C.c_char_p))
sig("XGetGeometry", I, P, W, C.POINTER(W), *[C.POINTER(I)] * 2, *[C.POINTER(U)] * 4)
sig("XGetImage", C.POINTER(XImage), P, W, I, I, U, U, L, I)
sig("XTranslateCoordinates", I, P, W, W, I, I, C.POINTER(I), C.POINTER(I), C.POINTER(W))
sig("XSendEvent", I, P, W, I, C.c_long, C.POINTER(Event))
sig("XSync", I, P, I)
sig("XStringToKeysym", L, C.c_char_p)
sig("XKeysymToKeycode", C.c_ubyte, P, L)
sig("XkbKeycodeToKeysym", L, P, C.c_ubyte, I, I)

SHIFT, CTRL, BUTTON1 = 1, 4, 256


def find(d, w, title):
    """Every window with this title, oldest first."""
    name = C.c_char_p()
    X.XFetchName(d, w, C.byref(name))
    found = [w] if name.value and name.value.decode(errors="replace") == title else []
    root, parent, kids, n = W(), W(), C.POINTER(W)(), U()
    X.XQueryTree(d, w, C.byref(root), C.byref(parent), C.byref(kids), C.byref(n))
    return sorted(found + [f for i in range(n.value) for f in find(d, kids[i], title)])


def send(d, w, kind, mask, x=0, y=0, state=0, detail=0, pause=0.03):
    root = X.XDefaultRootWindow(d)
    rx, ry, child = I(), I(), W()
    X.XTranslateCoordinates(d, w, root, x, y, C.byref(rx), C.byref(ry), C.byref(child))
    e = Event()
    e.input = Input(kind, 0, 1, d, w, root, 0, int(time.monotonic() * 1000) & 0xFFFFFFFF,
                    x, y, rx.value, ry.value, state, detail, 1)
    X.XSendEvent(d, w, 0, mask, C.byref(e))
    X.XSync(d, 0)
    time.sleep(pause)


def press(d, w, keysym, state=0):
    code = X.XKeysymToKeycode(d, keysym)
    if not code:
        sys.exit(f"no key for keysym {keysym:#x}")
    if X.XkbKeycodeToKeysym(d, code, 0, 0) != keysym and X.XkbKeycodeToKeysym(d, code, 0, 1) == keysym:
        state |= SHIFT
    send(d, w, 2, 1, state=state, detail=code)
    send(d, w, 3, 2, state=state, detail=code)


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    title, verb, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    d = X.XOpenDisplay(None)
    if not d:
        sys.exit("cannot open the X11 display")
    title, _, nth = title.partition("@")
    found = find(d, X.XDefaultRootWindow(d), title)
    w = found[int(nth or 1) - 1] if len(found) >= int(nth or 1) else None
    if not w:
        sys.exit(f"no X11 window titled {title!r}")
    if verb == "shot":
        root, x, y, g = W(), I(), I(), [U() for _ in range(4)]
        X.XGetGeometry(d, w, C.byref(root), C.byref(x), C.byref(y), *[C.byref(v) for v in g])
        i = X.XGetImage(d, w, 0, 0, g[0].value, g[1].value, 0xFFFFFFFF, 2).contents
        Image.frombytes("RGB", (i.w, i.h), C.string_at(i.data, i.bpl * i.h), "raw", "BGRX", i.bpl).save(args[0])
        print(f"saved {args[0]} {i.w}x{i.h}")
    elif verb == "lag":
        x, y, width, height, count = map(int, args)
        def look():
            i = X.XGetImage(d, w, x, y, width, height, 0xFFFFFFFF, 2).contents
            pixels = C.string_at(i.data, i.bpl * i.h)
            X.XDestroyImage(C.byref(i))
            return Image.frombytes("RGB", (i.w, i.h), pixels, "raw", "BGRX", i.bpl).convert("L")
        code, times = X.XKeysymToKeycode(d, ord("m")), []
        for _ in range(count):
            before, start = look(), time.monotonic()
            send(d, w, 2, 1, detail=code, pause=0)
            send(d, w, 3, 2, detail=code, pause=0)
            # A blinking cursor changes fewer pixels than this.
            while sum(ImageChops.difference(before, look()).point(lambda v: v > 24, "1").histogram()[1:]) <= 60:
                if time.monotonic() - start > 5:
                    sys.exit("nothing changed in 5 seconds")
            times.append((time.monotonic() - start) * 1000)
            time.sleep(0.15)
        times.sort()
        print(f"key to screen: half within {times[count // 2]:.0f} ms, slowest {times[-1]:.0f} ms")
    elif verb == "click":
        x, y = int(args[0]), int(args[1])
        rest = args[2:]
        count = int(rest.pop(0)) if rest and rest[0].isdigit() else 1
        state = sum({"ctrl": CTRL, "shift": SHIFT}[m] for m in rest)
        send(d, w, 6, 64, x, y, state)
        for _ in range(count):
            send(d, w, 4, 4, x, y, state, 1)
            send(d, w, 5, 8, x, y, state | BUTTON1, 1)
    elif verb == "down":
        x, y = int(args[0]), int(args[1])
        send(d, w, 6, 64, x, y)
        send(d, w, 4, 4, x, y, 0, 1)
    elif verb == "motion":
        send(d, w, 6, 64, int(args[0]), int(args[1]), BUTTON1)
    elif verb == "up":
        send(d, w, 5, 8, int(args[0]), int(args[1]), BUTTON1, 1)
    elif verb == "scroll":
        x, y, n = int(args[0]), int(args[1]), int(args[2])
        state = SHIFT if "shift" in args[3:] else 0
        send(d, w, 6, 64, x, y, state)
        for _ in range(abs(n)):
            button = 5 if n > 0 else 4
            send(d, w, 4, 4, x, y, state, button)
            send(d, w, 5, 8, x, y, state, button)
    elif verb == "type":
        for ch in args[0]:
            press(d, w, 0xFF0D if ch == "\n" else ord(ch) if ord(ch) < 256 else 0x1000000 + ord(ch))
    elif verb == "key":
        sym = X.XStringToKeysym(args[0].encode())
        if not sym:
            sys.exit(f"unknown key {args[0]!r}")
        press(d, w, sym, sum({"ctrl": CTRL, "shift": SHIFT}[m] for m in args[1:]))
    else:
        sys.exit(__doc__)


main()
