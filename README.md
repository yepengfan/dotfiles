# dotfiles

This fork selects the `hosts/yepengfan/` configuration. See
[personal configuration and upstream sync](docs/fork-maintenance.md) for this
Mac's settings, configuration ownership and review workflow.

<p align="center">
  <a href="https://discord.gg/Wsy2NpnZDu"
    ><img
      alt="Discord"
      src="https://img.shields.io/discord/1439901831038763092?style=flat-square&label=discord"
  /></a>
</p>

Watch the walkthrough: https://youtu.be/5N-okeDdIuI

My personal Mac setup, managed with nix-darwin and home-manager.
One repo, one command, and a fresh Mac ends up configured the same way every time.

## Contributing / Using This Repo

These are my personal dotfiles, shared publicly so people can read them, learn from them, and fork them freely.
Feature requests and pull requests are not accepted here, and PRs are auto-closed.
If you find a bug, please open a GitHub Issue using the bug report template.

## What you get

Running the switch builds:

- System settings (dark mode, key repeat, dock, Finder, trackpad)
- Homebrew Bundle apps (casks, CLI tools, and Mac App Store apps)
- Nix user packages (ripgrep, fd, fzf, jq, lazygit, Neovim, Hack Nerd Font)
- Shell (zsh, aliases, starship prompt)
- Editor (Neovim config with the rose-pine moon theme)
- Terminal (WezTerm config with the rose-pine moon theme and dimmed unfocused windows)
- Agent configs (Claude, Codex, opencode all share one AGENTS.md)
- Optional Pi theme and local extensions, generic UI settings and model overrides, plus two deliberately pinned third-party Pi packages

## Prerequisites

- Apple Silicon Mac, by default.
- Intel Mac: change one line.
  In `configuration.nix`, set `nixpkgs.hostPlatform = "x86_64-darwin";` (the comment right there tells you the same thing).

## Fresh-machine setup

On a fresh Apple Silicon Mac, run this in Terminal:

```sh
git clone https://github.com/yepengfan/dotfiles.git ~/.dotfiles && ~/.dotfiles/bootstrap.sh
```

If macOS prompts to install Command Line Tools, finish installation and rerun
the command. If the repository is already cloned, resume with
`cd ~/.dotfiles && ./bootstrap.sh`. Bootstrap installs Determinate Nix, selects
the host configuration for the current account and Mac model, activates it, and sets up
the Automic Vault CLI. Complete any macOS authorization dialogs. If the App
Store opens, sign in and quit it to continue. If Vault opens for CLI setup,
finish the installation in its window. Bootstrap resumes automatically.

