#!/usr/bin/env python3
"""Generate the Evangelion icon theme (icons/Evangelion) from code.

Every icon is drawn here in the theme's "Original" palette: amber hairlines on
near-black surfaces, square corners, a chamfered corner, faint CRT scanlines,
vermilion for destructive/error states and mint for "nominal" states.

Full-colour icons are 64 px scalable SVGs (apps, places, devices, mimetypes,
status). Symbolic icons are 16 px, built only from <path>/<rect> fills so that
GTK can recolour them with the theme's foreground and its .warning/.error/
.success colours. Anything not drawn here falls back to Adwaita, then hicolor.

With --convert it also recolours icons this theme does not draw: it reads
the other installed icon themes (the current one and what it inherits,
Adwaita, hicolor, which holds the icons of installed apps, every other theme)
and /usr/share/pixmaps, maps every colour onto the palette and writes the
results under <output-dir>/converted. Symbolic icons get the ink colour. The generated theme must already be in
<output-dir>; converted icons never replace drawn ones. Converted copies stay
under their sources' licences, so they are made locally and not committed.

usage: build/icons.py [output-dir]                      generate (default: icons/Evangelion)
       build/icons.py --convert [--source THEME]... [--no-png] [output-dir]
"""
import argparse, colorsys, configparser, gzip, math, os, re, shutil, struct, subprocess, sys, zlib

DEFAULT_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "icons", "Evangelion")
OUT = DEFAULT_OUT

BG, S1, S2 = "#060405", "#0b0607", "#12090a"
ACC, INK, ALERT, LIFT, MINT = "#f08724", "#f4e8dc", "#e31c18", "#4a0700", "#5ee39b"
SYM = INK  # base fill of symbolic icons; GTK replaces it with the foreground colour
FONT = "'Share Tech Mono','DejaVu Sans Mono','Liberation Mono',monospace"

DEFS = f"""<defs>
<pattern id="sl" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="{ACC}" opacity=".08"/></pattern>
<pattern id="hz" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="4" height="8" fill="{ACC}"/></pattern>
<pattern id="hza" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="4" height="8" fill="{ALERT}"/></pattern>
</defs>"""

written = []


def save(ctx, name, svg, aliases=()):
    d = os.path.join(OUT, ctx)
    os.makedirs(d, exist_ok=True)
    if (ctx, name) in written:
        raise SystemExit(f"duplicate icon {ctx}/{name}")
    with open(os.path.join(d, name + ".svg"), "w") as f:
        f.write(svg)
    written.append((ctx, name))
    for a in aliases:
        link = os.path.join(d, a + ".svg")
        if os.path.lexists(link) or (ctx, a) in written:
            raise SystemExit(f"duplicate icon {ctx}/{a}")
        os.symlink(name + ".svg", link)
        written.append((ctx, a))


def doc64(body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">\n'
            f"{DEFS}\n{body}\n</svg>\n")


def pts(p):
    return " ".join(f"{x:g},{y:g}" for x, y in p)


# ---------------------------------------------------------------- 24-grid stroke glyphs
def pl(*p, close=False, c=None, **kw):
    tag = "polygon" if close else "polyline"
    extra = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in kw.items())
    stroke = f' stroke="{c}"' if c else ""
    return f'<{tag} points="{pts(p)}"{stroke}{extra}/>'


def ln(x1, y1, x2, y2, c=None):
    stroke = f' stroke="{c}"' if c else ""
    return f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}"{stroke}/>'


def R(x, y, w, h, c=None, **kw):
    stroke = f' stroke="{c}"' if c else ""
    extra = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in kw.items())
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"{stroke}{extra}/>'


def F(x, y, w, h, c):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{c}" stroke="none"/>'


def C(cx, cy, r, c=None):
    stroke = f' stroke="{c}"' if c else ""
    return f'<circle cx="{cx:g}" cy="{cy:g}" r="{r:g}"{stroke}/>'


def ring(cx, cy, n, r, a0=0.0):
    return [(round(cx + r * math.cos(math.radians(a0 + 360 * i / n)), 3),
             round(cy + r * math.sin(math.radians(a0 + 360 * i / n)), 3)) for i in range(n)]


def gear_pts(cx, cy, ri, ro, n=8):
    out, step = [], 360 / n
    for i in range(n):
        b = i * step
        for r, a in ((ri, b - step * .32), (ro, b - step * .2), (ro, b + step * .2), (ri, b + step * .32)):
            out.append((round(cx + r * math.cos(math.radians(a)), 3), round(cy + r * math.sin(math.radians(a)), 3)))
    return out


def star_pts(cx, cy, ro, ri):
    return [(round(cx + (ro if i % 2 == 0 else ri) * math.cos(math.radians(-90 + 36 * i)), 3),
             round(cy + (ro if i % 2 == 0 else ri) * math.sin(math.radians(-90 + 36 * i)), 3)) for i in range(10)]


def G(name, a, m):
    """Glyph `name` on a 24 px grid; `a` is the main colour, `m` the secondary."""
    g = {
        "terminal": lambda: pl((4, 7), (10, 12), (4, 17)) + ln(12, 18, 20, 18, m),
        "lines": lambda: ln(4, 6, 20, 6) + ln(4, 10, 20, 10) + ln(4, 14, 17, 14) + ln(4, 18, 13, 18),
        "download": lambda: ln(12, 3, 12, 15) + pl((7, 10), (12, 15), (17, 10)) + ln(4, 20, 20, 20, m),
        "music": lambda: pl((9, 17), (9, 5), (20, 3), (20, 15)) + F(4, 15, 6, 5, a) + F(15, 13, 6, 5, a),
        "picture": lambda: R(3, 5, 18, 14) + pl((3, 17), (9, 11), (13, 15), (16, 12), (21, 17)) + F(15, 8, 3, 3, m),
        "video": lambda: R(2, 6, 14, 12) + pl((16, 10), (22, 7), (22, 17), (16, 14), close=True) + F(5, 9, 3, 3, m),
        "template": lambda: R(4, 4, 16, 16, stroke_dasharray="3 2") + ln(8, 9, 16, 9) + ln(8, 13, 14, 13),
        "share": lambda: ln(7, 12, 17, 6) + ln(7, 12, 17, 18) + F(3, 10, 5, 5, a) + F(16, 3, 5, 5, m) + F(16, 16, 5, 5, m),
        "globe": lambda: C(12, 12, 9) + '<ellipse cx="12" cy="12" rx="4" ry="9"/>' + ln(3, 12, 21, 12) + ln(5, 7, 19, 7) + ln(5, 17, 19, 17),
        "home": lambda: pl((2, 12), (12, 3), (22, 12)) + pl((5, 10), (5, 21), (19, 21), (19, 10)) + F(10, 14, 4, 7, m),
        "desktop": lambda: R(3, 4, 18, 12) + ln(12, 16, 12, 20) + ln(7, 20, 17, 20) + F(6, 7, 5, 2, m),
        "bookmark": lambda: pl((6, 3), (18, 3), (18, 21), (12, 16), (6, 21), close=True) + F(10, 7, 4, 2, m),
        "clock": lambda: C(12, 12, 9) + pl((12, 6), (12, 12), (16, 15), c=m),
        "gear": lambda: pl(*gear_pts(12, 12, 7.2, 10), close=True) + R(9, 9, 6, 6, c=m),
        "editor": lambda: ln(3, 5, 15, 5) + ln(3, 9, 12, 9) + ln(3, 13, 8, 13) + pl((9, 17), (18, 8), (21, 11), (12, 20), (8, 21), close=True, c=m),
        "pulse": lambda: pl((2, 13), (6, 13), (8, 9), (11, 18), (14, 4), (16, 13), (22, 13), c=m) + ln(2, 21, 22, 21),
        "calc": lambda: R(5, 2, 14, 20) + F(8, 5, 8, 4, m) + "".join(F(x, y, 2.5, 2.5, a) for x in (8, 11.75, 15.5 - 2) for y in (12, 15.5, 19 - 1)),
        "box": lambda: pl((3, 7), (12, 3), (21, 7), (21, 17), (12, 21), (3, 17), close=True) + pl((3, 7), (12, 11), (21, 7)) + ln(12, 11, 12, 21) + pl((7.5, 5), (16.5, 9), c=m),
        "help": lambda: pl((7, 8), (7, 4), (17, 4), (17, 11), (12, 11), (12, 15)) + F(10.75, 18, 2.5, 2.5, m),
        "mail": lambda: R(2, 5, 20, 14) + pl((2, 5), (12, 13), (22, 5)) + ln(2, 19, 9, 12) + ln(22, 19, 15, 12),
        "calendar": lambda: R(3, 5, 18, 16) + F(3, 5, 18, 4, a) + ln(8, 2, 8, 6) + ln(16, 2, 16, 6) + "".join(F(x, y, 2.5, 2.5, m if (x, y) == (15, 15) else a) for x in (6, 10.5, 15) for y in (11, 15)),
        "screenshot": lambda: pl((3, 8), (3, 3), (8, 3)) + pl((16, 3), (21, 3), (21, 8)) + pl((21, 16), (21, 21), (16, 21)) + pl((8, 21), (3, 21), (3, 16)) + F(9.5, 9.5, 5, 5, m),
        "users": lambda: R(8, 3, 8, 8) + pl((3, 21), (3, 17), (7, 14), (17, 14), (21, 17), (21, 21)) + F(10.5, 5.5, 3, 3, m),
        "games": lambda: R(2, 7, 20, 11) + ln(5, 12.5, 11, 12.5) + ln(8, 9.5, 8, 15.5) + F(14, 9.5, 3, 3, m) + F(17.5, 13, 3, 3, m),
        "graphics": lambda: pl((3, 21), (9, 9), (15, 21), close=True) + R(12, 3, 9, 9, c=m),
        "dev": lambda: pl((8, 6), (2, 12), (8, 18)) + pl((16, 6), (22, 12), (16, 18)) + ln(14, 4, 10, 20, m),
        "science": lambda: pl((9, 3), (9, 9), (3, 21), (21, 21), (15, 9), (15, 3)) + ln(7, 3, 17, 3) + F(6.5, 15, 11, 4, m),
        "play": lambda: pl((7, 4), (19, 12), (7, 20), close=True) + F(10, 10.5, 3, 3, m),
        "office": lambda: R(3, 7, 18, 13) + pl((8, 7), (8, 4), (16, 4), (16, 7)) + ln(3, 12, 21, 12) + F(10.5, 10.5, 3, 3, m),
        "ruler": lambda: R(3, 14, 18, 6) + "".join(ln(x, 14, x, 16.5 if i % 2 else 17.5) for i, x in enumerate((6, 9, 12, 15, 18))) + pl((4, 11), (4, 3), (12, 11), close=True, c=m),
        "chip": lambda: R(6, 6, 12, 12) + F(9, 9, 6, 6, m) + "".join(ln(i, 2, i, 6) + ln(i, 18, i, 22) + ln(2, i, 6, i) + ln(18, i, 22, i) for i in (9, 12, 15)),
        "archive": lambda: R(2, 4, 20, 5) + pl((4, 9), (4, 21), (20, 21), (20, 9)) + F(9, 12, 6, 3, m),
        "font": lambda: pl((4, 21), (12, 3), (20, 21)) + ln(7.5, 14, 16.5, 14, m),
        "sheet": lambda: R(3, 4, 18, 16) + ln(3, 9, 21, 9) + ln(3, 14, 21, 14) + ln(9, 4, 9, 20) + ln(15, 4, 15, 20) + F(9, 9, 6, 5, m),
        "slides": lambda: R(3, 3, 18, 13) + F(6, 10, 3, 4, a) + F(10.5, 6, 3, 8, m) + F(15, 8, 3, 6, a) + ln(12, 16, 12, 21) + ln(8, 21, 16, 21),
        "plug": lambda: ln(8, 3, 8, 8) + ln(16, 3, 16, 8) + R(5, 8, 14, 7) + ln(12, 15, 12, 21) + F(10.5, 10, 3, 3, m),
        "trash": lambda: ln(3, 6, 21, 6) + pl((9, 6), (9, 3), (15, 3), (15, 6)) + pl((5, 6), (6, 21), (18, 21), (19, 6)) + ln(10, 10, 10, 17, m) + ln(14, 10, 14, 17, m),
        "camera": lambda: R(2, 7, 20, 13) + pl((7, 7), (9, 4), (15, 4), (17, 7)) + R(8, 10, 8, 7, c=m),
        "volume": lambda: pl((3, 9), (7, 9), (12, 4), (12, 20), (7, 15), (3, 15), close=True) + ln(16, 9, 16, 15, m) + ln(19.5, 6, 19.5, 18, m),
        "search": lambda: R(3, 3, 12, 12) + ln(15, 15, 21, 21, m),
        "power": lambda: pl((8, 5), (4, 5), (4, 20), (20, 20), (20, 5), (16, 5)) + ln(12, 2, 12, 12, m),
        "lock": lambda: R(4, 11, 16, 11) + pl((7, 11), (7, 4), (17, 4), (17, 11)) + F(10.5, 14, 3, 5, m),
        "disc": lambda: C(12, 12, 9.5) + C(12, 12, 2.5, m) + '<path d="M12,5.5 A6.5,6.5 0 0 1 18.5,12" stroke-opacity=".6"/>',
        "files": lambda: pl((3, 5), (9, 5), (11, 7), (21, 7), (21, 19), (3, 19), close=True) + ln(3, 10, 21, 10) + F(6, 13, 6, 3, m),
        "star": lambda: pl(*star_pts(12, 12.5, 10, 4.2), close=True) + F(10.75, 11.5, 2.5, 2.5, m),
        "hexagon": lambda: pl(*ring(12, 12, 6, 10, 30), close=True) + pl(*ring(12, 12, 6, 5, 30), close=True, c=m),
        "dots": lambda: "".join(F(x, y, 4, 4, m if (x, y) == (10, 10) else a) for x in (4, 10, 16) for y in (4, 10, 16)),
        "key": lambda: R(3, 7, 9, 9) + pl((12, 11.5), (21, 11.5), (21, 15)) + ln(17, 11.5, 17, 14.5) + F(6, 10, 3, 3, m),
        "warning": lambda: pl((12, 3), (22, 20), (2, 20), close=True) + ln(12, 9, 12, 14) + F(11, 16, 2, 2, a),
        "error": lambda: pl(*ring(12, 12, 8, 10, 22.5), close=True) + ln(8, 8, 16, 16) + ln(16, 8, 8, 16),
        "info": lambda: R(3, 3, 18, 18) + F(11, 6.5, 2, 2, a) + ln(12, 10.5, 12, 18),
        "eject": lambda: pl((4, 14), (12, 5), (20, 14), close=True) + ln(4, 19, 20, 19, m),
    }[name]
    return g()


