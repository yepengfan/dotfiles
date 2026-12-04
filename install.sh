#!/bin/bash
# First entry point for a fresh Mac with only the Apple system tools.
set -euo pipefail

if ! xcode-select -p >/dev/null 2>&1; then
  echo "Approve the Command Line Tools installation. Setup will continue automatically."
  xcode-select --install
  until xcode-select -p >/dev/null 2>&1; do sleep 5; done
fi

checkout="$HOME/.dotfiles"
if [[ ! -e "$checkout" ]]; then
  git clone https://github.com/yepengfan/dotfiles.git "$checkout"
elif [[ "$(git -C "$checkout" remote get-url origin)" != "https://github.com/yepengfan/dotfiles.git" ]]; then
  echo "Existing ~/.dotfiles is not this repository." >&2
  exit 1
fi
exec "$checkout/bootstrap.sh"
