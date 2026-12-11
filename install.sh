#!/usr/bin/env bash
# Evangelion theme installer — GTK 3/4, MATE, Cinnamon, GNOME Shell, Marco/Metacity/Muffin
#   ./install.sh            install for the current user (~/.themes)
#   ./install.sh --system   install to /usr/share/themes and /usr/share/icons (needs sudo)
#   ./install.sh --fonts    also download the fonts (Barlow Condensed, League Gothic,
#                           Share Tech Mono) from Google Fonts into ~/.local/share/fonts
#   ./install.sh --apply    also switch MATE/Cinnamon/GNOME to the theme and icons via gsettings
#   ./install.sh --no-icons skip the Evangelion icon theme
#   ./install.sh --convert-icons  also recolor every installed icon the theme does not draw (other
#                           icon themes, app icons, /usr/share/pixmaps) into the Evangelion palette
#   ./install.sh --uninstall
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
SRC="$ROOT/Evangelion"; ICONS_SRC="$ROOT/icons/Evangelion"
DEST="$HOME/.themes"; ICON_DEST="${XDG_DATA_HOME:-$HOME/.local/share}/icons"
FONTS=0; APPLY=0; UNINSTALL=0; ICONS=1; CONVERT=0
for a in "$@"; do case "$a" in
  --system) DEST=/usr/share/themes; ICON_DEST=/usr/share/icons ;;
  --no-icons) ICONS=0 ;;
  --convert-icons) CONVERT=1 ;;
  --fonts) FONTS=1 ;;
  --apply) APPLY=1 ;;
  --uninstall) UNINSTALL=1 ;;
  -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
  *) echo "unknown option: $a" >&2; exit 1 ;;
esac; done

GTK4_CFG="${XDG_CONFIG_HOME:-$HOME/.config}/gtk-4.0"
MARK="/* evangelion-theme */"

if [[ $UNINSTALL == 1 ]]; then
  rm -rf "$DEST/Evangelion" "$ICON_DEST/Evangelion"
  for f in gtk.css gtk-dark.css; do
    if [[ -f "$GTK4_CFG/$f" ]] && head -1 "$GTK4_CFG/$f" | grep -qF "$MARK"; then
      rm "$GTK4_CFG/$f"
      [[ -f "$GTK4_CFG/$f.pre-evangelion" ]] && mv "$GTK4_CFG/$f.pre-evangelion" "$GTK4_CFG/$f"
    fi
  done
  echo "Evangelion removed. Pick another theme in Settings / Themes."; exit 0
fi

mkdir -p "$DEST"
rm -rf "$DEST/Evangelion"
cp -r "$SRC" "$DEST/Evangelion"
echo "installed theme → $DEST/Evangelion"

if [[ $ICONS == 1 ]]; then
  mkdir -p "$ICON_DEST"
  rm -rf "$ICON_DEST/Evangelion"
  cp -a "$ICONS_SRC" "$ICON_DEST/Evangelion"
  if [[ $CONVERT == 1 ]]; then
    python3 "$ROOT/build/icons.py" --convert "$ICON_DEST/Evangelion" || echo "icon conversion failed" >&2
  fi
  gtk-update-icon-cache -f -q "$ICON_DEST/Evangelion" 2>/dev/null || true
  echo "installed icons → $ICON_DEST/Evangelion"
fi

# libadwaita ignores GTK_THEME, so GTK 4 apps are styled through the user's gtk-4.0 config.
mkdir -p "$GTK4_CFG"
for f in gtk.css gtk-dark.css; do
  if [[ -f "$GTK4_CFG/$f" ]] && ! head -1 "$GTK4_CFG/$f" | grep -qF "$MARK"; then
    cp "$GTK4_CFG/$f" "$GTK4_CFG/$f.pre-evangelion"
    echo "backed up existing $GTK4_CFG/$f → $f.pre-evangelion"
  fi
  { echo "$MARK"; cat "$SRC/gtk-4.0/gtk.css"; } > "$GTK4_CFG/$f"
done
echo "installed GTK 4 / libadwaita styles → $GTK4_CFG"

if [[ $FONTS == 1 ]]; then
  FD="$HOME/.local/share/fonts/evangelion"; mkdir -p "$FD"
  base=https://raw.githubusercontent.com/google/fonts/main/ofl
  for f in barlowcondensed/BarlowCondensed-Regular.ttf barlowcondensed/BarlowCondensed-Medium.ttf \
           barlowcondensed/BarlowCondensed-SemiBold.ttf barlowcondensed/BarlowCondensed-Bold.ttf \
           leaguegothic/LeagueGothic%5Bwdth%5D.ttf sharetechmono/ShareTechMono-Regular.ttf; do
    out="$FD/$(basename "${f//%5B/[}" | sed 's/%5D/]/')"
    curl -fsSL "$base/$f" -o "$out" && echo "font: $(basename "$out")" || echo "could not fetch $f" >&2
  done
  fc-cache -f "$FD" >/dev/null 2>&1 || true
fi

if [[ $APPLY == 1 ]]; then
  if gsettings list-schemas | grep -qx org.mate.interface; then
    gsettings set org.mate.interface gtk-theme Evangelion
    gsettings set org.mate.Marco.general theme Evangelion
    [[ $ICONS == 1 ]] && gsettings set org.mate.interface icon-theme Evangelion
    echo "applied to MATE (controls + Marco window borders)"
  fi
  if gsettings list-schemas | grep -qx org.cinnamon.theme; then
    gsettings set org.cinnamon.desktop.interface gtk-theme Evangelion
    gsettings set org.cinnamon.desktop.wm.preferences theme Evangelion
    gsettings set org.cinnamon.theme name Evangelion
    [[ $ICONS == 1 ]] && gsettings set org.cinnamon.desktop.interface icon-theme Evangelion
    echo "applied to Cinnamon"
  fi
  if gsettings list-schemas | grep -qx org.gnome.desktop.interface; then
    gsettings set org.gnome.desktop.interface gtk-theme Evangelion
    gsettings set org.gnome.desktop.interface color-scheme prefer-dark
    [[ $ICONS == 1 ]] && gsettings set org.gnome.desktop.interface icon-theme Evangelion
    gsettings set org.gnome.desktop.wm.preferences theme Evangelion 2>/dev/null || true
    if gsettings list-schemas | grep -qx org.gnome.shell.extensions.user-theme; then
      gsettings set org.gnome.shell.extensions.user-theme name Evangelion
    fi
    echo "applied to GNOME (shell theme needs the User Themes extension)"
  fi
fi
echo "done. On GNOME/Cinnamon, log out and back in to reload the shell theme. MATE applies it immediately."
