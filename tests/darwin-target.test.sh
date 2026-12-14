#!/usr/bin/env bash
set -euo pipefail

# shellcheck source=tests/lib.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

test_root=$(mktemp -d "${TMPDIR:-/tmp}/darwin-target.XXXXXX")
trap 'rm -rf "$test_root"' EXIT
export HOME="$test_root/home"
export PATH="$test_root/bin:$PATH"
mkdir -p "$HOME/.dotfiles/scripts" "$test_root/bin"
cp "$ROOT"/{bootstrap,rebuild}.sh "$HOME/.dotfiles/"
cp "$ROOT/scripts/darwin-target.sh" "$HOME/.dotfiles/scripts/"

cat > "$test_root/bin/id" <<'SH'
#!/usr/bin/env bash
printf '%s\n' "$TEST_USER"
SH
cat > "$test_root/bin/system_profiler" <<'SH'
#!/usr/bin/env bash
[[ -n "$TEST_MODEL" ]] || exit 1
printf 'Hardware:\n\n    Hardware Overview:\n\n      Model Name: %s\n      Model Identifier: Mac17,16\n' "$TEST_MODEL"
SH
cat > "$test_root/bin/nix" <<'SH'
#!/usr/bin/env bash
printf 'nix %s\n' "$*" >&2
SH
cat > "$test_root/bin/sudo" <<'SH'
#!/usr/bin/env bash
printf 'sudo %s\n' "$*"
# Stop bootstrap before its attended Vault setup.
exit 42
SH
chmod +x "$test_root/bin/"*

check_target() {
  local user=$1 model=$2 target=$3 output result
  shift 3

  result=0
  output=$(TEST_USER="$user" TEST_MODEL="$model" "$HOME/.dotfiles/rebuild.sh" "$@" 2>&1) || result=$?
  [[ $result == 42 ]] || fail "rebuild did not reach sudo: $output"
  assert_contains "$output" "sudo darwin-rebuild switch --flake $(cd "$HOME/.dotfiles" && pwd -P)#$target" \
    "rebuild should use $target"

  result=0
  output=$(TEST_USER="$user" TEST_MODEL="$model" "$HOME/.dotfiles/bootstrap.sh" "$@" 2>&1) || result=$?
  [[ $result == 42 ]] || fail "bootstrap did not reach sudo: $output"
  assert_contains "$output" "#darwinConfigurations.$target.config.homebrew.masApps" \
    "bootstrap should inspect the apps for $target"
  assert_contains "$output" "switch --flake $HOME/.dotfiles#$target" \
    "bootstrap should switch to $target"
  pass "${user} on ${model:-unknown model} selects $target"
}

check_target yepengfan "Mac mini" mac-yepengfan-mini
check_target yepengfan "MacBook Pro" mac-yepengfan
check_target other-user "Mac mini" mac-other-user
check_target yepengfan "" mac-yepengfan-mini mac-yepengfan-mini

for script in rebuild bootstrap; do
  result=0
  output=$(TEST_USER=yepengfan TEST_MODEL="" "$HOME/.dotfiles/$script.sh" 2>&1) || result=$?
  [[ $result == 1 ]] || fail "$script should stop if model detection fails"
  assert_contains "$output" "Pass an explicit flake target" "$script should explain the override"
done
pass "model detection failures require an explicit target"
