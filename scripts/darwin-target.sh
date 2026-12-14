#!/usr/bin/env bash

darwin_target() {
  if [[ -n ${1:-} ]]; then
    printf '%s\n' "$1"
    return
  fi

  local user model
  user="$(id -un)" || return
  if [[ "$user" == yepengfan ]]; then
    if ! model=$(LC_ALL=C system_profiler SPHardwareDataType |
      awk -F ': ' '/^[[:space:]]*Model Name: / { print $2 }') || [[ -z "$model" ]]; then
      echo "Could not detect the Mac model. Pass an explicit flake target." >&2
      return 1
    fi
    if [[ "$model" == "Mac mini" ]]; then
      printf '%s\n' mac-yepengfan-mini
      return
    fi
  fi
  printf 'mac-%s\n' "$user"
}