def glyph(name, x, y, s, a=ACC, m=MINT, sw=1.6):
    """Place a 24-grid glyph with its top-left at (x, y), scaled by s."""
    return (f'<g transform="translate({x:g},{y:g}) scale({s:g})" fill="none" stroke="{a}" '
            f'stroke-width="{sw:g}" stroke-linecap="square" stroke-linejoin="miter">{G(name, a, m)}</g>')


def centred(name, cx, cy, s, **kw):
    return glyph(name, cx - 12 * s, cy - 12 * s, s, **kw)


# ---------------------------------------------------------------- 64 px compositions
TILE = [(5, 5), (49, 5), (59, 15), (59, 59), (5, 59)]


def tile(gname, a=ACC, m=MINT, frame=ACC, extra=""):
    p = pts(TILE)
    return doc64(
        f'<polygon points="{p}" fill="none" stroke="{frame}" stroke-width="5" opacity=".18"/>'
        f'<polygon points="{p}" fill="{S1}"/>'
        f'<polygon points="{p}" fill="url(#sl)"/>'
        f'<polygon points="{p}" fill="none" stroke="{frame}" stroke-width="2"/>'
        f'{F(9, 9, 3, 3, frame)}{F(14, 9, 3, 3, frame)}{F(19, 9, 3, 3, frame)}'
        f'{F(9, 52, 10, 2, frame)}{F(21, 52, 4, 2, frame)}{F(49, 52, 6, 2, m)}'
        f'{extra}{centred(gname, 32, 32.5, 1.25, a=a, m=m)}')


def folder(gname=None, opened=False, m=MINT):
    back = pts([(5, 13), (25, 13), (29, 18), (59, 18), (59, 57), (5, 57)])
    tab = pts([(6, 14), (24.5, 14), (27.5, 18), (6, 18)])
    front = [(5, 24), (59, 24), (59, 57), (5, 57)] if not opened else [(11, 27), (63, 27), (57, 57), (5, 57)]
    fp = pts(front)
    paper = '' if not opened else f'<polygon points="12,9 50,9 50,27 12,27" fill="{S2}" stroke="{ACC}" stroke-width="1.5" stroke-opacity=".6"/>' + \
        "".join(F(16, y, 22 if y < 20 else 14, 1.5, ACC) for y in (14, 18, 22))
    em = centred(gname, 32, 41, 0.95, a=ACC, m=m, sw=2) if gname else ""
    return doc64(
        f'<polygon points="{back}" fill="{S2}" stroke="{ACC}" stroke-width="2"/>'
        f'<polygon points="{tab}" fill="{ACC}"/>{paper}'
        f'<polygon points="{fp}" fill="{S1}"/><polygon points="{fp}" fill="url(#sl)"/>'
        f'<polygon points="{fp}" fill="none" stroke="{ACC}" stroke-width="2"/>'
        f'{F(9 if not opened else 14, 28 if not opened else 31, 18, 2, ACC)}'
        f'{F(48, 51, 7, 2, m)}{F(41, 51, 5, 2, ACC)}{em}')


DOC = pts([(10, 4), (42, 4), (54, 16), (54, 60), (10, 60)])


def document(gname, label, band=ACC, m=MINT, a=ACC):
    return doc64(
        f'<polygon points="{DOC}" fill="{S1}"/><polygon points="{DOC}" fill="url(#sl)"/>'
        f'{F(10, 46, 44, 14, band)}'
        f'<text x="32" y="56.6" text-anchor="middle" font-family="{FONT}" font-size="10.5" '
        f'font-weight="bold" letter-spacing="1" fill="{BG}">{label}</text>'
        f'<polygon points="{DOC}" fill="none" stroke="{ACC}" stroke-width="2"/>'
        f'<polygon points="42,4 42,16 54,16" fill="{S2}" stroke="{ACC}" stroke-width="2" stroke-linejoin="miter"/>'
        f'{F(14, 8, 3, 3, ACC)}{F(19, 8, 3, 3, ACC)}'
        f'{centred(gname, 32, 28, 1.05, a=a, m=m)}')


def device(body):
    return doc64(body)


def box(p, fill=S1, stroke=ACC, sw=2, scan=True):
    q = pts(p)
    return (f'<polygon points="{q}" fill="{fill}"/>' + (f'<polygon points="{q}" fill="url(#sl)"/>' if scan else "") +
            f'<polygon points="{q}" fill="none" stroke="{stroke}" stroke-width="{sw}"/>')


def rect_pts(x, y, w, h, cut=0):
    return [(x, y), (x + w - cut, y), (x + w, y + cut), (x + w, y + h), (x, y + h)]


def stroke(s, c=ACC, w=2):
    return f'<g fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="square">{s}</g>'


# ---------------------------------------------------------------- apps
APPS = {
    "utilities-terminal": ("terminal", ["org.gnome.Terminal", "org.gnome.Console", "org.gnome.Ptyxis", "gnome-terminal",
                                        "mate-terminal", "terminal", "xterm", "kgx", "Terminal", "utilities-x-terminal"]),
    "system-file-manager": ("files", ["org.gnome.Nautilus", "nautilus", "caja", "nemo", "file-manager", "org.gnome.Files",
                                      "folder-manager", "system-file-manager-root", "caja-browser"]),
    "web-browser": ("globe", ["internet-web-browser", "firefox", "firefox-esr", "org.mozilla.firefox", "chromium",
                              "chromium-browser", "org.chromium.Chromium", "google-chrome", "epiphany", "org.gnome.Epiphany"]),
    "accessories-text-editor": ("editor", ["text-editor", "org.gnome.TextEditor", "gedit", "org.gnome.gedit", "pluma", "xed",
                                           "gnome-text-editor"]),
    "preferences-system": ("gear", ["preferences-desktop", "org.gnome.Settings", "gnome-control-center", "cinnamon-settings",
                                    "mate-control-center", "systemsettings", "org.gnome.tweaks", "gnome-tweak-tool",
                                    "preferences-other", "applications-system-settings", "system-settings"]),
    "utilities-system-monitor": ("pulse", ["org.gnome.SystemMonitor", "gnome-system-monitor", "mate-system-monitor",
                                           "org.gnome.Usage", "system-monitor"]),
    "accessories-calculator": ("calc", ["org.gnome.Calculator", "gnome-calculator", "mate-calc", "calc", "galculator"]),
    "system-software-install": ("box", ["org.gnome.Software", "gnome-software", "software-store", "mintinstall",
                                        "system-software-update", "software-properties", "synaptic", "update-manager",
                                        "mintupdate", "software-update-available"]),
    "help-browser": ("help", ["yelp", "org.gnome.Yelp", "help-contents", "help-about", "system-help"]),
    "image-viewer": ("picture", ["eog", "org.gnome.eog", "org.gnome.Loupe", "eom", "xviewer", "shotwell",
                                 "org.gnome.Shotwell", "multimedia-photo-viewer"]),
    "mail-client": ("mail", ["internet-mail", "evolution", "org.gnome.Evolution", "thunderbird", "org.mozilla.Thunderbird",
                             "geary", "org.gnome.Geary"]),
    "office-calendar": ("calendar", ["org.gnome.Calendar", "gnome-calendar", "x-office-calendar-app"]),
    "accessories-screenshot": ("screenshot", ["org.gnome.Screenshot", "gnome-screenshot", "applets-screenshooter",
                                              "mate-screenshot", "screenshot"]),
    "system-users": ("users", ["preferences-desktop-user", "user-info", "users", "system-config-users",
                               "preferences-desktop-personal"]),
    "multimedia-video-player": ("video", ["totem", "org.gnome.Totem", "vlc", "io.github.celluloid_player.Celluloid",
                                          "celluloid", "mpv", "xplayer", "org.gnome.Showtime", "applications-video"]),
    "multimedia-audio-player": ("music", ["rhythmbox", "org.gnome.Rhythmbox3", "org.gnome.Music", "gnome-music",
                                          "audacious", "applications-audio"]),
    "multimedia-volume-control": ("volume", ["preferences-desktop-sound", "audio-volume-control", "pavucontrol",
                                             "org.pulseaudio.pavucontrol", "gnome-volume-control"]),
    "org.gnome.FileRoller": ("archive", ["file-roller", "engrampa", "archive-manager", "xarchiver", "utilities-file-archiver"]),
    "accessories-character-map": ("font", ["org.gnome.Characters", "gucharmap", "preferences-desktop-font",
                                           "org.gnome.font-viewer", "font-viewer", "gnome-font-viewer"]),
    "org.gnome.DiskUtility": ("disc", ["gnome-disks", "palimpsest", "gparted", "baobab", "org.gnome.baobab", "mate-disk-usage-analyzer"]),
    "system-lock-screen": ("lock", ["preferences-system-privacy", "seahorse", "org.gnome.seahorse.Application",
                                    "preferences-desktop-screensaver", "dialog-password-app"]),
    "system-shutdown": ("power", ["system-log-out", "gnome-session-halt", "system-reboot", "gnome-logout", "application-exit"]),
    "org.gnome.clocks": ("clock", ["gnome-clocks", "preferences-system-time", "time-admin", "clock", "alarm-clock"]),
    "org.gnome.Evince": ("lines", ["evince", "atril", "xreader", "org.gnome.Papers", "document-viewer", "accessories-document-viewer"]),
    "preferences-desktop-wallpaper": ("screenshot", ["preferences-desktop-background", "background", "desktop-background"]),
    "preferences-desktop-theme": ("hexagon", ["preferences-desktop-appearance", "preferences-desktop-color",
                                              "applications-interfacedesign", "gnome-tweaks"]),
    "preferences-desktop-keyboard": ("dev", ["preferences-desktop-keyboard-shortcuts", "keyboard"]),
    "camera-app": ("camera", ["org.gnome.Snapshot", "cheese", "org.gnome.Cheese"]),
    "applications-accessories": ("ruler", ["applications-utilities", "applications-tools"]),
    "applications-development": ("dev", ["applications-programming", "org.gnome.Builder", "code", "vscode",
                                          "com.visualstudio.code", "codium", "geany"]),
    "applications-engineering": ("chip", []),
    "applications-games": ("games", ["input-gaming-app", "org.gnome.Games", "steam", "lutris"]),
    "applications-graphics": ("graphics", ["gimp", "org.gimp.GIMP", "inkscape", "org.inkscape.Inkscape", "krita"]),
    "applications-internet": ("globe", ["applications-network", "preferences-system-network", "nm-device-wired",
                                        "network-manager", "gnome-nettool"]),
    "applications-multimedia": ("play", []),
    "applications-office": ("office", ["libreoffice-startcenter", "libreoffice-main", "org.libreoffice.LibreOffice"]),
    "applications-other": ("dots", ["applications-all", "view-app-grid"]),
    "applications-science": ("science", ["applications-education", "applications-mathematics"]),
    "applications-system": ("chip", ["preferences-system-hardware", "hardinfo", "system-config", "applications-administration"]),
    "libreoffice-writer": ("lines", ["org.libreoffice.LibreOffice.writer", "accessories-dictionary"]),
    "libreoffice-calc": ("sheet", ["org.libreoffice.LibreOffice.calc"]),
    "libreoffice-impress": ("slides", ["org.libreoffice.LibreOffice.impress"]),
}


def build_apps():
    for name, (g, aliases) in APPS.items():
        save("scalable/apps", name, tile(g), aliases)


# ---------------------------------------------------------------- places
def trash(full):
    lid = box([(6, 10), (58, 10), (58, 17), (6, 17)], fill=S2, scan=False)
    handle = stroke('<polyline points="24,10 24,5 40,5 40,10"/>')
    bp = [(10, 17), (54, 17), (51, 60), (13, 60)]
    body = box(bp)
    slats = stroke("".join(f'<line x1="{x}" y1="24" x2="{x}" y2="52"/>' for x in (22, 32, 42)),
                   c=ACC if not full else ALERT, w=2)
    paper = ""
    if full:
        paper = (f'<polygon points="16,4 32,1 34,20 18,22" fill="{S2}" stroke="{ACC}" stroke-width="2"/>'
                 f'<polygon points="30,6 48,3 50,20 32,22" fill="{S2}" stroke="{ALERT}" stroke-width="2"/>'
                 f'<line x1="34" y1="10" x2="45" y2="8.5" stroke="{ALERT}" stroke-width="1.5"/>')
        body += f'<polygon points="12.1,53 51.9,53 51.4,59 12.6,59" fill="url(#hza)"/>'
        lid = box([(4, 15), (55, 7), (56, 13), (5, 21)], fill=S2, stroke=ALERT, scan=False)
        handle = ""
    return doc64(paper + body + slats + lid + handle + (F(44, 52, 5, 2, MINT) if not full else ""))


