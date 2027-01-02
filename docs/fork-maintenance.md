# Personal configuration and upstream sync

This fork is the source of truth for the Mac mini and MacBook Pro. `main` is the reviewed, active
configuration. Upstream supplies shared defaults; the selected host supplies
personal settings. Both remain in the same repository and lockfile.

## Where to edit

| Configuration | Source |
| --- | --- |
| Git author | `hosts/yepengfan/identity.nix` |
| Homebrew inventory, upgrade policy, macOS system/input defaults | `hosts/yepengfan/darwin.nix` |
| Git/delta, aliases, keyboard shortcuts, agent links, optional-resource overrides | `hosts/yepengfan/home.nix` |
| Login and interactive shell, Claude settings, agent instructions, Herdr preferences | `hosts/yepengfan/files/` |
| WezTerm font fallback, native title bar, and opaque windows | `hosts/yepengfan/files/.config/wezterm/wezterm.lua` |
| Shared system and Home Manager defaults | `configuration.nix`, `home.nix`, `home/` |
| macOS account outputs and module composition | `flake.nix` |
| Mac mini power, screensaver and Universal Control off, Tailscale daemon, optional key-only SSH | `hosts/yepengfan/headless-mini.nix` |
| MacBook Tailscale menu bar app | `hosts/yepengfan/macbook.nix` |

For the `yepengfan` account, bootstrap and rebuild select
`mac-yepengfan-mini` when macOS reports a Mac mini and `mac-yepengfan` on
the MacBook Pro. Other accounts default to `mac-<username>`. Both scripts
accept a target as their first argument, for example
`./bootstrap.sh mac-yepengfan-mini` or `./rebuild.sh mac-yepengfan-mini`.

## Shared PR publisher

Review [the publisher source](../hosts/yepengfan/files/bin/publish-pr) in the
dotfiles PR and run `/usr/bin/python3 tests/publish-pr.test.py` from that
checkout. The test uses simulated GitHub and a disposable key. After the
owner merges, run these steps on each Mac. Vault approvals are local to a Mac.

```sh
cd ~/.dotfiles
git fetch origin
reviewed="$(mktemp)"
git show origin/main:hosts/yepengfan/files/bin/publish-pr > "$reviewed"
/usr/bin/install -m 0755 "$reviewed" "$HOME/.local/bin/publish-pr"
/usr/bin/cmp "$reviewed" "$HOME/.local/bin/publish-pr"
/usr/local/bin/av bless "$HOME/.local/bin/publish-pr"
# After the approval in Vault:
git switch main
git pull --ff-only origin main
./rebuild.sh
```

Keep this order. `git pull` activates the global agent instructions at once,
because their links point into the checkout. `./rebuild.sh` installs the same
publisher file when the installed one differs, but it cannot approve it, and a
replaced file stays blocked until its new approval. With the publisher first,
agents never follow new instructions with an old publisher.

Review the new snapshot in Automic Vault and approve it once per installed
revision and Mac. Check the canonical path, the existing dedicated GitHub App secret,
the `/bin/dash` interpreter, and the empty capability declaration. Use verified
snapshot execution. If a launcher needs an endorsement, review
`/usr/local/bin/av bless --endorse-launcher "$HOME/.local/bin/publish-pr"` from
that exact launcher and verify its identity in Vault. The snapshot approval is
tied to the installed bytes and path.

From the target repository's worktree, run
`~/.local/bin/publish-pr --check` to verify the configured repository-scoped
App installation before using the new operations. Stop if Vault or App
verification fails. Use the PR number and the original inline comment ID from
its `#discussion_r<ID>` link.

```sh
~/.local/bin/publish-pr edit PR_NUMBER --body "$(cat /absolute/path/to/pr-description.md)"
reply_body="$(cat /absolute/path/to/fix-and-verification.md)"
~/.local/bin/publish-pr reply PR_NUMBER ROOT_COMMENT_ID --body "$reply_body" &&
  ~/.local/bin/publish-pr resolve PR_NUMBER ROOT_COMMENT_ID --body "$reply_body"
```