Review the Homebrew cleanup warning below before applying this to an existing
machine. After setup, use `./rebuild.sh` for later changes. For Tailscale,
SSH, Screen Sharing, and Orca setup, see [Remote Mac mini setup](docs/fork-maintenance.md#remote-mac-mini-setup).

### Validate without applying

Once Nix is installed (`bootstrap.sh` step 1 handles that), you can check that the config builds without touching your system - handy when you have edited something:

```sh
nix flake check --no-build
nix build .#darwinConfigurations.mac-yepengfan.system --dry-run
```

Use `mac-yepengfan-mini` in the build command for the headless Mac mini.

## Daily use

Edit the config files in place, then apply:

```sh
./rebuild.sh
```

That's it.
No separate build-and-copy step.

On this host, Homebrew installs user software, fonts, zsh and its plugins.
Nix and Home Manager manage macOS settings and configuration files, without
installing duplicate user tools. Declare software in `hosts/yepengfan/darwin.nix`;
use `brew upgrade` to update it deliberately. Rebuilding does not upgrade
existing Homebrew packages. Node versions remain managed by nvm.

After applying the configuration, new login sessions use
`/opt/homebrew/bin/zsh`. macOS's `/bin/zsh` remains available as a fallback.

### Finder iPhone backups on the Synology

For the `yepengfan` account, rebuild sets Finder's
`~/Library/Application Support/MobileSync/Backup` path to
`/Volumes/Volume1/iPhoneBackup`. In Finder, connect to
`smb://yepeng-ds1522._smb._tcp.local/Volume1` and confirm it mounts at
`/Volumes/Volume1`. The rebuild creates the destination on that share if needed.

For the first setup, wait for any backup or sync to finish and disconnect the
iPhone from Finder, including over Wi-Fi. If `MobileSync` already contains a
`Backup` folder, use Finder to rename it to an unused name such as
`Backup-local` in the same folder. Existing backups remain in that folder.
Then run `cd ~/.dotfiles && ./rebuild.sh` from a terminal with Full Disk Access.

Keep the share mounted while using Finder for backups. If it disconnects,
the installed link stays in place and the backup destination is unavailable
until you reconnect the share at the same path.

For another Mac, import the [Home Manager module](modules/finder-iphone-backup.nix)
and set `services.finderIPhoneBackup` in that Mac's configuration. The
[host settings](hosts/yepengfan/iphone-backup.nix) show how to set the SMB source,
mount point and destination directory for a specific account. Use
`/sbin/mount -t smbfs` to find the source and mount point.

## Make it yours

This repo is mine.
If you clone it, review these before you run `bootstrap.sh`:

- **macOS account and model**. Bootstrap and rebuild select
  `mac-yepengfan-mini` on the Mac mini and `mac-yepengfan` on the MacBook
  when run as `yepengfan`. Pass an output name as the first argument to
  override detection. For another account, add a `mac-<username>` output in
  `flake.nix` using `mkMac`. The `mac` output is an alias for `mac-yepengfan`.
- **CPU architecture**, `hostPlatform` in `configuration.nix` (see Prerequisites above).

**Git identity:** the shared Home Manager module leaves this unset. This fork's
host declares the author name/email in `hosts/yepengfan/identity.nix`.

**Homebrew cleanup warning:** the shared `configuration.nix` enables
`homebrew.onActivation.cleanup = "zap"`. The host declares its Homebrew inventory
in [`hosts/yepengfan/darwin.nix`](hosts/yepengfan/darwin.nix) using `brews`, `casks`, and
`masApps`.
The `brews` and `casks` lists use `lib.mkForce` and replace the shared lists in
`configuration.nix`.
System activation excludes Mac App Store apps from cleanup.

Before running `bootstrap.sh` or `rebuild.sh`, add every formula and cask you
want to keep to **`hosts/yepengfan/darwin.nix`**. Adding it only to the shared
`configuration.nix` will not retain it: the next switch can uninstall anything
absent from the host inventory. Review the cleanup preview described in the
[fork maintenance guide](docs/fork-maintenance.md) before applying inventory changes.

**About `herdr`:** it is declared in the host's `brews` list in
`hosts/yepengfan/darwin.nix`. If you do not use it, remove it from that host list.

**Heads-up:**

- This fork installs the host's `hosts/yepengfan/files/AGENTS.md` for Claude, Codex, opencode and Cursor. Review that policy when using this fork.
- The base `cc` and `co` shell aliases are disabled by this host. In the upstream base they are shortcuts for: `claude --dangerously-skip-permissions` and `codex --full-auto`.

## Repo tour

- `flake.nix` - the entry point.
  Wires up nixpkgs, nix-darwin, Home Manager, and nix-homebrew for both Macs.
- `configuration.nix` - shared system defaults from upstream.
- `hosts/yepengfan/darwin.nix` - this Mac's Homebrew inventory and system overrides.
- `home.nix` - user-level config: shell, packages, prompt, and the symlinks described below.
- `rebuild.sh` - re-applies the config after the first switch.
  Run this every time you make a change.
- `home/` - the actual config files that get symlinked into place; the sections below explain the shared symlink model and Pi's narrower selective setup.

## How the symlinks work

The files under `home/` are the real files - editing them here is editing your live config, no rebuild needed to see the change in your editor.
`home.nix` uses `mkOutOfStoreSymlink` to point paths like `~/.config/nvim` straight at `home/.config/nvim` in this repo, so the two never drift out of sync.
You only run `./rebuild.sh` when you change something that isn't just a symlinked file, like a package list or a system default.

## Pi

The selected host installs the [Pi CLI](https://formulae.brew.sh/formula/pi-coding-agent)
through Homebrew.

[Pi Launcher](https://github.com/kunchenguid/homebrew-tap) is optional. Install it separately with Homebrew.

```sh
brew install --cask kunchenguid/tap/pi-launcher
```

### Optional Home Manager configuration

The selected host disables the Pi links from the shared Home Manager configuration. When enabled, those links expose `~/.pi/agent/themes`, `~/.pi/agent/extensions`, `~/.pi/agent/models.json`, and `~/.pi/agent/settings.json`. The local extension directory is for public, repository-authored extensions only - third-party package code never belongs there. Run `/reload` after editing a linked extension or other Pi resource. The terminal-title extension shows a spinner while Pi is working, then a completion mark with the session name or current directory. The `rose-pine-moon` theme was authored clean-room from the public [Rosé Pine Moon palette](https://rosepinetheme.com/palette) and Pi's [public theme schema](https://raw.githubusercontent.com/earendil-works/pi/main/packages/coding-agent/src/modes/interactive/theme/theme-schema.json), not from a private or live theme file.

### Pi Calm

`home/.pi/agent/extensions/calm` is a standalone local Pi extension. Pi auto-loads Calm when the shared Home Manager extensions link is enabled. `/calm` toggles a conversation-only presentation mode and is off by default. Its choice is stored locally in `~/.pi/agent/calm` (or the directory selected by `PI_CODING_AGENT_DIR`), not in this repository or Home Manager. Adapted from Firstmate under the bundled MIT license, Calm imports no Firstmate modules and has no Firstmate runtime dependency.

When enabled, Calm hides collapsed thinking and the call/result shells for Pi's seven built-in tools (`read`, `bash`, `edit`, `write`, `grep`, `find`, and `ls`) without leaving blank transcript rows. During an active run it replaces Pi's working row with a two-line animated blue-water, yellow-boat widget. `/calm` restores Pi's stock rendering and preserves the existing Ctrl+O tool-expansion choice.

Calm never changes prompts, tool execution, model context, session data, or ordering. `/share` and `/export` use the complete stock transcript. Generic custom tools, images, and unsupported Pi transcript classes deliberately remain visible because Pi has no safe general-purpose transcript filter. If a future Pi release no longer exports the exact collapsed-thinking rendering seam, Calm logs one diagnostic and leaves only that adapter disabled; all other behavior remains available.

Run `bash tests/pi-calm.test.sh` to test Calm. The script looks for the Pi package in the global npm directory and then in the Homebrew formula. Set `PI_CALM_TEST_PACKAGE_DIR` to use a specific package directory. The interactive smoke test also requires `tmux` and Pi 0.82.0 on `PATH`. To run it with an isolated Pi 0.82.0 install, use a Node.js version supported by Pi and run:

```sh
npm exec --ignore-scripts --package=@earendil-works/pi-coding-agent@0.82.0 -- bash -c '
  pi_bin=$(command -v pi)
  PI_CALM_TEST_PACKAGE_DIR="$(dirname "$(dirname "$pi_bin")")/@earendil-works/pi-coding-agent" \
    bash tests/pi-calm.test.sh
'
```

### Optional Pi packages and runtime state

When linked, the shared `settings.json` declares two third-party sources:

- `npm:pi-web-access@0.14.0` - the exact public npm release for web access.
- `npm:@ryan_nookpi/pi-extension-codex-fast-mode@0.2.6` - the exact public npm release from `ryan_nookpi`.

The versions are immutable pins, so Pi does not move them during package updates. Deliberate updates require a new source and security audit, followed by an explicit pin change in `home/.pi/agent/settings.json`. On Pi 0.82.0, global settings declarations install missing pinned packages automatically at startup. No one-time install command is required. Pi keeps the downloaded npm package trees in its own unmanaged `~/.pi/agent/npm` runtime directory, outside Home Manager and Git tracking.

Both packages execute with your full user permissions and must be trusted like any other executable code.

Pi manages its own authentication, sessions, trust decisions, caches, and installed package trees under `~/.pi/agent`. The model overrides leave credentials, endpoints, and default model selection to your local Pi configuration. They take effect after you authenticate Pi.

## Notes

The first time you launch `nvim`, it bootstraps [lazy.nvim](https://github.com/folke/lazy.nvim) by cloning plugins from GitHub.
That needs network access once; after that it's offline.
Neovim and WezTerm both use the rose-pine moon theme.
Neovim keeps italics off and uses a transparent background on macOS, Windows, and WSL so it matches the terminal setup.

## License

This repo is licensed under MIT No Attribution.
See `LICENSE`.