def build_places():
    save("scalable/places", "folder", folder(), ["inode-directory", "folder-blue", "folder-orange", "gtk-directory"])
    save("scalable/places", "folder-open", folder(opened=True), ["folder-drag-accept", "folder-visiting", "folder-copy"])
    for n, g, al in [
        ("folder-documents", "lines", ["folder-text", "folder-documents-open"]),
        ("folder-download", "download", ["folder-downloads"]),
        ("folder-music", "music", ["folder-sound"]),
        ("folder-pictures", "picture", ["folder-images", "folder-image", "folder-photos"]),
        ("folder-videos", "video", ["folder-video", "folder-movies"]),
        ("folder-templates", "template", []),
        ("folder-publicshare", "share", ["folder-public", "folder-shared"]),
        ("folder-remote", "globe", ["folder-network", "folder-remote-ftp", "folder-remote-smb", "folder-remote-ssh"]),
        ("folder-saved-search", "search", ["folder-search"]),
        ("folder-recent", "clock", ["document-open-recent"]),
        ("folder-development", "dev", ["folder-code", "folder-projects", "folder-git"]),
        ("folder-games", "games", []),
        ("folder-favorites", "star", ["folder-bookmark", "folder-important"]),
        ("folder-locked", "lock", ["folder-private"]),
    ]:
        save("scalable/places", n, folder(g), al)
    save("scalable/places", "user-home", folder("home"), ["folder-home", "go-home", "user-home-open"])
    save("scalable/places", "user-desktop", folder("desktop"), ["folder-desktop", "desktop"])
    save("scalable/places", "user-trash", trash(False), ["trashcan_empty", "emptytrash"])
    save("scalable/places", "user-trash-full", trash(True), ["trashcan_full"])
    save("scalable/places", "user-bookmarks", tile("bookmark"), ["bookmarks", "bookmark-new"])
    save("scalable/places", "network-workgroup", tile("share"), ["network", "network-server", "network_local", "gtk-network"])
    # start-here: abstract emblem, not any distribution's logo
    save("scalable/places", "start-here", doc64(
        box([(32, 3), (57, 17.5), (57, 46.5), (32, 61), (7, 46.5), (7, 17.5)]) +
        f'<polygon points="32,15 47,23.7 47,40.3 32,49 17,40.3 17,23.7" fill="none" stroke="{ACC}" stroke-width="2"/>'
        f'<polygon points="32,24 40,37 24,37" fill="{ACC}"/>{F(30, 40, 4, 4, MINT)}'),
        ["start-here-symbolic-color", "applications-boot", "menu-editor", "mate-main-menu", "cinnamon-menu"])


# ---------------------------------------------------------------- devices
def build_devices():
    led = lambda x, y, c=MINT: F(x, y, 5, 3, c)
    save("scalable/devices", "drive-harddisk", device(
        box(rect_pts(5, 20, 54, 26, 8)) +
        stroke("".join(f'<line x1="{x}" y1="27" x2="{x}" y2="39"/>' for x in range(12, 40, 4))) +
        led(47, 27) + F(45, 37, 9, 2, ACC) + F(5, 49, 54, 2, ACC) + F(5, 53, 20, 2, ACC)),
        ["drive-harddisk-system", "drive-harddisk-solidstate", "drive-multidisk", "harddrive", "gnome-dev-harddisk",
         "drive-harddisk-ieee1394", "drive-harddisk-usb"])
    save("scalable/devices", "drive-removable-media", device(
        box([(23, 3), (41, 3), (41, 16), (23, 16)], fill=S2, scan=False) + F(27, 7, 3, 4, ACC) + F(34, 7, 3, 4, ACC) +
        box([(16, 16), (48, 16), (48, 53), (41, 60), (16, 60)]) + F(20, 23, 24, 7, ACC) +
        f'<text x="32" y="28.8" text-anchor="middle" font-family="{FONT}" font-size="6.5" font-weight="bold" fill="{BG}">USB</text>'
        + led(29.5, 48)),
        ["drive-removable-media-usb", "media-removable", "drive-removable-media-usb-pendrive", "gnome-dev-removable-usb"])
    save("scalable/devices", "media-flash", device(
        box([(16, 4), (40, 4), (48, 12), (48, 60), (16, 60)]) +
        stroke("".join(f'<line x1="{x}" y1="8" x2="{x}" y2="17"/>' for x in (21, 26, 31, 36))) +
        F(16, 46, 32, 14, ACC) +
        f'<text x="32" y="56" text-anchor="middle" font-family="{FONT}" font-size="8" font-weight="bold" fill="{BG}">SD</text>'),
        ["media-flash-sd-mmc", "media-flash-memory-stick", "media-memory", "media-memory-sd", "drive-removable-media-flash"])
    save("scalable/devices", "drive-optical", device(
        f'<circle cx="32" cy="32" r="27" fill="{S1}"/><circle cx="32" cy="32" r="27" fill="url(#sl)"/>'
        f'<circle cx="32" cy="32" r="27" fill="none" stroke="{ACC}" stroke-width="2"/>'
        f'<circle cx="32" cy="32" r="19" fill="none" stroke="{ACC}" stroke-width="1" stroke-dasharray="4 3" opacity=".6"/>'
        f'<path d="M32,13 A19,19 0 0 1 51,32" fill="none" stroke="{MINT}" stroke-width="2"/>'
        f'<circle cx="32" cy="32" r="8" fill="{S2}" stroke="{ACC}" stroke-width="2"/><circle cx="32" cy="32" r="3" fill="{BG}"/>'),
        ["media-optical", "media-optical-cd", "media-optical-dvd", "media-optical-bd", "media-cdrom", "media-dvd",
         "drive-cdrom", "gnome-dev-cdrom", "media-optical-cd-audio",
         "application-x-iso9660-image-device"])
    screen = lambda inner: (box(rect_pts(3, 7, 58, 38, 8)) +
                            f'<rect x="8" y="12" width="48" height="28" fill="{BG}" stroke="{ACC}" stroke-width="1" stroke-opacity=".5"/>'
                            f'<rect x="8" y="12" width="48" height="28" fill="url(#sl)"/>{inner}'
                            f'<polygon points="27,45 37,45 39,54 25,54" fill="{S2}" stroke="{ACC}" stroke-width="2"/>'
                            f'{F(15, 54, 34, 4, ACC)}')
    save("scalable/devices", "computer", device(screen(centred("terminal", 32, 26, 0.9, a=ACC, m=MINT))),
         ["computer-laptop", "system", "gnome-fs-client", "user-desktop-device", "laptop"])
    save("scalable/devices", "video-display", device(screen(centred("pulse", 32, 26, 1.1, a=ACC, m=MINT))),
         ["display", "monitor", "preferences-desktop-display", "video-display-symbolic-color", "gnome-display-properties"])
    keys = "".join(F(x, y, 5, 4, ACC if (x, y) != (44, 25) else MINT) for x in range(8, 56, 6) for y in (25, 31))
    save("scalable/devices", "input-keyboard", device(
        box(rect_pts(2, 18, 60, 30, 6)) + keys + F(14, 38, 36, 4, ACC) + F(8, 38, 5, 4, ACC) + F(51, 38, 5, 4, ACC)),
        ["keyboard-device", "preferences-desktop-keyboard-device"])
    save("scalable/devices", "input-mouse", device(
        box([(17, 6), (40, 6), (47, 13), (47, 58), (17, 58)]) + stroke('<line x1="17" y1="27" x2="47" y2="27"/><line x1="32" y1="6" x2="32" y2="27"/>')
        + F(30, 12, 4, 9, MINT) + F(21, 52, 10, 2, ACC)),
        ["preferences-desktop-peripherals", "mouse", "input-touchpad", "preferences-desktop-mouse"])
    save("scalable/devices", "printer", device(
        box([(15, 5), (49, 5), (49, 24), (15, 24)], fill=S2, scan=False) +
        stroke('<line x1="20" y1="11" x2="42" y2="11"/><line x1="20" y1="16" x2="36" y2="16"/>', w=1.5) +
        box(rect_pts(4, 22, 56, 24, 6)) + led(49, 28) + F(9, 28, 14, 2, ACC) +
        box([(15, 40), (49, 40), (49, 60), (15, 60)], fill=BG, scan=False) +
        stroke('<line x1="20" y1="47" x2="44" y2="47"/><line x1="20" y1="52" x2="38" y2="52"/>', w=1.5)),
        ["printer-network", "printer-remote", "gnome-dev-printer", "printer-printing", "preferences-desktop-printer"])
    save("scalable/devices", "camera-photo", device(
        box([(20, 10), (40, 10), (44, 18), (16, 18)], fill=S2, scan=False) + box(rect_pts(3, 18, 58, 38, 6)) +
        f'<circle cx="32" cy="37" r="12" fill="{BG}" stroke="{ACC}" stroke-width="2"/>'
        f'<circle cx="32" cy="37" r="6" fill="none" stroke="{MINT}" stroke-width="2"/>' + F(8, 23, 7, 3, ACC) + led(50, 23)),
        ["camera", "camera-web", "camera-video", "gnome-dev-camera", "webcam", "media-video"])
    save("scalable/devices", "phone", device(
        box([(17, 3), (41, 3), (47, 9), (47, 61), (17, 61)]) +
        f'<rect x="21" y="11" width="22" height="38" fill="{BG}" stroke="{ACC}" stroke-width="1" stroke-opacity=".5"/>'
        + centred("pulse", 32, 30, 0.75) + F(28, 53, 8, 3, ACC)),
        ["smartphone", "phone-apple-iphone", "multimedia-player-apple-ipod-touch", "pda", "tablet"])
    save("scalable/devices", "audio-speakers", device(
        box(rect_pts(13, 3, 38, 58, 7)) +
        f'<circle cx="32" cy="38" r="12" fill="{BG}" stroke="{ACC}" stroke-width="2"/><circle cx="32" cy="38" r="4" fill="{ACC}"/>'
        f'<circle cx="32" cy="15" r="5" fill="{BG}" stroke="{ACC}" stroke-width="2"/>' + led(19, 54)),
        ["audio-card", "audio-speaker-left", "audio-speaker-right", "audio-speaker-center", "gnome-dev-speakers",
         "audio-subwoofer", "speaker"])
    save("scalable/devices", "audio-headphones", device(
        stroke('<path d="M13,40 V28 A19,19 0 0 1 51,28 V40"/>', w=3) +
        box(rect_pts(6, 36, 13, 22, 4)) + box(rect_pts(45, 36, 13, 22, 4)) + F(10, 44, 5, 2, MINT) + F(49, 44, 5, 2, ACC)),
        ["audio-headset", "headphones", "audio-input-microphone-headset"])
    save("scalable/devices", "audio-input-microphone", device(
        box(rect_pts(22, 3, 20, 34, 6)) +
        stroke("".join(f'<line x1="26" y1="{y}" x2="38" y2="{y}"/>' for y in (12, 17, 22)), w=1.5) +
        stroke('<polyline points="14,28 14,44 50,44 50,28"/><line x1="32" y1="44" x2="32" y2="56"/>', w=2.5) +
        F(20, 56, 24, 4, ACC) + led(29.5, 28)), ["microphone", "audio-input-mic", "gnome-sound-recorder", "org.gnome.SoundRecorder"])
    save("scalable/devices", "network-wired", device(
        box(rect_pts(6, 8, 52, 48, 8)) +
        f'<polygon points="16,20 48,20 48,40 41,40 41,46 23,46 23,40 16,40" fill="{BG}" stroke="{ACC}" stroke-width="2"/>'
        + "".join(F(x, 21.5, 2, 6, ACC) for x in range(20, 46, 4)) + led(12, 50) + F(44, 50, 9, 2, ACC)),
        ["network-wired-activated", "gnome-dev-ethernet", "network-card", "nm-device-wired-device", "network-vpn"])
    bars = "".join(box([(x, 54 - h), (x + 9, 54 - h), (x + 9, 54), (x, 54)], fill=S1 if i == 3 else ACC,
                       stroke=ACC, scan=False) for i, (x, h) in enumerate(((6, 10), (19, 20), (32, 30), (45, 42))))
    save("scalable/devices", "network-wireless", device(bars + F(4, 57, 56, 3, ACC) + F(48, 16, 3, 3, MINT)),
         ["network-wireless-device", "nm-device-wireless", "wireless", "gnome-dev-wavelan", "network-wireless-hotspot"])
    save("scalable/devices", "battery", device(
        box(rect_pts(3, 18, 52, 28, 0)) + F(55, 25, 6, 14, ACC) +
        "".join(F(8 + i * 9, 23, 7, 18, MINT) for i in range(4)) + F(44, 23, 7, 18, S2)),
        ["battery-full", "gnome-dev-battery", "ac-adapter", "battery-good"])
    save("scalable/devices", "multimedia-player", device(
        box(rect_pts(14, 3, 36, 58, 7)) +
        f'<rect x="19" y="8" width="26" height="20" fill="{BG}" stroke="{ACC}" stroke-width="1" stroke-opacity=".5"/>'
        + centred("music", 32, 18, 0.6) + f'<rect x="22" y="34" width="20" height="20" fill="{S2}" stroke="{ACC}" stroke-width="2"/>'
        + F(29, 41, 6, 6, MINT)), ["multimedia-player-portable", "media-player", "ipod"])
    save("scalable/devices", "input-gaming", device(
        box([(5, 18), (59, 18), (59, 44), (46, 44), (40, 52), (24, 52), (18, 44), (5, 44)]) +
        stroke('<line x1="11" y1="31" x2="23" y2="31"/><line x1="17" y1="25" x2="17" y2="37"/>', w=3) +
        F(42, 24, 5, 5, MINT) + F(49, 31, 5, 5, ACC) + F(42, 36, 5, 5, ACC) + F(28, 25, 8, 2, ACC)),
        ["joystick", "input-gamepad", "gnome-joystick", "applications-games-device"])
    save("scalable/devices", "input-tablet", device(
        box(rect_pts(4, 8, 56, 44, 8)) + f'<rect x="12" y="14" width="40" height="32" fill="{BG}" stroke="{ACC}" stroke-width="1" stroke-opacity=".5"/>'
        + stroke('<polyline points="16,38 26,24 34,34 46,20"/>', c=MINT) + F(8, 30, 2, 6, ACC)),
        ["input-tablet-device", "wacom", "preferences-desktop-tablet"])
    save("scalable/devices", "bluetooth", tile("hexagon"), ["preferences-bluetooth", "bluetooth-active", "blueman", "blueberry"])
    save("scalable/devices", "scanner", device(
        box(rect_pts(3, 24, 58, 26, 6)) + box([(3, 14), (61, 22), (61, 24), (3, 24)], fill=S2, scan=False) +
        F(8, 34, 48, 3, MINT) + led(50, 42, ACC) + F(8, 42, 16, 2, ACC)), ["imagescan", "simple-scan", "org.gnome.SimpleScan"])


