#!/usr/bin/env bash
# ======================================================================
#   📬 OpenInbox TempMail — Auto Installer
#   Detects: Termux (Android) / Linux / macOS / Git-Bash (Windows)
#   Usage:   bash setup.sh              → install
#            bash setup.sh --uninstall  → remove everything
#   You pick your OWN launch command during install — change it anytime
#   from inside the app (menu option 7) or by re-running this script.
# ======================================================================
set -e

if [ -t 1 ]; then
  R='\033[91m'; G='\033[38;2;74;222;128m'; Y='\033[93m'; C='\033[38;2;34;211;238m'
  B='\033[1m'; D='\033[2m'; N='\033[0m'
else
  R=''; G=''; Y=''; C=''; B=''; D=''; N=''
fi

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/.openinbox"
CONFIG_FILE="$APP_DIR/config.json"
SESSION_GLOB="$APP_DIR/session-*.json"

echo -e "${G}${B}"
echo "  ╭────────────────────────────────────────────╮"
echo "  │      📬  OPENINBOX TEMPMAIL — INSTALLER     │"
echo "  ╰────────────────────────────────────────────╯"
echo -e "${N}"

# ---------- platform detection ----------
detect_platform() {
  if [ -n "$PREFIX" ] && echo "$PREFIX" | grep -q "com.termux"; then
    echo "termux"
  elif [ "$(uname -s 2>/dev/null)" = "Darwin" ]; then
    echo "macos"
  elif echo "${OSTYPE:-}" | grep -qiE "msys|cygwin"; then
    echo "windows"
  else
    echo "linux"
  fi
}
PLATFORM=$(detect_platform)
echo -e "${C}  📱 Platform : ${B}$PLATFORM${N}"

case "$PLATFORM" in
  termux)  BIN_DIR="$PREFIX/bin" ;;
  windows) BIN_DIR="$HOME/bin" ;;
  *)       BIN_DIR="$HOME/.local/bin" ;;
esac
mkdir -p "$BIN_DIR" "$APP_DIR"

# ---------- uninstall ----------
if [ "${1:-}" = "--uninstall" ]; then
  echo -e "${Y}  🗑️  Uninstalling…${N}"
  if [ -f "$CONFIG_FILE" ]; then
    OLD=$(grep -oP '"command"\s*:\s*"\K[^"]+' "$CONFIG_FILE" 2>/dev/null || echo "openinbox")
    rm -f "$BIN_DIR/$OLD"
  fi
  rm -f "$BIN_DIR/openinbox"
  rm -rf "$APP_DIR"
  echo -e "${G}  ✅ Uninstalled. You may delete the repo folder manually.${N}"
  exit 0
fi

# ---------- ensure python ----------
echo -e "${C}  🔍 Checking Python…${N}"
PY_OK=""
if command -v python3 >/dev/null 2>&1; then PY_OK="python3";
elif command -v python  >/dev/null 2>&1; then PY_OK="python"; fi

if [ -z "$PY_OK" ]; then
  echo -e "${Y}  ⚠️  Python not found — installing…${N}"
  case "$PLATFORM" in
    termux)  pkg install python -y ;;
    macos)
      if command -v brew >/dev/null 2>&1; then brew install python
      else echo -e "${R}  ❌ Homebrew missing. Get Python: https://www.python.org/downloads/${N}"; exit 1; fi ;;
    linux)
      if   command -v apt-get >/dev/null 2>&1; then sudo apt-get update -y && sudo apt-get install python3 -y
      elif command -v dnf     >/dev/null 2>&1; then sudo dnf install python3 -y
      elif command -v pacman  >/dev/null 2>&1; then sudo pacman -S --noconfirm python
      elif command -v zypper  >/dev/null 2>&1; then sudo zypper install -y python3
      else echo -e "${R}  ❌ No package manager found. Install Python3 manually.${N}"; exit 1; fi ;;
    windows)
      echo -e "${R}  ❌ Python not found. Install from https://www.python.org/downloads/ (tick 'Add to PATH').${N}"; exit 1 ;;
  esac
  if command -v python3 >/dev/null 2>&1; then PY_OK="python3"; else PY_OK="python"; fi
