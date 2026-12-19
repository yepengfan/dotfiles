#!/usr/bin/env bash
set -euo pipefail

# shellcheck source=tests/lib.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
cd "$ROOT"

screensaver="run /usr/bin/defaults -currentHost write com.apple.screensaver idleTime -int 0"

for target in mac-yepengfan-mini mac-yepengfan; do
  configuration=".#darwinConfigurations.$target"
  system=$(nix build --no-link --print-out-paths "$configuration.system")
  home=$(nix build --no-link --print-out-paths \
    "$configuration.config.home-manager.users.yepengfan.home.activationPackage")
  if [[ "$target" == mac-yepengfan-mini ]]; then
    grep -Eq '/usr/bin/pmset -a (.* )?displaysleep 0( |$)' "$system/activate" ||
      fail "Mac mini activation should turn off display sleep"
    assert_contains "$(<"$home/activate")" "$screensaver" \
      "Mac mini Home Manager activation should disable the ByHost screensaver"
  else
    assert_not_contains "$(<"$system/activate")" "displaysleep" \
      "MacBook activation should leave display sleep alone"
    assert_not_contains "$(<"$home/activate")" "com.apple.screensaver" \
      "MacBook Home Manager activation should leave screensaver preferences alone"
  fi
  pass "$target has the expected display sleep and screensaver activation"
done