# ---------------------------------------------------------------- mimetypes
MIMES = [
    ("text-x-generic", "lines", "TXT", ACC, ["text-plain", "text-x-readme", "text-richtext", "text-x-log", "text-x-changelog",
                                             "text-x-copying", "text-x-authors", "text-x-install", "gnome-mime-text",
                                             "application-x-text", "text"]),
    ("text-x-script", "terminal", "SH", ACC, ["application-x-shellscript", "text-x-sh", "application-x-executable-script",
                                              "text-x-makefile", "application-x-perl", "text-x-perl"]),
    ("text-html", "dev", "HTML", ACC, ["application-xhtml+xml", "text-xml", "application-xml", "text-x-html",
                                       "gnome-mime-text-html", "html"]),
    ("text-x-python", "dev", "PY", ACC, ["text-x-python3", "application-x-python-bytecode"]),
    ("text-x-csrc", "dev", "C", ACC, ["text-x-c", "text-x-chdr", "text-x-c++src", "text-x-c++hdr", "text-x-c++",
                                      "text-x-rust", "text-x-go", "text-x-java", "application-x-java", "text-x-source"]),
    ("application-javascript", "dev", "JS", ACC, ["text-javascript", "application-x-javascript", "application-json",
                                                   "text-x-typescript", "application-typescript"]),
    ("text-css", "dev", "CSS", ACC, ["text-x-scss", "text-x-sass", "text-x-less"]),
    ("text-x-markdown", "lines", "MD", ACC, ["text-markdown"]),
    ("text-x-generic-template", "template", "TPL", ACC, ["x-office-document-template", "x-office-spreadsheet-template",
                                                         "x-office-presentation-template"]),
    ("application-x-executable", "gear", "BIN", ACC, ["application-x-sharedlib-exec", "application-x-ms-dos-executable",
                                                      "application-x-msdownload", "application-x-elf", "exec", "binary",
                                                      "application-x-appimage", "application-vnd.appimage"]),
    ("application-x-sharedlib", "chip", "LIB", ACC, ["application-x-object", "application-x-sharedlib-object",
                                                     "application-x-firmware", "application-octet-stream"]),
    ("application-x-desktop", "plug", "APP", ACC, ["application-x-addon", "application-x-trash", "x-content-software"]),
    ("application-pdf", "lines", "PDF", ALERT, ["application-x-pdf", "gnome-mime-application-pdf", "application-postscript",
                                                "image-x-eps", "application-epub+zip", "application-x-mobipocket-ebook"]),
    ("image-x-generic", "picture", "IMG", ACC, ["image", "image-png", "image-jpeg", "image-gif", "image-bmp", "image-tiff",
                                                "image-webp", "image-avif", "image-x-xcf", "gnome-mime-image",
                                                "application-x-krita"]),
    ("image-svg+xml", "graphics", "SVG", ACC, ["image-svg+xml-compressed", "image-x-svg+xml", "application-x-inkscape"]),
    ("audio-x-generic", "music", "AUD", MINT, ["audio", "audio-mpeg", "audio-x-mpeg", "audio-flac", "audio-x-flac", "audio-ogg",
                                               "audio-x-vorbis+ogg", "audio-x-wav", "audio-x-mp3", "audio-mp4", "audio-x-opus+ogg",
                                               "audio-x-mpegurl", "audio-x-scpls", "gnome-mime-audio"]),
    ("video-x-generic", "video", "VID", ACC, ["video", "video-mp4", "video-x-matroska", "video-webm", "video-mpeg",
                                              "video-x-msvideo", "video-quicktime", "video-x-flv", "gnome-mime-video",
                                              "media-video-file"]),
    ("x-office-document", "lines", "DOC", ACC, ["application-msword", "application-vnd.oasis.opendocument.text",
                                                "application-vnd.openxmlformats-officedocument.wordprocessingml.document",
                                                "application-rtf", "libreoffice-oasis-text", "x-office-document-app",
                                                "application-x-abiword"]),
    ("x-office-spreadsheet", "sheet", "SHT", ACC, ["application-vnd.ms-excel", "application-vnd.oasis.opendocument.spreadsheet",
                                                   "application-vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                                   "text-csv", "text-x-csv", "libreoffice-oasis-spreadsheet",
                                                   "application-x-gnumeric"]),
    ("x-office-presentation", "slides", "PRS", ACC, ["application-vnd.ms-powerpoint",
                                                     "application-vnd.oasis.opendocument.presentation",
                                                     "application-vnd.openxmlformats-officedocument.presentationml.presentation",
                                                     "libreoffice-oasis-presentation"]),
    ("x-office-calendar", "calendar", "ICS", ACC, ["text-calendar", "text-x-vcalendar"]),
    ("x-office-address-book", "users", "VCF", ACC, ["text-x-vcard", "text-vcard", "contact-new"]),
    ("font-x-generic", "font", "FNT", ACC, ["font-ttf", "font-otf", "font-woff", "font-woff2", "application-x-font-ttf",
                                            "application-x-font-otf", "application-x-font-type1", "font-x-generic-app"]),
    ("package-x-generic", "archive", "ARC", ACC, ["application-x-archive", "application-zip", "application-x-zip",
                                                  "application-x-tar", "application-x-compressed-tar", "application-x-bzip",
                                                  "application-x-bzip-compressed-tar", "application-x-xz-compressed-tar",
                                                  "application-x-7z-compressed", "application-x-rar", "application-vnd.rar",
                                                  "application-gzip", "application-x-gzip", "application-x-xz",
                                                  "application-x-zstd-compressed-tar", "application-zstd",
                                                  "application-x-cpio", "application-x-lzma", "package"]),
    ("application-x-deb", "box", "DEB", ACC, ["application-vnd.debian.binary-package", "application-x-debian-package",
                                              "gnome-mime-application-x-deb"]),
    ("application-x-rpm", "box", "RPM", ACC, ["application-x-redhat-package-manager", "application-x-flatpak",
                                              "application-vnd.flatpak", "application-vnd.flatpak.ref",
                                              "application-x-snap", "application-vnd.snap"]),
    ("application-x-iso9660-image", "disc", "ISO", ACC, ["application-x-cd-image", "application-x-raw-disk-image",
                                                         "application-x-apple-diskimage", "application-x-qemu-disk"]),
    ("application-x-bittorrent", "share", "TOR", ACC, ["application-x-torrent"]),
    ("application-x-theme", "hexagon", "THM", ACC, ["application-x-gtk-theme", "x-theme"]),
    ("application-certificate", "key", "KEY", ACC, ["application-pgp-keys", "application-pgp-signature",
                                                    "application-pkcs12", "application-x-x509-ca-cert",
                                                    "application-x-pem-key"]),
    ("unknown", "help", "???", ALERT, ["application-x-generic", "gnome-mime-application", "text-x-unknown"]),
]


def build_mimes():
    for name, g, label, band, aliases in MIMES:
        save("scalable/mimetypes", name, document(g, label, band=band), aliases)


# ---------------------------------------------------------------- status (full colour)
def build_status():
    warn = doc64(
        f'<polygon points="32,4 61,56 3,56" fill="{S1}"/><polygon points="32,4 61,56 3,56" fill="url(#sl)"/>'
        f'<polygon points="32,4 61,56 3,56" fill="none" stroke="{ACC}" stroke-width="2.5"/>'
        f'<polygon points="5,60 59,60 59,62 5,62" fill="url(#hz)"/>'
        f'{F(29.5, 21, 5, 20, ACC)}{F(29.5, 45, 5, 5, ACC)}')
    save("scalable/status", "dialog-warning", warn, ["gtk-dialog-warning", "important", "emblem-important", "security-medium"])
    oc = pts(ring(32, 32, 8, 28, 22.5))
    save("scalable/status", "dialog-error", doc64(
        f'<polygon points="{oc}" fill="{LIFT}"/><polygon points="{oc}" fill="url(#sl)"/>'
        f'<polygon points="{oc}" fill="none" stroke="{ALERT}" stroke-width="2.5"/>'
        f'<g stroke="{ALERT}" stroke-width="5" stroke-linecap="square"><line x1="22" y1="22" x2="42" y2="42"/><line x1="42" y1="22" x2="22" y2="42"/></g>'),
        ["gtk-dialog-error", "error", "process-stop-app", "security-low", "emblem-unreadable", "dialog-error-app"])
    save("scalable/status", "dialog-information", tile("info"), ["gtk-dialog-info", "dialog-info", "info", "help-info"])
    save("scalable/status", "dialog-question", tile("help"), ["gtk-dialog-question", "dialog-question-app"])
    save("scalable/status", "dialog-password", tile("key"), ["gtk-dialog-authentication", "dialog-authentication",
                                                              "security-high", "channel-secure", "password"])
    save("scalable/status", "emblem-default", tile("box", m=MINT), ["emblem-ok", "dialog-ok", "emblem-checked"])
    save("scalable/status", "emblem-favorite", tile("star"), ["starred", "emblem-favourite", "bookmark-new-app"])
    save("scalable/status", "software-update-urgent", tile("warning", a=ALERT, m=ALERT, frame=ALERT), ["update-high"])


# ---------------------------------------------------------------- symbolic (16 px, fills only)
def sym(body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
            f'<g fill="{SYM}">{body}</g>\n</svg>\n')


def P(*polys, rule="evenodd", cls=None, op=None):
    d = " ".join("M" + " L".join(f"{x:g},{y:g}" for x, y in poly) + " Z" for poly in polys)
    c = f' class="{cls}"' if cls else ""
    o = f' opacity="{op}"' if op is not None else ""
    return f'<path d="{d}" fill-rule="{rule}"{c}{o}/>'


def r(x, y, w, h, cls=None, op=None, rot=None):
    c = f' class="{cls}"' if cls else ""
    o = f' opacity="{op}"' if op is not None else ""
    t = f' transform="rotate({rot[0]:g} {rot[1]:g} {rot[2]:g})"' if rot else ""
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"{c}{o}{t}/>'


def frame(x, y, w, h, t=1.5):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], [(x + t, y + t), (x + w - t, y + t), (x + w - t, y + h - t), (x + t, y + h - t)]


def X(cx, cy, n, t=2, cls=None):
    return r(cx - t / 2, cy - n / 2, t, n, cls=cls, rot=(45, cx, cy)) + r(cx - t / 2, cy - n / 2, t, n, cls=cls, rot=(-45, cx, cy))


def seg(x1, y1, x2, y2, t=1.5):
    """A straight bar of thickness t from (x1, y1) to (x2, y2), as a filled path."""
    dx, dy = x2 - x1, y2 - y1
    n = math.hypot(dx, dy)
    ox, oy = -dy / n * t / 2, dx / n * t / 2
    return P([(round(x1 + ox, 3), round(y1 + oy, 3)), (round(x2 + ox, 3), round(y2 + oy, 3)),
              (round(x2 - ox, 3), round(y2 - oy, 3)), (round(x1 - ox, 3), round(y1 - oy, 3))])


def rot(body, deg):
    return f'<g transform="rotate({deg} 8 8)">{body}</g>'


CHEV = P([(10.5, 2), (12, 3.5), (7.5, 8), (12, 12.5), (10.5, 14), (4.5, 8)])
TRI = P([(4, 6), (12, 6), (8, 11)])