`edit` replaces the description of a PR authored by the App. An empty body
clears the description. `reply` reuses an identical App reply in the selected
thread. `resolve` verifies that reply before closing the thread and succeeds
on retry when the same thread is already resolved. The two commands print the
reply link. If a reply request has an uncertain outcome, retry with the same
text. When GitHub still shows no matching reply, the command reports the local
receipt and stops. Clear that specific receipt only after checking the thread
on GitHub and confirming that the request did not post a reply.

### Draft until ready

Publishing opens a PR as a draft and requests nobody. New commits return an
open PR to draft and withdraw the request for `yepengfan` before the push. A
run without new commits leaves the state alone.

```sh
~/.local/bin/publish-pr review PR_NUMBER
~/.local/bin/publish-pr ready PR_NUMBER
~/.local/bin/publish-pr draft PR_NUMBER
```

`review` takes the PR out of draft without requesting the owner, because the
shared Claude review skips drafts and starts on `ready_for_review`. `ready`
requests the owner. It refuses, and lists every reason, when:

- a check, status or workflow run on the head commit is running or failed
- no check has reported, or one that the branch rules require is missing
- a check was skipped while the PR is a draft; run `review` first
- the PR left draft less than a minute ago, so new checks may not be listed yet
- a review thread is unresolved

After `review`, `ready` only adds the request, which starts no workflow. On a
PR that is still a draft it also leaves draft, which starts the
`ready_for_review` workflows again. `draft` takes a PR back and withdraws only
the owner's request. All three commands accept only open PRs of the App, can be
repeated, and leave other reviewers alone. `ready` cannot judge findings
outside review threads or whether someone has read the diff.

GitHub requires Contents write, besides Pull requests write, to change the
draft state. `ready` also needs Actions, Checks and Commit statuses read.

When a PR leaves draft again, the shared Claude review covers the commits since
the last one it reviewed. If the head commit was already reviewed, the check
passes without a new comment. So after pushing fixes, run `review` again before
`ready`.

### Publishing workflow changes

After installing and approving the reviewed publisher as shown above, commit
the workflow changes on the target repository's feature branch and run:

```sh
~/.local/bin/publish-pr --workflows --title "Update validation workflow" --body "Summary and verification"
```

The publisher checks outgoing commits for additions, updates, moves and
deletions under `.github/workflows/`. It compares against the live feature
branch tip, or the live default branch tip when publishing a new branch.
Local staged and unstaged changes do not affect this check. Changes reverted
in a later outgoing commit still require the flag. If the push already
succeeded, retry PR publication without `--workflows` once the remote branch
contains those commits. A missing comparison commit requires fetching the
target branches, and an existing feature branch must fast-forward.

The GitHub App installation must already grant **Workflows: Read and write**
for the target repository. GitHub requires this permission alongside Contents
for workflow changes over HTTPS Git. If the App's requested permissions need
to change, the installation owner must approve the new grant separately from
the Vault snapshot. The publisher cannot grant GitHub permissions. See
[Git access and permission changes for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app).

