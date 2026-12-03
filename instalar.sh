#!/usr/bin/env bash
# Instala el launcher de fangames en Linux, para tu usuario:
#   curl -fsSL https://raw.githubusercontent.com/Gabriel-Vallejo/fangames-launcher/main/instalar.sh | bash
# Vuelve a ejecutarlo para actualizar. Solo pide sudo para los paquetes del sistema.
set -euo pipefail

REPO="https://github.com/Gabriel-Vallejo/fangames-launcher"
BASE="${XDG_DATA_HOME:-$HOME/.local/share}/fangames-launcher"
APP="$BASE/app"
VENV="$BASE/venv"
BIN="$HOME/.local/bin"

say() { printf '\033[1;31m»\033[0m %s\n' "$*"; }

# 1. paquetes del sistema: Python con GTK y WebKit (la ventana), Pillow (portadas), bsdtar (.rar/.7z),
#    Java (randomizer), FUSE 2 (AppImages de los emuladores), xdelta3 (parches de hacks de NDS) y git
if command -v pacman >/dev/null; then
  pkgs=(python python-gobject webkit2gtk-4.1 python-pillow libarchive fuse2 xdelta3 git)
  command -v java >/dev/null || pkgs+=(jre-openjdk)   # cualquier Java vale: no se pide otro si ya hay uno
  missing=$(pacman -T "${pkgs[@]}" || true)
  [ -n "$missing" ] && { say "Instalo con pacman: $missing"; sudo pacman -S --needed --noconfirm $missing; }
elif command -v apt-get >/dev/null; then
  fuse=libfuse2; apt-cache show libfuse2t64 >/dev/null 2>&1 && fuse=libfuse2t64
  say "Instalo con apt los paquetes que falten"
  sudo apt-get update -qq
  sudo apt-get install -y python3 python3-venv python3-gi gir1.2-webkit2-4.1 python3-pil libarchive-tools \
    default-jre "$fuse" xdelta3 git
elif command -v dnf >/dev/null; then
  say "Instalo con dnf los paquetes que falten"
  sudo dnf install -y python3 python3-gobject webkit2gtk4.1 python3-pillow bsdtar java-latest-openjdk fuse-libs xdelta git
elif command -v zypper >/dev/null; then
  say "Instalo con zypper los paquetes que falten"
  sudo zypper install -y python3 python3-gobject typelib-1_0-WebKit2-4_1 python3-Pillow bsdtar java-21-openjdk \
    libfuse2 xdelta3 git
else
  say "No conozco tu gestor de paquetes: instala a mano Python 3, PyGObject, WebKit2GTK 4.1, Pillow, bsdtar, Java, FUSE 2, xdelta3 y git"
fi

# 2. el launcher (git: así actualizar es un pull)
if [ -d "$APP/.git" ]; then
  say "Actualizo el launcher"
  git -C "$APP" pull --ff-only -q
else
  say "Descargo el launcher en $APP"
  mkdir -p "$BASE"
  git clone -q --depth 1 "$REPO" "$APP"
fi

# 3. pywebview en un entorno propio que ve el PyGObject del sistema
[ -x "$VENV/bin/python" ] || python3 -m venv --system-site-packages "$VENV"
"$VENV/bin/pip" install -q --upgrade -r "$APP/requirements.txt"

# 4. la orden «fangames» y la entrada del menú
mkdir -p "$BIN" "$HOME/.local/share/applications"
cat > "$BIN/fangames" <<LANZADOR
#!/bin/sh
exec "$VENV/bin/python" "$APP/fangames.py" "\$@"
LANZADOR
chmod +x "$BIN/fangames"
cat > "$HOME/.local/share/applications/fangames-launcher.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Fangames
Comment=Fangames y juegos de Pokémon
Exec=$BIN/fangames
Icon=applications-games
Terminal=false
Categories=Game;
DESKTOP

# 5. los motores (mkxp-z, OpenGMK, mGBA, melonDS, Azahar y el randomizer)
say "Bajo los motores que falten"
"$BIN/fangames" motores --bajar || say "Algún motor no se ha podido bajar: reinténtalo en Ajustes › Motores"

case ":$PATH:" in *":$BIN:"*) ;; *) say "Añade $BIN a tu PATH para usar «fangames» desde la terminal" ;; esac
say "Listo. Ábrelo desde el menú (Fangames) o con: fangames"