def build_symbolic():
    S = lambda n, b, al=(): save("symbolic/actions", n + "-symbolic", sym(b), [a + "-symbolic" for a in al])
    St = lambda n, b, al=(): save("symbolic/status", n + "-symbolic", sym(b), [a + "-symbolic" for a in al])
    Sp = lambda n, b, al=(): save("symbolic/places", n + "-symbolic", sym(b), [a + "-symbolic" for a in al])
    Sd = lambda n, b, al=(): save("symbolic/devices", n + "-symbolic", sym(b), [a + "-symbolic" for a in al])
    Sa = lambda n, b, al=(): save("symbolic/apps", n + "-symbolic", sym(b), [a + "-symbolic" for a in al])

    # window controls & navigation
    S("window-close", X(8, 8, 13), ["window-close-hover", "tab-close", "edit-delete-remove"])
    S("window-minimize", r(3, 11, 10, 2))
    S("window-maximize", P(*frame(3, 3, 10, 10, 2)) + r(3, 3, 10, 3), ["view-fullscreen"])
    S("window-restore", P(*frame(5, 2, 9, 9, 1.5)) + P(*frame(2, 5, 9, 9, 2)), ["view-restore"])
    S("go-previous", CHEV, ["pan-start-chevron", "go-previous-rtl", "draw-arrow-back"])
    S("go-next", rot(CHEV, 180), ["go-next-rtl", "draw-arrow-forward"])
    S("go-up", rot(CHEV, 90), ["pan-up-chevron"])
    S("go-down", rot(CHEV, -90), ["pan-down-chevron"])
    S("pan-down", TRI)
    S("pan-up", rot(TRI, 180))
    S("pan-end", rot(TRI, -90), ["pan-start-rtl"])
    S("pan-start", rot(TRI, 90), ["pan-end-rtl"])
    S("list-add", r(7, 2, 2, 12) + r(2, 7, 12, 2), ["value-increase", "zoom-in-plus", "tab-new"])
    S("list-remove", r(2, 7, 12, 2), ["value-decrease"])
    lens = P(*frame(1.5, 1.5, 9, 9, 2)) + r(10.5, 8.5, 2.5, 7, rot=(-45, 11.75, 12))
    S("edit-find", lens, ["system-search", "search", "preferences-system-search", "find-location"])
    S("zoom-in", lens + r(5.25, 4, 1.5, 4) + r(4, 5.25, 4, 1.5))
    S("zoom-out", lens + r(4, 5.25, 4, 1.5))
    S("open-menu", r(2, 3, 12, 2) + r(2, 7, 12, 2) + r(2, 11, 12, 2), ["application-menu", "view-more-horizontal-alt",
                                                                       "format-justify-fill", "hamburger"])
    S("view-more", r(6.5, 2, 3, 3) + r(6.5, 6.5, 3, 3) + r(6.5, 11, 3, 3))
    S("view-more-horizontal", r(2, 6.5, 3, 3) + r(6.5, 6.5, 3, 3) + r(11, 6.5, 3, 3))
    S("view-grid", r(2, 2, 5, 5) + r(9, 2, 5, 5) + r(2, 9, 5, 5) + r(9, 9, 5, 5), ["view-app-grid", "view-paged",
                                                                                   "applications-other"])
    S("view-list", "".join(r(2, y, 2.5, 2.5) + r(6, y, 8, 2.5) for y in (2.5, 6.75, 11)), ["view-list-bullet"])
    S("view-refresh", P([(5, 2), (14, 2), (14, 14), (2, 14), (2, 8), (4, 8), (4, 12), (12, 12), (12, 4), (5, 4)]) +
      P([(0.5, 8.5), (5.5, 8.5), (3, 5)]), ["view-reload", "emblem-synchronizing", "media-playlist-repeat"])
    S("object-select", P([(1.5, 8.5), (3, 7), (6, 10), (13, 3), (14.5, 4.5), (6, 13)]),
      ["emblem-default", "checkbox-checked", "dialog-apply", "selection-mode"])
    S("process-stop", P(ring(8, 8, 8, 7.4, 22.5), [(4, 7), (12, 7), (12, 9), (4, 9)]), ["media-playback-stop-circle"])
    S("edit-clear", P([(5, 2), (15, 2), (15, 14), (5, 14), (1, 8)], [(5.7, 3.5), (13.5, 3.5), (13.5, 12.5), (5.7, 12.5), (2.8, 8)])
      + X(9.75, 8, 6, 1.5), ["edit-clear-all", "edit-clear-rtl"])
    S("edit-copy", P(*frame(5, 1.5, 9, 10, 1.5)) + P([(2, 4.5), (3.5, 4.5), (3.5, 13), (11, 13), (11, 14.5), (2, 14.5)]),
      ["edit-paste"])
    S("edit-cut", P(*frame(1.5, 10, 5, 5, 1.5)) + P(*frame(9.5, 10, 5, 5, 1.5)) + r(3.25, 1, 1.75, 10, rot=(20, 4, 6)) + r(11, 1, 1.75, 10, rot=(-20, 12, 6)))
    S("document-edit", r(6.5, 1, 3.5, 12, rot=(45, 8, 7)) + P([(1.5, 14.5), (2.2, 11.4), (4.6, 13.8)]),
      ["edit", "document-properties", "edit-rename"])
    S("document-new", P([(3, 1), (10, 1), (13, 4), (13, 15), (3, 15)], [(4.5, 2.5), (9.5, 2.5), (11.5, 4.5), (11.5, 13.5), (4.5, 13.5)])
      + r(7.25, 6, 1.5, 6) + r(5, 8.25, 6, 1.5), ["document-new-from-template"])
    S("document-save", P(*frame(1.5, 1.5, 13, 13, 1.5)) + r(4.5, 1.5, 7, 4.5) + r(4.5, 9, 7, 3),
      ["media-floppy", "document-save-as"])
    S("document-open", P([(1, 2.5), (6, 2.5), (7.5, 4), (15, 4), (15, 14), (1, 14)]), ["folder-open", "document-open-folder"])
    S("mail-send", P([(1, 2), (15, 8), (1, 14), (3, 8)], [(3, 4.5), (11.5, 8), (3, 11.5), (4.5, 8)]) + r(4, 7.25, 6, 1.5),
      ["document-send", "mail-reply-sender", "emoji-travel"])
    S("mail-unread", P(*frame(1, 3, 14, 10, 1.5)) + P([(1, 3), (3, 3), (8, 7), (13, 3), (15, 3), (8, 9)]),
      ["mail", "mail-message-new", "mail-read", "mail-mark-read", "email"])
    S("system-shutdown", P([(5.5, 2.5), (1.5, 2.5), (1.5, 14.5), (14.5, 14.5), (14.5, 2.5), (10.5, 2.5), (10.5, 4), (13, 4),
                            (13, 13), (3, 13), (3, 4), (5.5, 4)]) + r(7, 0.5, 2, 7.5),
      ["system-log-out", "application-exit", "system-reboot", "system-suspend", "gnome-power-manager"])
    S("system-lock-screen", r(2.5, 7, 11, 8) + P([(4, 7), (4, 1.5), (12, 1.5), (12, 7), (10.5, 7), (10.5, 3), (5.5, 3), (5.5, 7)]),
      ["changes-prevent", "lock", "channel-secure", "security-high", "dialog-password", "system-lock"])
    S("changes-allow", r(2.5, 7, 11, 8) + P([(4, 4), (4, 1.5), (12, 1.5), (12, 7), (10.5, 7), (10.5, 3), (5.5, 3), (5.5, 4)]),
      ["unlock", "security-low", "channel-insecure"])
    S("user-trash", r(1.5, 3, 13, 1.5) + r(5.5, 1, 5, 2) + P([(3, 5), (13, 5), (12, 15), (4, 15)],
                                                            [(6, 7), (7, 7), (7, 13), (6, 13)], [(9, 7), (10, 7), (10, 13), (9, 13)]),
      ["edit-delete", "user-trash-full", "list-remove-all", "edit-delete-shred"])
    S("media-playback-start", P([(4, 2), (14, 8), (4, 14)]), ["media-play", "player-play"])
    S("media-playback-pause", r(3.5, 2, 3, 12) + r(9.5, 2, 3, 12), ["media-pause"])
    S("media-playback-stop", r(3, 3, 10, 10), ["media-stop"])
    S("media-skip-forward", P([(2, 3), (9, 8), (2, 13)]) + P([(8, 3), (14, 8), (8, 13)]) + r(13.5, 3, 1.5, 10),
      ["media-seek-forward", "media-skip-forward-rtl"])
    S("media-skip-backward", P([(14, 3), (7, 8), (14, 13)]) + P([(8, 3), (2, 8), (8, 13)]) + r(1, 3, 1.5, 10),
      ["media-seek-backward", "media-skip-backward-rtl"])
    S("media-record", r(3, 3, 10, 10, cls="error"), ["media-record-circle"])
    S("media-eject", P([(2, 9), (8, 2.5), (14, 9)]) + r(2, 11, 12, 2.5))
    S("media-playlist-shuffle", r(1, 3.5, 4, 1.5) + r(1, 11, 4, 1.5) + r(4.25, 3.5, 1.5, 9) + r(5, 3.5, 7, 1.5) + r(5, 11, 7, 1.5)
      + P([(11, 1.5), (15, 4.25), (11, 7)]) + P([(11, 9), (15, 11.75), (11, 14.5)]))
    S("star-new", P(star_pts(8, 8.5, 7.5, 3.2)), ["starred", "emblem-favorite", "bookmark-new", "non-starred",
                                                  "semi-starred"])
    S("send-to", P([(9, 1), (15, 7), (9, 13)]) + P([(9, 5.5), (1, 5.5), (1, 14), (2.5, 14), (2.5, 7), (9, 7)]),
      ["mail-forward", "emblem-shared", "document-export"])
    S("view-pin", r(5, 1.5, 6, 6) + r(3, 7, 10, 2) + r(7.25, 9, 1.5, 6), ["pin", "emblem-pin"])
    S("format-justify-left", r(2, 3, 12, 2) + r(2, 7, 8, 2) + r(2, 11, 10, 2), ["format-text-direction-ltr", "view-sort-ascending"])
    S("document-print", r(4, 1.5, 8, 4) + P(*frame(1, 5.5, 14, 6.5, 1.5)) + P([(4, 9.5), (12, 9.5), (12, 15), (4, 15)],
                                                                            [(5.5, 11), (10.5, 11), (10.5, 13.5), (5.5, 13.5)]),
      ["printer", "document-print-preview"])
    S("insert-image", P(*frame(1, 2, 14, 12, 1.5)) + P([(2.5, 12.5), (6, 7), (9, 11), (11, 9), (13.5, 12.5)]) + r(10, 4.5, 2, 2),
      ["image-x-generic", "camera-photo", "image-viewer"])
    S("emoji-symbols", P(*frame(1.5, 1.5, 13, 13, 1.5)) + r(5, 5, 2, 2) + r(9, 5, 2, 2) + r(4.5, 9.5, 7, 1.5),
      ["face-smile", "emoji-people", "emoji-recent"])
    S("content-loading", r(1, 7, 3, 3) + r(6.5, 7, 3, 3, op=.6) + r(12, 7, 3, 3, op=.3), ["process-working"])

    # status
    tri = [(8, 0.8), (15.5, 14.5), (0.5, 14.5)]
    St("dialog-warning", P(tri, [(7, 5), (9, 5), (9, 10), (7, 10)], [(7, 11.5), (9, 11.5), (9, 13), (7, 13)], ),
       ["warning", "important", "emblem-important", "software-update-urgent", "dialog-warning-panel"])
    St("dialog-error", P(ring(8, 8, 8, 7.6, 22.5), [(7, 3.5), (9, 3.5), (9, 9.5), (7, 9.5)], [(7, 10.75), (9, 10.75), (9, 12.5), (7, 12.5)]),
       ["error", "computer-fail", "process-error", "emblem-unreadable", "action-unavailable"])
    St("dialog-information", P([(1, 1), (15, 1), (15, 15), (1, 15)], [(7, 3.5), (9, 3.5), (9, 5.5), (7, 5.5)], [(7, 7), (9, 7), (9, 12.5), (7, 12.5)]),
       ["info", "help-about", "dialog-info", "emblem-information"])
    St("dialog-question", P([(1, 1), (15, 1), (15, 15), (1, 15)], [(5, 3), (11, 3), (11, 8), (8.75, 8), (8.75, 9.75), (7.25, 9.75),
                                                                    (7.25, 6.5), (9.5, 6.5), (9.5, 4.5), (5, 4.5)],
                             [(7.25, 11), (8.75, 11), (8.75, 12.75), (7.25, 12.75)]),
       ["help-browser", "help-contents", "help-faq", "system-help", "dialog-question-panel"])
    St("emblem-system", P(gear_pts(8, 8, 5.2, 7.5), [(6, 6), (10, 6), (10, 10), (6, 10)]),
       ["preferences-system", "applications-system", "org.gnome.Settings", "preferences-other", "emblem-settings",
        "settings", "system-run", "configure", "preferences-desktop", "gnome-settings"])
    St("avatar-default", r(5, 1, 6, 6) + P([(1, 15), (1, 11), (4, 8.5), (12, 8.5), (15, 11), (15, 15)]),
       ["system-users", "user-available", "person", "contact-new", "system-switch-user", "user-info", "users"])
    St("preferences-system-notifications", P([(2.5, 11.5), (4, 10), (4, 4.5), (6, 2), (10, 2), (12, 4.5), (12, 10), (13.5, 11.5)])
       + r(6.5, 12.5, 3, 2.5), ["notifications", "notification", "alarm", "preferences-desktop-notification",
                                 "notifications-disabled", "bell"])
    sun = r(5, 5, 6, 6) + "".join(r(7.25, 0.5, 1.5, 3, rot=(a, 8, 8)) for a in range(0, 360, 45))
    St("display-brightness", sun, ["weather-clear", "keyboard-brightness", "night-light-disabled", "brightness"])
    St("weather-clear-night", P([(4, 1), (9, 1), (6.5, 5), (6.5, 9), (9, 13), (15, 13), (12, 15), (4, 15), (1, 12), (1, 4)]),
       ["night-light", "weather-few-clouds-night", "dark-mode"])
    St("weather-overcast", P([(1, 13), (1, 9), (3, 7), (5, 7), (7, 4), (11, 4), (13, 7), (15, 9), (15, 13)]),
       ["weather-few-clouds", "weather-fog", "weather-showers"])
    St("airplane-mode", P([(7, 1), (9, 1), (9, 5.5), (15, 9), (15, 10.5), (9, 8.5), (9, 12.5), (11, 14), (11, 15), (5, 15), (5, 14),
                           (7, 12.5), (7, 8.5), (1, 10.5), (1, 9), (7, 5.5)]), ["airplane-mode-disabled"])
    St("bluetooth-active", r(7.25, 1, 1.5, 14) + seg(8, 1.5, 12, 4.75) + seg(12, 4.75, 4, 11.5) + seg(8, 14.5, 12, 11.25)
       + seg(12, 11.25, 4, 4.5),
       ["bluetooth", "bluetooth-disabled", "bluetooth-paired", "preferences-bluetooth", "bluetooth-acquiring"])
    St("microphone-sensitivity-high", r(5.5, 1, 5, 8.5) + P([(2.5, 6), (4, 6), (4, 11), (12, 11), (12, 6), (13.5, 6), (13.5, 12.5),
                                                             (8.75, 12.5), (8.75, 15), (7.25, 15), (7.25, 12.5), (2.5, 12.5)]),
       ["audio-input-microphone", "microphone-sensitivity-medium", "microphone-sensitivity-low", "microphone"])
    St("microphone-sensitivity-muted", r(5.5, 1, 5, 8.5, op=.35) + X(8, 8, 15, 1.75, cls="error"),
       ["microphone-disabled", "audio-input-microphone-muted"])
    St("keyboard-layout", P(*frame(0.5, 3, 15, 10, 1.5)) + "".join(r(x, y, 2, 2) for x in (3, 6, 9, 12) for y in (5.5,)) + r(4.5, 9, 7, 1.75),
       ["input-keyboard", "preferences-desktop-keyboard", "input-keyboard-symbolic-status"])
    St("system-software-update", P([(1, 4), (8, 0.8), (15, 4), (15, 12), (8, 15.2), (1, 12)], [(8, 6), (12, 4.25), (12, 10.6), (8, 12.6)],
                                   [(4, 4.25), (8, 2.6), (10.5, 3.6), (6.5, 5.4)]),
       ["system-software-install", "software-update-available", "package-x-generic", "org.gnome.Software", "applications-utilities"])
    St("content-loading-error", X(8, 8, 15, 2, cls="error"))
    St("emblem-ok", P([(1.5, 8.5), (3, 7), (6, 10), (13, 3), (14.5, 4.5), (6, 13)], cls="success"), ["checkmark", "object-select-success"])
    St("security-medium", P([(8, 0.8), (14.5, 3), (14.5, 8), (8, 15.2), (1.5, 8), (1.5, 3)], [(8, 2.5), (13, 4), (13, 7.5), (8, 13)]),
       ["security", "preferences-system-privacy", "shield-safe", "security-good"])

    # volume
    spk = P([(1, 5.5), (4, 5.5), (8, 2), (8, 14), (4, 10.5), (1, 10.5)])
    bars = lambda n: "".join(r(x, 8 - h / 2, 1.75, h, op=None if i < n else .3)
                             for i, (x, h) in enumerate(((9.75, 4), (12, 8), (14.25, 12))))
    for n, nm in ((0, "low"), (1, "low"), (2, "medium"), (3, "high")):
        if n == 0:
            continue
        St(f"audio-volume-{nm}", spk + bars(n), ["audio-volume-overamplified"] if nm == "high" else [])
    St("audio-volume-muted", spk + X(12.5, 8, 6, 1.5), ["audio-volume-off", "audio-volume-muted-blocking", "audio-volume-zero"])
    St("audio-speakers", spk + bars(3), ["multimedia-volume-control", "audio-card", "sound", "preferences-desktop-sound",
                                         "audio-x-generic"])

    # wireless signal
    wb = lambda n, cls=None: "".join(r(x, 14 - h, 2.5, h, op=None if i < n else .3, cls=cls if i < n else None)
                                     for i, (x, h) in enumerate(((1.5, 3), (5.5, 6), (9.5, 9), (13, 12))))
    for n, nm in enumerate(("none", "weak", "ok", "good", "excellent")):
        al = []
        if nm == "excellent":
            al = ["network-wireless", "network-wireless-connected", "network-cellular-signal-excellent",
                  "network-cellular-connected", "network-wireless-hotspot"]
        elif nm != "none":
            al = [f"network-cellular-signal-{nm}"]
        else:
            al = ["network-cellular-signal-none"]
        St(f"network-wireless-signal-{nm}", wb(n), al)
    St("network-wireless-offline", wb(0) + X(12, 5, 6, 1.5),
       ["network-wireless-disabled", "network-wireless-hardware-disabled", "network-cellular-offline",
        "network-wireless-no-route", "network-cellular-disabled", "network-offline"])
    St("network-wireless-acquiring", wb(2, cls=None) + r(13, 2, 2.5, 2.5, op=.6), ["network-cellular-acquiring",
                                                                                     "network-wireless-signal-none-acquiring"])
    wired = P([(1, 2), (15, 2), (15, 11), (11, 11), (11, 14), (5, 14), (5, 11), (1, 11)],
              [(2.5, 3.5), (13.5, 3.5), (13.5, 9.5), (2.5, 9.5)]) + "".join(r(x, 3.5, 1, 3) for x in (4, 6, 8, 10, 12))
    St("network-wired", wired, ["network-wired-activated", "network-transmit-receive", "network-idle", "network-receive",
                                "network-transmit", "network-wired-no-route", "network-vpn", "network-workgroup"])
    St("network-wired-disconnected", f'<g opacity=".35">{wired}</g>' + X(12.5, 12.5, 6, 1.5, cls="error"),
       ["network-wired-offline", "network-wired-acquiring", "network-error", "network-vpn-disconnected"])

    # battery
    body = P([(0.5, 4), (13, 4), (13, 12), (0.5, 12)], [(2, 5.5), (11.5, 5.5), (11.5, 10.5), (2, 10.5)]) + r(13, 6, 2.5, 4)
    cbody = P([(0.5, 4), (9.5, 4), (9.5, 12), (0.5, 12)], [(2, 5.5), (8, 5.5), (8, 10.5), (2, 10.5)]) + r(9.5, 6, 1.5, 4)
    bolt = P([(14.5, 1), (11.5, 8.5), (13.5, 8.5), (12.5, 15), (16, 6.5), (14, 6.5), (16, 1)], cls="success")

    def batt(level, charging=False, charged=False):
        cls = "error" if level <= 10 and not charging else ("warning" if level <= 20 and not charging else None)
        if charging or charged:
            return cbody + (r(3, 6.5, 4.5 * level / 100, 3) if level else "") + bolt
        lvl = r(3, 6.5, 8 * level / 100, 3, cls=cls) if level else ""
        b = body if not cls else body.replace("<path ", f'<path class="{cls}" ', 1)
        return b + lvl
    for lv in range(0, 101, 10):
        St(f"battery-level-{lv}", batt(lv))
        St(f"battery-level-{lv}-charging", batt(lv, True))
    St("battery-level-100-charged", batt(100, charged=True), ["battery-full-charged", "battery-full-charging-symbolic-alt"])
    for nm, lv in (("full", 100), ("good", 70), ("low", 30), ("caution", 20), ("empty", 0)):
        St(f"battery-{nm}", batt(lv))
        St(f"battery-{nm}-charging", batt(lv, True))
    St("battery-missing", f'<g opacity=".35">{body}</g>' + X(7, 8, 6, 1.5, cls="error"), ["battery"])
    St("ac-adapter", r(4, 1, 1.5, 4) + r(10.5, 1, 1.5, 4) + P([(2.5, 5), (13.5, 5), (13.5, 9), (10, 12), (9, 12), (9, 15),
                                                                (7, 15), (7, 12), (6, 12), (2.5, 9)]), ["plug", "power-ac"])

    # places & devices
    fold = P([(1, 2.5), (6, 2.5), (7.5, 4), (15, 4), (15, 14), (1, 14)], [(2.5, 6.5), (13.5, 6.5), (13.5, 12.5), (2.5, 12.5)])
    Sp("folder", fold, ["inode-directory", "folder-documents", "folder-templates", "folder-visiting", "folder-new",
                        "folder-saved-search", "folder-music", "folder-pictures", "folder-videos", "folder-download",
                        "folder-publicshare", "folder-remote"])
    Sp("user-home", P([(8, 1), (15.5, 7.5), (13.5, 7.5), (13.5, 15), (2.5, 15), (2.5, 7.5), (0.5, 7.5)],
                      [(6.5, 9.5), (9.5, 9.5), (9.5, 15), (6.5, 15)]), ["go-home", "folder-home", "user-home-open"])
    Sp("user-desktop", P(*frame(1, 2, 14, 9, 1.5)) + r(7, 11, 2, 2) + r(4, 13, 8, 1.5), ["desktop", "preferences-desktop-display",
                                                                                         "video-display", "computer", "display"])
    Sp("user-bookmarks", P([(3, 1), (13, 1), (13, 15), (8, 11), (3, 15)]), ["bookmark", "starred-bookmarks"])
    Sp("start-here", P(ring(8, 8, 6, 7.5, 30), ring(8, 8, 6, 4, 30)) + P([(8, 5.75), (10, 9.25), (6, 9.25)]),
       ["start-here-panel", "distributor-logo-generic", "view-app-grid-symbolic-start"])
    Sp("network-server", r(2, 1.5, 12, 3.5) + r(2, 6.25, 12, 3.5) + r(2, 11, 12, 3.5) + r(11, 2.5, 1.5, 1.5, cls="success"),
       ["network-server-symbolic-alt", "server"])
    Sd("drive-harddisk", P(*frame(0.5, 4, 15, 8, 1.5)) + r(3, 7, 6, 1.5) + r(11.5, 7, 2, 1.5, cls="success"),
       ["drive-harddisk-system", "drive-harddisk-solidstate", "drive-multidisk", "drive-harddisk-usb", "drive-removable-media"])
    Sd("media-removable", P([(5, 1), (11, 1), (11, 5), (13, 5), (13, 15), (3, 15), (3, 5), (5, 5)], [(6.5, 2.5), (9.5, 2.5), (9.5, 5), (6.5, 5)]),
       ["drive-removable-media-usb", "media-flash", "media-memory", "media-flash-sd-mmc"])
    Sd("media-optical", P(ring(8, 8, 16, 7.5), [(7, 7), (9, 7), (9, 9), (7, 9)]), ["drive-optical", "media-optical-cd-audio",
                                                                                     "media-optical-dvd", "media-optical-bd"])
    Sd("input-mouse", P([(4, 1), (12, 1), (12, 15), (4, 15)], [(5.5, 7), (10.5, 7), (10.5, 13.5), (5.5, 13.5)]) + r(7.25, 2.5, 1.5, 3),
       ["input-touchpad", "mouse"])
    Sd("phone", P([(4, 0.5), (12, 0.5), (12, 15.5), (4, 15.5)], [(5.5, 2.5), (10.5, 2.5), (10.5, 12), (5.5, 12)]) + r(7, 13, 2, 1.5),
       ["smartphone", "phone-apple-iphone", "pda", "multimedia-player", "tablet"])
    Sd("camera-web", P(*frame(1, 2, 14, 10, 1.5)) + r(6, 5, 4, 4) + r(5, 13, 6, 2),
       ["camera-video", "camera-photo-device", "camera-switch", "webcam"])
    Sd("input-gaming", P([(0.5, 4), (15.5, 4), (15.5, 11), (12, 11), (10.5, 13), (5.5, 13), (4, 11), (0.5, 11)],
                         [(3, 6.75), (4, 6.75), (4, 5.75), (5, 5.75), (5, 6.75), (6, 6.75), (6, 7.75), (5, 7.75), (5, 8.75), (4, 8.75), (4, 7.75), (3, 7.75)],
                         [(10, 6), (11.5, 6), (11.5, 7.5), (10, 7.5)], [(12, 8), (13.5, 8), (13.5, 9.5), (12, 9.5)]),
       ["applications-games", "joystick", "input-gamepad"])
    Sd("audio-headphones", P([(2, 9), (2, 5), (5, 2), (11, 2), (14, 5), (14, 9), (12.5, 9), (12.5, 5.6), (10.4, 3.5), (5.6, 3.5), (3.5, 5.6), (3.5, 9)])
       + r(1, 9, 4, 6) + r(11, 9, 4, 6), ["audio-headset", "headphones"])
    Sd("printer-device", r(4, 1.5, 8, 4) + P(*frame(1, 5.5, 14, 6.5, 1.5)) + r(4, 10, 8, 5), ["printer-network", "printer-printing"])

    # apps
    Sa("utilities-terminal", P(*frame(0.5, 1.5, 15, 13, 1.5)) + P([(3.5, 5), (5, 5), (8, 8), (5, 11), (3.5, 11), (6.5, 8)]) + r(8.5, 10, 4.5, 1.5),
       ["org.gnome.Terminal", "org.gnome.Console", "terminal", "mate-terminal", "gnome-terminal", "utilities-x-terminal",
        "application-x-executable", "text-x-script", "system-run-terminal"])
    Sa("system-file-manager", fold, ["org.gnome.Nautilus", "nautilus", "caja", "nemo", "file-manager"])
    Sa("web-browser", P(ring(8, 8, 16, 7.5), ring(8, 8, 16, 6)) + r(1, 7.25, 14, 1.5) +
       P([(7.25, 1.5), (8.75, 1.5), (8.75, 14.5), (7.25, 14.5)]) + r(2.5, 4, 11, 1.25) + r(2.5, 10.75, 11, 1.25),
       ["internet-web-browser", "firefox", "applications-internet", "network-workgroup-globe", "globe", "earth",
        "preferences-system-network", "network-proxy"])
    Sa("utilities-system-monitor", P([(0.5, 7.25), (3.5, 7.25), (5, 4), (7.5, 11), (10, 1), (11.5, 7.25), (15.5, 7.25), (15.5, 8.75),
                                      (10.6, 8.75), (10.1, 6.5), (7.6, 15), (4.9, 7.5), (4.3, 8.75), (0.5, 8.75)], rule="nonzero"),
       ["org.gnome.SystemMonitor", "system-monitor", "utilities-system-monitor-alt", "power-profile-performance"])
    Sa("accessories-calculator", P([(2.5, 0.5), (13.5, 0.5), (13.5, 15.5), (2.5, 15.5)], [(4, 2), (12, 2), (12, 5.5), (4, 5.5)],
                                   *[[(x, y), (x + 2, y), (x + 2, y + 2), (x, y + 2)] for x in (4, 7, 10) for y in (7, 10, 13 - .5)]),
       ["org.gnome.Calculator", "calc", "accessories-calculator-app"])
    Sa("accessories-text-editor", P([(2, 1), (14, 1), (14, 15), (2, 15)], [(3.5, 2.5), (12.5, 2.5), (12.5, 13.5), (3.5, 13.5)])
       + r(5, 4.5, 6, 1.5) + r(5, 7.5, 6, 1.5) + r(5, 10.5, 4, 1.5), ["text-x-generic", "text-editor", "org.gnome.TextEditor",
                                                                      "accessories-dictionary", "x-office-document"])
    Sa("accessories-screenshot", P([(1, 1), (5.5, 1), (5.5, 2.5), (2.5, 2.5), (2.5, 5.5), (1, 5.5)]) + rot(P([(1, 1), (5.5, 1), (5.5, 2.5), (2.5, 2.5), (2.5, 5.5), (1, 5.5)]), 90)
       + rot(P([(1, 1), (5.5, 1), (5.5, 2.5), (2.5, 2.5), (2.5, 5.5), (1, 5.5)]), 180) + rot(P([(1, 1), (5.5, 1), (5.5, 2.5), (2.5, 2.5), (2.5, 5.5), (1, 5.5)]), 270)
       + r(6, 6, 4, 4), ["org.gnome.Screenshot", "screenshot", "applets-screenshooter", "screenshot-recorded"])
    Sa("office-calendar", P([(1, 2.5), (15, 2.5), (15, 15), (1, 15)], [(2.5, 6.5), (13.5, 6.5), (13.5, 13.5), (2.5, 13.5)])
       + r(4, 0.5, 1.5, 3.5) + r(10.5, 0.5, 1.5, 3.5) + r(4, 8.5, 2, 2) + r(7, 8.5, 2, 2) + r(10, 8.5, 2, 2, cls="success") + r(4, 11, 2, 2),
       ["x-office-calendar", "org.gnome.Calendar", "calendar", "appointment-new", "x-office-calendar-app", "preferences-system-time",
        "org.gnome.clocks", "alarm-symbolic-cal"])
    Sa("mail-client", P(*frame(1, 3, 14, 10, 1.5)) + P([(1, 3), (3, 3), (8, 7), (13, 3), (15, 3), (8, 9)]),
       ["internet-mail", "evolution", "org.gnome.Evolution", "mail-app"])
    Sa("applications-multimedia", P([(4, 2), (14, 8), (4, 14)]) + r(1, 2, 1.5, 12), ["multimedia-player-app", "totem",
                                                                                      "multimedia-video-player"])
    Sa("applications-development", P([(5.5, 3.5), (6.5, 4.5), (3, 8), (6.5, 11.5), (5.5, 12.5), (1, 8)]) +
       rot(P([(5.5, 3.5), (6.5, 4.5), (3, 8), (6.5, 11.5), (5.5, 12.5), (1, 8)]), 180) + r(7.25, 2, 1.5, 12, rot=(15, 8, 8)),
       ["text-x-csrc", "text-html", "code", "utilities-code", "dev"])
    Sa("applications-science", P([(5, 1), (11, 1), (11, 2.5), (10, 2.5), (10, 6), (15, 15), (1, 15), (6, 6), (6, 2.5), (5, 2.5)],
                                 [(7.5, 2.5), (8.5, 2.5), (8.5, 6.5), (12.5, 13.5), (3.5, 13.5), (7.5, 6.5)]) + P([(4.5, 11), (11.5, 11), (12.5, 13.5), (3.5, 13.5)]),
       ["applications-education", "applications-engineering", "flask"])
    Sa("applications-graphics", P([(1, 15), (5.5, 5), (10, 15)]) + P([(9, 1), (15, 1), (15, 7), (9, 7)], [(10.5, 2.5), (13.5, 2.5), (13.5, 5.5), (10.5, 5.5)]),
       ["image-viewer-app", "applications-painting", "preferences-desktop-theme", "preferences-desktop-appearance"])
    Sa("applications-office", P([(1, 5), (5, 5), (5, 2), (11, 2), (11, 5), (15, 5), (15, 14), (1, 14)],
                                [(6.5, 3.5), (9.5, 3.5), (9.5, 5), (6.5, 5)]), ["x-office-briefcase", "briefcase"])