fi
PY_VER=$($PY_OK -c "import sys;print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null || echo "?")
echo -e "${G}  ✅ Python $PY_VER ($PY_OK)${N}"

if [ "$PLATFORM" = "termux" ] && ! command -v termux-clipboard-set >/dev/null 2>&1; then
  echo -e "${D}  💡 Tip: OTP copy → pkg install termux-api (optional)${N}"
fi

# ---------- install app ----------
echo -e "${C}  📦 Installing…${N}"
cp "$SRC_DIR/openinbox.py" "$APP_DIR/openinbox.py"
chmod +x "$APP_DIR/openinbox.py"

# ---------- ⌨ launch command (user picks it — changeable) ----------
OLD_CMD=$(grep -oP '"command"\s*:\s*"\K[^"]+' "$CONFIG_FILE" 2>/dev/null || echo "openinbox")
echo ""
echo -e "  ⌨️  ${B}Which command should launch the app?${N}"
echo -e "     ${D}Pick anything you like — e.g. openinbox, oi, mail, tmp${N}"
if [ "$OLD_CMD" != "openinbox" ]; then
  echo -e "     ${D}(current: $OLD_CMD — press Enter to keep it)${N}"
fi

CHOICE=""
if (exec 3<>/dev/tty) 2>/dev/null; then          # real keyboard (safe even with curl|bash)
  printf "  👉 Command name [default: %s]: " "$OLD_CMD" > /dev/tty
  read -r CHOICE <&3 || CHOICE=""
  exec 3<&- 3>&-
else                                             # piped / non-interactive
  read -r CHOICE || CHOICE=""
fi
CHOICE=$(echo "$CHOICE" | tr ' ' '-')
[ -z "$CHOICE" ] && CHOICE="$OLD_CMD"

if ! echo "$CHOICE" | grep -qE '^[a-zA-Z][a-zA-Z0-9-]{0,20}$'; then
  echo -e "${Y}  ⚠️  '$CHOICE' is invalid (letters/digits/dash, max 21). Using default: openinbox${N}"
  CHOICE="openinbox"
fi
if [ "$CHOICE" != "$OLD_CMD" ]; then
  rm -f "$BIN_DIR/$OLD_CMD"                       # replace old wrapper
fi

cat > "$BIN_DIR/$CHOICE" << EOF
#!/usr/bin/env bash
# OpenInbox TempMail launcher
SCRIPT="\$HOME/.openinbox/openinbox.py"
if command -v python3 >/dev/null 2>&1; then
  exec python3 "\$SCRIPT" "\$@"
else
  exec python "\$SCRIPT" "\$@"
fi
EOF
chmod +x "$BIN_DIR/$CHOICE"

# save config (python does safe JSON)
BIN_DIR="$BIN_DIR" CMD="$CHOICE" $PY_OK - << 'PYEOF'
import json, os
cfg_path = os.path.expanduser("~/.openinbox/config.json")
cfg = {}
if os.path.exists(cfg_path):
    try:
        cfg = json.load(open(cfg_path))
    except Exception:
        pass
cfg["command"] = os.environ["CMD"]
cfg["bin_dir"] = os.environ["BIN_DIR"]
cfg["script"]  = os.path.expanduser("~/.openinbox/openinbox.py")
cfg.setdefault("engine", "mailtm")
os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
json.dump(cfg, open(cfg_path, "w"), indent=2)
PYEOF
echo -e "${G}  ✅ Launch command: ${B}$CHOICE${N} ${D}(change anytime — app menu option 7)${N}"

# ---------- PATH fix ----------
path_has() { echo ":$PATH:" | grep -q ":$1:"; }
if ! path_has "$BIN_DIR"; then
  LINE="export PATH=\"$BIN_DIR:\$PATH\""
  for RC in "$HOME/.bashrc" "$HOME/.zshrc" "$HOME/.profile"; do
    [ -f "$RC" ] || continue
    grep -qF "$BIN_DIR" "$RC" 2>/dev/null || echo "$LINE" >> "$RC"
  done
  export PATH="$BIN_DIR:$PATH"
  echo -e "${Y}  🔧 PATH updated — open a new terminal or run: ${B}source ~/.bashrc${N}"
fi

# ---------- verify ----------
echo -e "${C}  🧪 Verifying…${N}"
if "$BIN_DIR/$CHOICE" --help >/dev/null 2>&1; then
  echo -e "${G}  ✅ All good!${N}"
else
  echo -e "${R}  ⚠️  Verify failed — try: $BIN_DIR/$CHOICE --help${N}"
fi

echo ""
echo -e "${G}${B}  ╭────────────────────────────────────────────╮${N}"
echo -e "${G}${B}  │        🎉  SETUP COMPLETE!                 │${N}"
echo -e "${G}${B}  ╰────────────────────────────────────────────╯${N}"
echo ""
echo -e "  ${B}From now on, anywhere, just type:${N}"
echo ""
echo -e "     ${C}${B}$CHOICE${N}          ${D}→ interactive menu${N}"
echo ""
echo -e "  ${D}Agents / scripts:${N}"
echo -e "  ${D}  $CHOICE --new        → prints the address only${N}"
echo -e "  ${D}  $CHOICE --otp        → prints the OTP code only${N}"
echo -e "  ${D}  $CHOICE --help       → everything${N}"
echo ""
echo -e "  ${Y}⭐ Star it on GitHub if it saved you from spam!${N}"
echo ""
