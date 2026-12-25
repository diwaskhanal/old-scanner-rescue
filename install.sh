#!/bin/bash
# Installs what the scanner tool needs. Safe to run more than once.
#   ./install.sh              asks whether you want the app too
#   ./install.sh --app        the app and the Terminal commands
#   ./install.sh --terminal   only the Terminal commands
set -e
cd "$(dirname "$0")"
want="$1"
case "$want" in ""|--app|--terminal) ;; *) echo "Use --app, --terminal, or nothing."; exit 1;; esac
if ! command -v "${SCANIMAGE:-scanimage}" >/dev/null; then
  if ! command -v brew >/dev/null; then
    echo "Please install Homebrew first: https://brew.sh"; exit 1
  fi
  echo "Installing SANE, the free scanner driver..."
  brew install sane-backends
fi
echo "Setting up Python..."
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/pip install --quiet --disable-pip-version-check "pillow>=10"
if [ "$(uname)" = Darwin ] && command -v swiftc >/dev/null; then
  echo "Building the parts that turn photos upright and read the backs..."
  swiftc -O rescue/upright.swift -o rescue/upright
  swiftc -O rescue/readtext.swift -o rescue/readtext
else
  echo "Note: photos will not be turned upright and the backs cannot be read."
  echo "      That needs a Mac with Apple's command line tools: xcode-select --install"
fi
if [ -z "$want" ] && [ -t 0 ] && [ -d ui ]; then
  read -r -p "Do you want the app too, to do everything with the mouse? [Y/n] " answer
  case "$answer" in [nN]*) want=--terminal;; *) want=--app;; esac
fi
launcher="Old Scanner Rescue.command"
if [ "$want" = --app ]; then
  printf '#!/bin/bash\ncd "$(dirname "$0")" && exec ./scan app\n' > "$launcher"
  chmod +x "$launcher"
  echo "Done. Double-click \"$launcher\", or type: ./scan app"
else
  rm -f "$launcher"
  echo "Done. Next: ./scan setup"
  echo "(To add the app later: ./install.sh --app)"
fi