# ---------------------------------------------------------------- converter
CONVERTED = "converted"
CTX_DIR = {"applications": "apps", "apps": "apps", "places": "places", "devices": "devices",
           "mimetypes": "mimetypes", "status": "status", "actions": "actions", "categories": "categories",
           "emblems": "emblems", "emotes": "emotes", "animations": "animations", "international": "intl",
           "panel": "panel", "stock": "stock", "legacy": "legacy"}
CTX_NAME = {"apps": "Applications", "places": "Places", "devices": "Devices", "mimetypes": "MimeTypes",
            "status": "Status", "actions": "Actions", "categories": "Categories", "emblems": "Emblems",
            "emotes": "Emotes", "animations": "Animations", "intl": "International", "panel": "Panel",
            "stock": "Stock", "legacy": "Legacy", "other": "Other"}

# Palette ramps as (position, colour). Neutrals are inverted, so white paper turns into a
# near-black surface and dark outlines into amber; hues keep their lightness order.
RAMP_NEUTRAL = [(0, "#160b09"), (.2, "#2e170c"), (.45, "#7a4113"), (.75, ACC), (1, "#ffb469")]
RAMP_AMBER = [(0, "#120703"), (.3, "#5a2e0e"), (.55, ACC), (.8, "#ffa54d"), (1, "#ffe2c2")]
RAMP_ALERT = [(0, "#1a0200"), (.3, LIFT), (.5, ALERT), (.8, "#ff7a6b"), (1, "#ffd9d4")]
RAMP_MINT = [(0, "#03160c"), (.3, "#145c38"), (.55, MINT), (.8, "#aef2cc"), (1, "#e8fff1")]
NAMED = {"black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0), "green": (0, 128, 0),
         "lime": (0, 255, 0), "blue": (0, 0, 255), "yellow": (255, 255, 0), "orange": (255, 165, 0),
         "gray": (128, 128, 128), "grey": (128, 128, 128), "silver": (192, 192, 192), "navy": (0, 0, 128),
         "teal": (0, 128, 128), "purple": (128, 0, 128), "maroon": (128, 0, 0), "olive": (128, 128, 0),
         "aqua": (0, 255, 255), "cyan": (0, 255, 255), "magenta": (255, 0, 255), "fuchsia": (255, 0, 255),
         "darkgray": (169, 169, 169), "darkgrey": (169, 169, 169), "lightgray": (211, 211, 211),
         "lightgrey": (211, 211, 211), "whitesmoke": (245, 245, 245), "gainsboro": (220, 220, 220),
         "dimgray": (105, 105, 105), "dimgrey": (105, 105, 105), "brown": (165, 42, 42),
         "pink": (255, 192, 203), "gold": (255, 215, 0)}


