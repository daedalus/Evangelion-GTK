# Evangelion — GTK / MATE / Cinnamon / GNOME theme

I, Darío Clavijo can only take credit for prompting several LLMs to make this piece of work.

An amber-on-black terminal theme for MATE, Cinnamon and GNOME, with a matching icon theme.

> **Source:** this theme is based on the [Evangelion UI kit](https://www.ff.bio/ui/evangelion) by
> [ff.bio](https://www.ff.bio). The colors are its **Original** theme tokens, taken from the kit's
> [theming docs](https://www.ff.bio/ui/evangelion/docs/theming); the type follows the franchise's
> typographic identity as documented on [Fonts in Use](https://fontsinuse.com/uses/28760/neon-genesis-evangelion).

| token | value | used for |
|---|---|---|
| bg | `#060405` | windows, panels, headerbars |
| surface / surface-2 | `#0b0607` / `#12090a` | views, entries, menus, cards |
| accent | `#f08724` | text accents, borders, selection, active fills |
| ink / muted | `#f4e8dc` / `rgba(244,232,220,.62)` | body text |
| alert / alert-lift | `#e31c18` / `#4a0700` | destructive actions, close hover, errors |
| mint | `#5ee39b` | switches that are on, success, "nominal" states |
| border / border-soft | amber at 50 % / 24 % | hairlines |

The design has square corners everywhere, 1 px amber hairlines, CRT scanlines in the titlebars, a glow
on hover and focus, segmented progress bars, hazard stripes on destructive buttons when you hover them,
and square radio buttons.

![preview](preview.png)

The screenshot above is MATE 1.26 with Marco, mate-panel and the GTK 3 widget factory. Without the
optional fonts installed, it uses fallback fonts.

## Typography

The fonts mirror the Evangelion type system described in
[Fonts in Use](https://fontsinuse.com/uses/28760/neon-genesis-evangelion), using open-licensed
equivalents:

| role | in Evangelion | in this theme |
|---|---|---|
| interface, menus, body text | Helvetica / Neue Helvetica | **Inter** |
| window titles, dialogs, clocks | Matisse EB | **Shippori Mincho** (ExtraBold) |
| HUD labels, OSD, signage | Eurostile | **Michroma** |
| terminal, code, data readouts | monospace | **Share Tech Mono** |

All four are under the SIL Open Font License and are only downloaded when you run
`./install.sh --fonts`. Without them the theme falls back to your system fonts.

## What's included

```
Evangelion/
├── index.theme
├── gtk-3.0/      gtk.css (Evangelion layer, including mate-panel and Caja) + _base.css (generated, recolored Adwaita-dark)
├── gtk-4.0/      libadwaita named-color overrides + extra styling
├── cinnamon/     cinnamon.css: panel, menu, applets, calendar, notifications, alt-tab, expo, OSD, desklets
├── gnome-shell/  gnome-shell.css: overrides on top of the stock shell theme (needs the User Themes extension)
└── metacity-1/   metacity-theme-3.xml: window frames for MATE (Marco), Cinnamon (Muffin) and Metacity
icons/Evangelion/ icon theme: apps, places, devices, mimetypes, status (64 px SVG) + symbolic (16 px)
```

## Icons

![icons](icons-preview.png)

`icons/Evangelion` is a freedesktop icon theme drawn in the same palette: amber hairlines on near-black
tiles, a chamfered corner, faint scanlines, mint for "nominal" states and vermilion for errors, the full
trash and PDFs. It has about 280 drawn icons and nearly 1,200 names, including aliases for common
GNOME, MATE and Cinnamon apps (Files/Caja/Nemo, Terminal, Text Editor/Pluma/Xed, Settings, System
Monitor and others), folders, drives and devices, file types, dialogs, and the symbolic icons that
panels and headerbars use (window buttons, volume, Wi-Fi signal, battery levels, network). The symbolic
icons are built from plain fills, so GTK recolors them with the theme's foreground, warning, error and
success colors. Any icon the theme does not draw falls back to Adwaita, then hicolor.

The installer copies it to `~/.local/share/icons/Evangelion` (or `/usr/share/icons` with `--system`) and,
with `--apply`, selects it. Pass `--no-icons` to keep your current icons. To pick it by hand, choose
**Evangelion** under Icons in MATE Appearance, Cinnamon Themes or GNOME Tweaks.

### Converting other icons

The theme draws about 280 icons. Everything else falls back to Adwaita and hicolor, which would still
show up in their original colors. The generator can also recolor those icons into the palette:

```bash
./install.sh --convert-icons
```

This recolors every icon the theme doesn't draw, from these sources in order:
- your current icon theme and the themes it inherits from
- Adwaita, then hicolor, where apps install their icons, including Flatpak and Snap apps
- every other installed icon theme
- `/usr/share/pixmaps`

For each icon name, the first source that has it wins. The results go to
`~/.local/share/icons/Evangelion/converted`.

Every color is mapped onto the palette. Grays are inverted, so white paper turns into a dark surface and
dark outlines turn amber. Blues, purples and yellows become amber, reds become vermilion and greens
become mint, and lightness is kept, so shading survives. Gray-only icons that are drawn light for dark
panels keep their lightness instead of being inverted. Symbolic icons get the ink color, so they also
look right where GTK doesn't recolor them, such as tray icons and non-GTK apps.

SVG, SVGZ, PNG and XPM files are all converted. Pillow is used for PNGs when it's installed. Otherwise
a built-in decoder handles them, so no extra packages are needed. At the end, the converter lists any app
icons that still can't come from the theme. These are launchers that give a file path instead of an icon
name, which no icon theme can replace, and names that no installed theme ships. Run the installer with
the flag again after you install new apps.

To convert into another directory or from other themes:

```bash
python3 build/icons.py --convert --source Papirus --source hicolor ~/.local/share/icons/Evangelion
```

The converted icons keep their original licenses and are only made on your machine. They are not part
of this repository.

All icons are generated from code. To change one, edit `build/icons.py` and rebuild:

```bash
python3 build/icons.py
```

```bash
node build/icons-preview.js
```

The second command redraws `icons-preview.png` and needs Playwright.

## Install

```bash
./install.sh --fonts --apply
```

* `--fonts` downloads Inter, Shippori Mincho, Michroma and Share Tech Mono (all OFL) from the
  google/fonts repository into `~/.local/share/fonts/evangelion`. Without these fonts the theme falls
  back to your system fonts. It still works, but it looks less like the source material.
* `--apply` sets the theme and the icon theme with `gsettings` for MATE, Cinnamon and/or GNOME.
* `--system` installs to `/usr/share/themes` and `/usr/share/icons` instead of `~/.themes` and
  `~/.local/share/icons`.
* `--no-icons` skips the icon theme.
* `--convert-icons` also recolors every installed icon that the theme doesn't draw into the palette.
  This covers other icon themes, app icons and `/usr/share/pixmaps`. See
  [Converting other icons](#converting-other-icons).
* `--uninstall` removes the theme and the icons, and restores any `~/.config/gtk-4.0/gtk.css` that the installer backed up.

To set the theme by hand:

* **MATE:** open *Control Center → Appearance → Theme → Customize*. Set Controls and Window Border to
  **Evangelion**.
* **Cinnamon:** open *System Settings → Themes* and set Applications, Window borders and Desktop to **Evangelion**.
* **GNOME:** in *GNOME Tweaks*, set Legacy Applications to **Evangelion**. Then set Shell to **Evangelion**,
  which needs the *User Themes* extension.

GTK 4 and libadwaita apps ignore GTK themes, so the installer copies `gtk-4.0/gtk.css` into
`~/.config/gtk-4.0/`. That is the only supported way to restyle them.

## Rebuilding the GTK 3 base

`gtk-3.0/_base.css` is generated from the Adwaita-dark stylesheet built into your copy of libgtk-3. Every
color is remapped onto the palette and every radius is set to 0. To rebuild it against your GTK version:

```bash
python3 build/recolor.py /usr/lib/x86_64-linux-gnu/libgtk-3.so.0 > Evangelion/gtk-3.0/_base.css
```

All hand-written styling is in `gtk-3.0/gtk.css`, which is the file to edit.

## Credits

* **Design source:** [Evangelion UI](https://www.ff.bio/ui/evangelion) by [ff.bio](https://www.ff.bio).
  The palette comes from that kit. This theme is an independent port and is not affiliated with
  ff.bio or with the *Neon Genesis Evangelion* franchise.
* Fonts: Inter, Shippori Mincho, Michroma and Share Tech Mono (SIL Open Font License). They are
  downloaded on request and not bundled.
* Typography reference: [“Neon Genesis Evangelion” on Fonts in Use](https://fontsinuse.com/uses/28760/neon-genesis-evangelion)
  by Peiran Tan.

## License

[MIT](LICENSE), with one exception: `Evangelion/gtk-3.0/_base.css` is generated from GTK's Adwaita
theme and stays under LGPL-2.1-or-later.