Use the flag only after reviewing the outgoing commit history. The publisher
mints a token scoped to the verified repository with Contents and Workflows
write plus Metadata read. It uses that token for the push, then revokes it
before PR operations. Normal publishing and PR metadata commands keep their
existing scopes. `--check` verifies repository scope and App identity with
the ordinary token scope. GitHub documents the repository and permission
limits for [installation access tokens](https://docs.github.com/en/rest/apps/apps#create-an-installation-access-token-for-an-app).

## Remote Mac mini setup

Keep FileVault enabled for credential-bound protection of data at rest. After
a cold boot, unlock the startup disk before relying on Tailscale, Screen Sharing,
or Orca. Plan for a local unlock or a remote KVM. Apple silicon Macs on macOS 26
or later also support FileVault unlock over SSH with Remote Login enabled and
a supported network connection. Test that path using the mini's LAN address.
[Apple's FileVault deployment guide](https://support.apple.com/en-eg/guide/deployment/dep82064ec40/web)
lists the network requirements.

Running with FileVault off allows the mini to start macOS without a disk
unlock after an unattended restart. On Apple silicon, encryption remains
hardware-bound, and turning FileVault off removes the user's credential
requirement from disk decryption. A stolen mini therefore has weaker
at-rest protection. If using this setup, keep the mini in a physically secured
location and minimize the sensitive data and long-lived credentials stored on
it. [Apple explains how FileVault protects the volume key](https://support.apple.com/guide/security/volume-encryption-with-filevault-sec4c6dc1b6e/1/web/1).

1. On the Mac mini, plug in the HDMI dummy adapter and check that **System
   Settings > General > Sharing** has **Remote Login** and **Screen Sharing**
   enabled for `yepengfan`. Run `./bootstrap.sh` on a fresh Mac or
   `./rebuild.sh` from the canonical checkout on an existing one.
   Bootstrap can require an attended desktop session for App Store and Vault
   setup.
2. On the mini, run `sudo tailscale up`, follow the sign-in link, then get its
   address with `tailscale ip -4`. nix-darwin supplies the Tailscale binary and
   system LaunchDaemon so the mini can join the tailnet before desktop login.
   In the [Tailscale Machines page](https://login.tailscale.com/admin/machines),
   open the mini's menu and choose **Disable key expiry**.
3. On the MacBook Pro, apply its configuration and sign the Tailscale menu bar
   app into the same tailnet. Add this block near the top of `~/.ssh/config`,
   substituting the mini's Tailscale IP or full MagicDNS name.

   ```sshconfig
   Host mini
       HostName <tailscale-ip-or-full-magicdns-name>
       User yepengfan
   ```

   Connect with `ssh mini`. For the desktop, run
   `open "vnc://<tailscale-ip>"` on the MacBook and sign in with the mini's
   macOS account. After a reboot, unlock FileVault if enabled, then check SSH
   and Screen Sharing from the MacBook. The mini's configuration disables
   idle display sleep and the account's automatic screensaver so neither
   starts the screen-lock timer. Manual locking and the configured lock delay
   still apply. On the mini, confirm `pmset -g custom` shows `displaysleep 0`
   and run `defaults -currentHost read com.apple.screensaver idleTime` as
   `yepengfan` to confirm it prints `0`.
4. With Orca running on the mini, run `orca pair --address <tailscale-ip>`
   there and paste its link into **Settings > Remote Orca Servers > Add
   Server** on the MacBook. To start Orca over SSH before a desktop login, run
   the command below in a tmux session on the mini, substituting the same
   address in both places. The server prints a pairing link and stays running
   while the tmux session is alive.

   ```sh
   ORCA_SERVE_RUNTIME=orcad orca serve --bind <tailscale-ip> --pairing-address <tailscale-ip>
   ```

   If you use a custom tailnet access policy, allow the MacBook to reach the
   mini on TCP ports 22 and 5900 and the Orca port shown by the runtime.

### Enable key-only SSH after testing

Keep password login during setup. On the MacBook, create an Ed25519 SSH key
with `ssh-keygen -t ed25519` if needed. Install the public key with
`ssh-copy-id -i ~/.ssh/id_ed25519.pub mini`, adjusting the filename to match
your key. Keep the existing session open and verify key login in another
terminal.

```sh
ssh -o PreferredAuthentications=publickey mini
```

On the mini, set `dotfiles.headless.sshKeyOnly = true;` inside the `config`
block in `hosts/yepengfan/headless-mini.nix` and rebuild. The mini will then
require a public key on new SSH connections. Run `sudo /usr/sbin/sshd -t` on
the mini and repeat the key login test from the MacBook before closing the
original session. To restore password login, remove the setting and rebuild
from the existing session or Screen Sharing.

## Shared configuration

The shared `configuration.nix` and `home.nix` match upstream. Personal modules
use Nix's normal module merging and explicit overrides. The host owns the full
Homebrew formula/cask lists, including tools that also occur in the shared
base, so an upstream removal cannot silently remove a required local tool when
`cleanup = "zap"` runs. Review upstream package-list changes and add wanted
packages to the host inventory explicitly. Other shared defaults, including
Neovim and WezTerm behavior, continue to receive upstream changes.

Homebrew owns all user software, shell plugins and fonts on this host.
The host Home Manager module replaces `home.packages` with environment metadata
only, and generates zsh initialization without Nix program paths. Upstream
aliases and Starship settings still merge; the prompt and shell plugins are
loaded from Homebrew by `.zshrc.local`. Git and LFS remain configured by Home
Manager with their package installation disabled, and delta is resolved on PATH.
The host disables nix-darwin's interactive shell packages, retains system
environment initialization in `/etc/zshenv`, and selects Homebrew zsh as the
login shell after Homebrew activation. Nix's configuration and activation
dependencies remain in the store as infrastructure.

Homebrew itself is pinned by the `nix-homebrew` input in `flake.lock`;
`brew update` refreshes package definitions but cannot upgrade that runtime.
If newer casks require unsupported Homebrew DSL methods, update only this input
with `nix flake lock --update-input nix-homebrew`, build and review the change
through a PR, then apply with `./rebuild.sh` after merging.

Azure Functions Core Tools v4 also causes Homebrew to load the unversioned
formula while inspecting the installed package. The host declares trust for
that additional definition through a tap-level item allowlist in
`homebrew.extraConfig`, alongside the v4 formula's own trust declaration.
Only v4 is installed. Keep this trust in the generated Brewfile: Homebrew Bundle
cleanup replaces the trust store with the Brewfile's declarations, so a manual
`brew trust` alone does not persist across rebuilds.

The host declares `nvm` in Homebrew and lazy-loads its scripts from
`$HOMEBREW_PREFIX/opt/nvm`. Node versions, aliases and global npm packages stay
in `~/.nvm`, outside the Homebrew Cellar, so nvm upgrades preserve them.
On a fresh Mac, run `nvm install --lts` after bootstrap to install Node.
When migrating a manual nvm installation, back up `~/.nvm/nvm.sh` and
`~/.nvm/nvm-exec` outside those paths before opening a new shell and running
`nvm --version`. Homebrew's loader creates links to its managed scripts for
`nvm exec` and tools that source `~/.nvm/nvm.sh` directly.

After selecting a Node version, `av harden node` configures AV's npm launcher;
verify the protected launcher with `PATH="/usr/local/bin:$PATH" av doctor node`.
AV Doctor currently recognizes direct paths and symlinks, but reports the
forwarding script below as `stub_not_first_on_path` even though it executes
the protected launcher. The scoped PATH above checks that launcher itself;
it does not change the interactive shell's npm-only PATH ordering.
Home Manager provides an npm-only launcher directory
at `~/.local/share/av-npm/bin`, whose wrapper executes `/usr/local/bin/npm` by its
canonical path. A direct symlink leaves the alternate script path in AV's
arguments, classifies commands such as `npm ci` as Unknown, and causes Approval
even with Write Access. When the protected launcher
exists, the host prioritizes this directory at startup and after nvm commands.
This preserves the AV entry point while `node` and `npx` continue to resolve
from nvm's selected version, even when older copies exist in `/usr/local/bin`.
The launcher remains bound to the npm target selected during AV hardening;
check its target in AV when changing the protected npm version.

WezTerm loads the shared Lua configuration, adds the host's font fallback,
and restores the native title bar with macOS window controls. This host uses
opaque windows and disables the shared focus dimming; reloads clear stale
opacity and text-dimming overrides from existing windows.
The host keeps its own Claude settings, agent policy and Herdr preferences.
Upstream's Pi resources remain in the repository but are disabled for this host;
the upstream permission-shortcut aliases `cc` and `co` are removed at shell
startup. New upstream aliases can still merge normally.

macOS input defaults in `hosts/yepengfan/darwin.nix` enable Australian English and
built-in Chinese Xiaohe Shuangpin across all macOS outputs, keep the Input
Source menu visible in the menu bar, and hide the input source name text next to
its icon (`com.apple.menuextra.textinput` `ModeNameVisible = false`). Activation
reloads `TextInputMenuAgent` when running so menu bar input defaults apply
immediately; on a fresh Mac, log out and back in if `HIToolbox` caches the prior
session's input list.

Secrets remain optional local inputs at `~/.zsh/secrets.zsh` and
`~/.config/no-mistakes/bitbucket.env`. Generated hooks, sessions, sockets, caches
and downloaded runtimes stay outside the repository. Only Herdr's preferences
file is linked. Do not commit credentials or generated application state.

The host declares Automic Vault and its `gh-cli` formula, which supplies `gh`
and conflicts with the upstream `gh` formula. Bootstrap opens Vault for its
attended CLI installation, runs `av harden gh`, and verifies with `av doctor gh`.
Administrator approval and GitHub credential setup remain interactive on a new
Mac; credentials are not restored from this public repository.

## Configure remotes once

```sh
git remote -v
# origin:   https://github.com/yepengfan/dotfiles.git
# upstream: https://github.com/kunchenguid/dotfiles.git
```

If `upstream` is absent:

```sh
git remote add upstream https://github.com/kunchenguid/dotfiles.git
```

Keep pull requests targeted at this fork after adding `upstream`:

```sh
gh repo set-default yepengfan/dotfiles
```

GitHub CLI can otherwise prefer the parent repository when resolving a fork's
remotes. This setting affects PR targeting, not which commits Git merges.

## Review an upstream update

Start with a clean checkout. Choose a new branch name for each sync:

```sh
cd ~/.dotfiles
git fetch upstream
git switch main
git pull --ff-only origin main
git switch -c sync/upstream-YYYYMMDD
git merge upstream/main
```

Resolve any conflicts while preserving the host modules and the imports in
`flake.nix`. Review shared defaults as well as dependency-lock changes. Keep
merge commits so both upstream history and the fork's reviewed changes remain
visible. Upstream sync and dependency upgrades can be reviewed separately;
`git merge` does not require an unrelated `nix flake update`.

Validate the proposed configuration:

```sh
nix --extra-experimental-features 'nix-command flakes' flake check --no-build
nix --extra-experimental-features 'nix-command flakes' build --no-link \
  .#darwinConfigurations.mac-yepengfan.system \
  .#darwinConfigurations.mac-yepengfan-mini.system
bash tests/headless-mini.test.sh
```

Preview the resulting Homebrew cleanup before applying a changed inventory:

```sh
nix --extra-experimental-features 'nix-command flakes' eval --raw .#darwinConfigurations.mac-yepengfan-mini.config.homebrew.brewfile | HOMEBREW_NO_AUTO_UPDATE=1 brew bundle cleanup --no-mas --file=-
```

Use `mac-yepengfan` in that command when previewing the MacBook cleanup.

Run affected application checks, then commit conflict resolutions if needed,
push the sync branch and open a PR against your own `main`:

```sh
git push -u origin sync/upstream-YYYYMMDD
```

Merge the reviewed PR on GitHub, then apply from the canonical checkout:

```sh
git switch main
git pull --ff-only origin main
./rebuild.sh
```

`rebuild.sh` only applies the canonical `~/.dotfiles` checkout. It never repoints
that path to a review worktree. Installing this refactor requires a rebuild so
existing application links move to the host-specific files. Review worktrees
can be built independently without changing the active checkout.