def _hex(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def _ramp(stops, t):
    t = min(1.0, max(0.0, t))
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if t <= p1:
            f = 0 if p1 == p0 else (t - p0) / (p1 - p0)
            a, b = _hex(c0), _hex(c1)
            return tuple(round(a[i] + (b[i] - a[i]) * f) for i in range(3))
    return _hex(stops[-1][1])


def remap(r, g, b):
    """Map one sRGB colour onto the Evangelion palette."""
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    deg = h * 360
    if s < 0.15 or l < 0.06 or l > 0.97:
        return _ramp(RAMP_NEUTRAL, 1 - l)
    if deg < 18 or deg >= 330:
        return _ramp(RAMP_ALERT, l)
    if 70 <= deg < 180:
        return _ramp(RAMP_MINT, l)
    return _ramp(RAMP_AMBER, l)       # blues, purples, oranges, yellows → amber


COLOR_PROP = re.compile(r"((?<![\w-])(?:fill|stroke|stop-color|flood-color|lighting-color|solid-color|color)"
                        r"\s*(?:=\s*[\"']\s*|:\s*))(#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|[a-zA-Z]+)")


def remap_light(r, g, b):
    """For grey-only icons drawn light for dark panels: keep their lightness instead of inverting it."""
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return _ramp(RAMP_NEUTRAL, l) if s < 0.15 or l < 0.06 or l > 0.97 else remap(r, g, b)


def pick_mapper(colors):
    """remap, unless every colour is grey and the icon is mostly light (a mono icon for dark panels)."""
    colors = [c for c in colors if c is not None]
    if not colors:
        return remap
    hls = [colorsys.rgb_to_hls(r / 255, g / 255, b / 255) for r, g, b in colors]
    if all(s < 0.15 or l < 0.06 or l > 0.97 for _, l, s in hls) and sum(l for _, l, _ in hls) / len(hls) > 0.6:
        return remap_light
    return remap


def _parse_color(v):
    low = v.lower()
    if low.startswith("#"):
        h = low[1:]
        h = "".join(c * 2 for c in h) if len(h) in (3, 4) else h
        return _hex("#" + h[:6]) if len(h) in (6, 8) else None
    if low.startswith("rgb"):
        try:
            parts = [x.strip() for x in low[low.index("(") + 1:-1].replace("/", ",").split(",") if x.strip()]
            return tuple(round(float(x[:-1]) * 2.55) if x.endswith("%") else round(float(x)) for x in parts[:3])
        except ValueError:
            return None
    return NAMED.get(low)


def remap_symbolic(r, g, b):
    """Symbolic icons: greys become the ink foreground, colours (warning/error/success) the palette's."""
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return _hex(INK) if s < 0.15 or l < 0.06 or l > 0.97 else remap(r, g, b)


def _recolor_value(v, mapper=remap):
    low = v.lower()
    if low.startswith("#"):
        h = low[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) not in (6, 8):
            return v
        rgb, alpha = _hex("#" + h[:6]), h[6:]
        return "#%02x%02x%02x" % mapper(*rgb) + alpha
    if low.startswith("rgb"):
        parts = [x.strip() for x in low[low.index("(") + 1:-1].replace("/", ",").split(",") if x.strip()]
        try:
            rgb = [round(float(x[:-1]) * 2.55) if x.endswith("%") else round(float(x)) for x in parts[:3]]
        except ValueError:
            return v
        nr, ng, nb = mapper(*rgb)
        return f"rgba({nr},{ng},{nb},{parts[3]})" if len(parts) > 3 else "#%02x%02x%02x" % (nr, ng, nb)
    if low in NAMED:
        return "#%02x%02x%02x" % mapper(*NAMED[low])
    return v                           # none, currentColor, inherit, url(#…), transparent


def convert_svg(src, dst, mapper=None):
    raw = open(src, "rb").read()
    if raw[:2] == b"\x1f\x8b":         # .svgz
        raw = gzip.decompress(raw)
    svg = raw.decode("utf-8", errors="replace")
    if mapper is None:
        mapper = pick_mapper([_parse_color(m.group(2)) for m in COLOR_PROP.finditer(svg)] or [(0, 0, 0)])
    svg = COLOR_PROP.sub(lambda m: m.group(1) + _recolor_value(m.group(2), mapper), svg)
    # Unpainted shapes default to black, which would vanish on a dark panel: give the root a fill.
    root = re.search(r"<svg\b[^>]*>", svg)
    if root and not re.search(r"\sfill\s*=", root.group(0)):
        svg = svg[:root.start()] + root.group(0)[:4] + ' fill="#%02x%02x%02x"' % mapper(0, 0, 0) + svg[root.start() + 4:]
    with open(dst, "w", encoding="utf-8") as f:
        f.write(svg)


def _recolor_rgba(px):
    seen = {bytes(px[i:i + 3]) for i in range(0, len(px), 4) if px[i + 3] > 32}
    mapper = pick_mapper([tuple(c) for c in list(seen)[:4000]])
    cache = {}
    for i in range(0, len(px), 4):
        if px[i + 3] == 0:
            continue
        key = bytes(px[i:i + 3])
        c = cache.get(key)
        if c is None:
            c = cache[key] = bytes(mapper(*key))
        px[i:i + 3] = c
    return px


def png_read(path):
    """Minimal PNG decoder (non-interlaced, any colour type, 1-16 bit) → (w, h, RGBA bytearray)."""
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, plte, trns = 8, [], b"", b""
    while pos < len(data):
        ln = int.from_bytes(data[pos:pos + 4], "big")
        typ, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, bd, ct, _, _, il = struct.unpack(">IIBBBBB", body)
        elif typ == b"PLTE":
            plte = body
        elif typ == b"tRNS":
            trns = body
        elif typ == b"IDAT":
            idat.append(body)
        elif typ == b"IEND":
            break
    if il:
        raise ValueError("interlaced PNG (install Pillow to convert it)")
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ct]
    bpp = max(1, ch * bd // 8)
    stride = (w * ch * bd + 7) // 8
    raw, prev, rows, i = zlib.decompress(b"".join(idat)), bytearray(stride), [], 0
    for _ in range(h):
        f, line = raw[i], bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        if f == 1:
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 255
        elif f == 2:
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 255
        elif f == 3:
            for x in range(stride):
                line[x] = (line[x] + ((line[x - bpp] if x >= bpp else 0) + prev[x]) // 2) & 255
        elif f == 4:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                b, c = prev[x], prev[x - bpp] if x >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line
    out = bytearray()
    for line in rows:
        if bd == 16:
            line = line[::2]
        if bd < 8:
            vals = [(line[k // (8 // bd)] >> (8 - bd - (k % (8 // bd)) * bd)) & ((1 << bd) - 1) for k in range(w)]
        else:
            vals = line
        for x in range(w):
            if ct == 6:
                out += vals[x * 4:x * 4 + 4]
            elif ct == 2:
                out += vals[x * 3:x * 3 + 3] + b"\xff"
            elif ct == 4:
                g, a = vals[x * 2], vals[x * 2 + 1]
                out += bytes((g, g, g, a))
            elif ct == 0:
                g = vals[x] if bd >= 8 else vals[x] * 255 // ((1 << bd) - 1)
                out += bytes((g, g, g, 255))
            else:
                k = vals[x]
                out += plte[k * 3:k * 3 + 3] + bytes((trns[k] if k < len(trns) else 255,))
    return w, h, out


def xpm_read(path):
    """Minimal XPM 3 decoder (the format many /usr/share/pixmaps icons use) → (w, h, RGBA bytearray)."""
    strings = re.findall(r'"((?:[^"\\]|\\.)*)"', open(path, errors="replace").read())
    w, h, n, cpp = (int(x) for x in strings[0].split()[:4])
    table = {}
    for line in strings[1:1 + n]:
        key, rest = line[:cpp], line[cpp:].split()
        spec = dict(zip(rest[::2], rest[1::2]))
        v = spec.get("c") or spec.get("g") or spec.get("m") or "None"
        if v.lower() == "none":
            table[key] = b"\0\0\0\0"
        else:
            rgb = _parse_color(v) or _parse_color(v.replace("gray", "grey")) or (0, 0, 0)
            table[key] = bytes(rgb) + b"\xff"
    out = bytearray()
    for row in strings[1 + n:1 + n + h]:
        for x in range(w):
            out += table.get(row[x * cpp:(x + 1) * cpp], b"\0\0\0\0")
    return w, h, out


def png_write(path, w, h, rgba):
    def chunk(t, b):
        return len(b).to_bytes(4, "big") + t + b + zlib.crc32(t + b).to_bytes(4, "big")
    raw = b"".join(b"\x00" + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def convert_raster(src, dst):
    """PNG or XPM → recoloured RGBA PNG. Uses Pillow for PNGs when present, else the built-in decoders."""
    if src.endswith(".xpm"):
        w, h, px = xpm_read(src)
        png_write(dst, w, h, _recolor_rgba(px))
        return
    try:
        from PIL import Image
    except ImportError:
        w, h, px = png_read(src)
        png_write(dst, w, h, _recolor_rgba(px))
        return
    im = Image.open(src).convert("RGBA")
    im = Image.frombytes("RGBA", im.size, bytes(_recolor_rgba(bytearray(im.tobytes()))))
    im.save(dst)


def data_dirs():
    home = os.path.expanduser("~")
    dirs = [os.environ.get("XDG_DATA_HOME", os.path.join(home, ".local", "share"))]
    dirs += [d for d in os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":") if d]
    dirs += [os.path.join(home, ".local/share/flatpak/exports/share"), "/var/lib/flatpak/exports/share",
             "/usr/local/share", "/usr/share"]
    return list(dict.fromkeys(os.path.normpath(d) for d in dirs))


def icon_bases():
    bases = [os.path.join(os.path.expanduser("~"), ".icons")] + [os.path.join(d, "icons") for d in data_dirs()]
    return [b for b in dict.fromkeys(bases) if os.path.isdir(b)]


def installed_themes():
    names = set()
    for b in icon_bases():
        for t in os.listdir(b):
            if os.path.isfile(os.path.join(b, t, "index.theme")):
                names.add(t)
    return names


def theme_index(theme):
    for b in icon_bases():
        idx = os.path.join(b, theme, "index.theme")
        if os.path.isfile(idx):
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                cp.read(idx, encoding="utf-8")
                return cp
            except configparser.Error:
                return None
    return None


def current_themes():
    """The icon themes the desktop uses now (MATE, Cinnamon, GNOME, GTK settings), Evangelion excluded."""
    found = []
    for schema in ("org.mate.interface", "org.cinnamon.desktop.interface", "org.gnome.desktop.interface"):
        try:
            v = subprocess.run(["gsettings", "get", schema, "icon-theme"], capture_output=True, text=True,
                               timeout=5).stdout.strip().strip("'")
        except (OSError, subprocess.SubprocessError):
            v = ""
        if v:
            found.append(v)
    ini = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "gtk-3.0", "settings.ini")
    if os.path.isfile(ini):
        m = re.search(r"^\s*gtk-icon-theme-name\s*=\s*(\S+)", open(ini, errors="replace").read(), re.M)
        if m:
            found.append(m.group(1).strip("'\""))
    return [t for t in dict.fromkeys(found) if t != "Evangelion"]


def default_sources():
    """Current themes and what they inherit, then Adwaita and hicolor, then every other installed theme, then pixmaps."""
    order = []

    def add(t, depth=0):
        if t in order or t == "Evangelion" or depth > 10:
            return
        cp = theme_index(t)
        if cp is None:
            return
        order.append(t)
        for p in cp.get("Icon Theme", "Inherits", fallback="").split(","):
            if p.strip():
                add(p.strip(), depth + 1)
    for t in current_themes() + ["Adwaita", "hicolor"]:
        add(t)
    for t in sorted(installed_themes()):
        add(t)
    return order + ["pixmaps"]


SIZE_DIR = re.compile(r"^(\d+)(?:x\d+)?(?:@(\d+)x?)?$")
ICON_EXT = {".svg": "svg", ".svgz": "svg", ".png": "png", ".xpm": "xpm"}


def theme_files(theme):
    """Yield (name, path, kind, px, ctx, symbolic) for every icon file of an installed theme.

    Walks the folders on disk, not only those index.theme lists, so icons in unlisted folders are found too."""
    if theme == "pixmaps":
        for d in [os.path.join(x, "pixmaps") for x in data_dirs()] + ["/var/lib/snapd/desktop/icons"]:
            if os.path.isdir(d):
                for f in sorted(os.listdir(d)):
                    stem, ext = os.path.splitext(f)
                    if ext in ICON_EXT and os.path.isfile(os.path.join(d, f)):
                        yield stem, os.path.join(d, f), ICON_EXT[ext], 48, "apps", False
        return
    for base in icon_bases():
        root = os.path.join(base, theme)
        if not os.path.isfile(os.path.join(root, "index.theme")) or os.path.realpath(root) == os.path.realpath(OUT):
            continue
        cp = theme_index(theme)
        for dp, dns, fns in os.walk(root):
            dns.sort()
            rel = os.path.relpath(dp, root).replace(os.sep, "/")
            parts = rel.split("/")
            if rel == "." or "cursors" in parts:
                continue
            sec = cp[rel] if cp is not None and cp.has_section(rel) else {}
            size, scale = 48, 1
            for p in parts:
                m = SIZE_DIR.match(p)
                if m:
                    size, scale = int(m.group(1)), int(m.group(2) or 1)
            size = int(sec.get("Size", size) or size)
            scale = int(sec.get("Scale", scale) or scale)
            ctx = CTX_DIR.get(sec.get("Context", "").strip().lower())
            for p in reversed(parts):
                ctx = ctx or CTX_DIR.get(p.lower())
            sym_dir = "symbolic" in rel
            for f in fns:
                stem, ext = os.path.splitext(f)
                path = os.path.join(dp, f)
                if ext in ICON_EXT and os.path.isfile(path):
                    yield stem, path, ICON_EXT[ext], size * scale, ctx or "other", sym_dir or "symbolic" in stem


def convert(sources, png=True):
    if not os.path.isfile(os.path.join(OUT, "index.theme")):
        raise SystemExit(f"{OUT} has no index.theme: generate or install the Evangelion icons first")
    conv = os.path.join(OUT, CONVERTED)
    if os.path.isdir(conv):
        shutil.rmtree(conv)
    have = set()
    for dp, dns, fns in os.walk(OUT):
        dns[:] = [d for d in dns if d != CONVERTED]
        have.update(os.path.splitext(f)[0] for f in fns)
    try:
        import PIL  # noqa: F401
        pillow = True
    except ImportError:
        pillow = False
    cap = 256 if pillow else 128      # the built-in PNG decoder is slower: pick smaller sizes
    picked, origin = {}, {}
    for theme in sources:
        best = {}
        for name, path, kind, px, ctx, sym in theme_files(theme):
            if name in have or name in picked or (kind != "svg" and not png) or (sym and kind != "svg"):
                continue
            score = 10_000 if kind == "svg" else (px if px <= cap else cap - px / 10_000) - (kind == "xpm")
            if name not in best or score > best[name][0]:
                best[name] = (score, path, kind, px, ctx, sym)
        picked.update(best)
        origin.update((n, theme) for n in best)
    done, failed, per_theme = 0, [], {}
    for name, (_, path, kind, px, ctx, sym) in sorted(picked.items()):
        if sym:
            sub, ext = os.path.join(conv, "symbolic", ctx), "svg"
        elif kind == "svg":
            sub, ext = os.path.join(conv, "scalable", ctx), "svg"
        else:
            sub, ext = os.path.join(conv, str(px), ctx), "png"
        os.makedirs(sub, exist_ok=True)
        try:
            dst = os.path.join(sub, f"{name}.{ext}")
            if kind == "svg":
                convert_svg(path, dst, remap_symbolic if sym else None)
            else:
                convert_raster(path, dst)
            done += 1
            per_theme[origin[name]] = per_theme.get(origin[name], 0) + 1
        except Exception as e:  # a broken source icon must not stop the run
            failed.append(f"{path}: {e}")
    write_index()
    print(f"converted {done} icons → {os.path.normpath(conv)}", file=sys.stderr)
    print("  from " + ", ".join(f"{t} {n}" for t, n in per_theme.items()), file=sys.stderr)
    if not pillow and png:
        print("  Pillow is not installed: PNGs were converted with the slower built-in decoder", file=sys.stderr)
    for f in failed[:10]:
        print(f"  skipped {f}", file=sys.stderr)
    if len(failed) > 10:
        print(f"  … and {len(failed) - 10} more skipped", file=sys.stderr)
    report(have | set(picked))


def report(names):
    """List app icons that still cannot come from this theme, so it is clear what escapes and why."""
    absolute, missing = set(), set()
    for d in [os.path.join(x, "applications") for x in data_dirs()] + ["/var/lib/snapd/desktop/applications"]:
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            if not f.endswith(".desktop"):
                continue
            try:
                m = re.search(r"^Icon\s*=\s*(.+)$", open(os.path.join(d, f), errors="replace").read(), re.M)
            except OSError:
                continue
            icon = m.group(1).strip() if m else ""
            if not icon:
                continue
            if os.path.isabs(icon):
                absolute.add(f"{f[:-8]} ({icon})")
            elif re.sub(r"\.(png|svgz?|xpm)$", "", icon) not in names:
                missing.add(icon)
    if absolute:
        print(f"  {len(absolute)} app(s) give their icon as a file path, which no icon theme can replace: "
              + ", ".join(sorted(absolute)[:8]) + (" …" if len(absolute) > 8 else ""), file=sys.stderr)
    if missing:
        print(f"  {len(missing)} app icon name(s) are not installed in any icon theme: "
              + ", ".join(sorted(missing)[:12]) + (" …" if len(missing) > 12 else ""), file=sys.stderr)


# ---------------------------------------------------------------- index.theme
def write_index():
    """List every icon directory under OUT (generated, symbolic and converted)."""
    dirs = []
    for dp, dns, fns in os.walk(OUT):
        dns.sort()
        if any(f.endswith((".svg", ".png")) for f in fns):
            dirs.append(os.path.relpath(dp, OUT).replace(os.sep, "/"))
    dirs.sort(key=lambda d: (d.startswith(CONVERTED), d))
    out = ["[Icon Theme]", "Name=Evangelion",
           "Comment=Amber-on-black NERV terminal icons in the Evangelion palette",
           "Inherits=Adwaita,hicolor", "Example=folder", "FollowsColorScheme=false",
           "Directories=" + ",".join(dirs), ""]
    for d in dirs:
        parts = d.split("/")
        ctx = CTX_NAME.get(parts[-1], "Other")
        if parts[0] == CONVERTED and parts[1] not in ("scalable", "symbolic"):
            sz = int(parts[1])
            out += [f"[{d}]", f"Size={sz}", "MinSize=8", "MaxSize=512", f"Context={ctx}", "Type=Scalable", ""]
            continue
        sz = 16 if "symbolic" in parts[:2] else 64
        out += [f"[{d}]", f"Size={sz}", "MinSize=8", "MaxSize=512", f"Context={ctx}", "Type=Scalable", ""]
    with open(os.path.join(OUT, "index.theme"), "w") as f:
        f.write("\n".join(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Generate the Evangelion icon theme, or convert other icons to it.")
    ap.add_argument("out", nargs="?", default=DEFAULT_OUT, help="icon theme directory (default: icons/Evangelion)")
    ap.add_argument("--convert", action="store_true", help="recolour icons from installed themes into OUT/converted")
    ap.add_argument("--source", action="append", metavar="THEME",
                    help="icon theme to convert from, in priority order; 'pixmaps' means /usr/share/pixmaps "
                         "(default: the current icon theme and what it inherits, Adwaita, hicolor, every other "
                         "installed theme, then pixmaps)")
    ap.add_argument("--no-png", action="store_true", help="convert SVG icons only")
    args = ap.parse_args()
    OUT = os.path.abspath(args.out)
    if args.convert:
        convert(args.source or default_sources(), png=not args.no_png)
        sys.exit(0)
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    build_apps(); build_places(); build_devices(); build_mimes(); build_status(); build_symbolic()
    write_index()
    files = sum(1 for c, n in written)
    print(f"wrote {files} icon names → {os.path.normpath(OUT)}", file=sys.stderr)
