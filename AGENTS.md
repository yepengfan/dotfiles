# Project notes for agents

Deliberate decisions in this repo - do NOT silently revert them:

- Changes to `main` must go through a PR. The user reviews and manually merges; agents must never merge PRs or bypass the ruleset.
- This repo must restore the host on a fresh Mac through `bootstrap.sh`; declare required packages and setup steps rather than relying on existing machine state.

- Keep personal settings under `hosts/yepengfan/`; shared `configuration.nix`, `home.nix` and `home/` follow upstream. See `docs/fork-maintenance.md` for the sync workflow.
- Install user software, shell plugins and fonts through Homebrew. The Mac mini's boot-time Tailscale daemon is system infrastructure managed by nix-darwin. Preserve the configuration-only Home Manager overrides in `hosts/yepengfan/home.nix`.

- `homebrew.onActivation.cleanup = "zap"` in `configuration.nix` is intentional. It forces the good habit of declaring every Homebrew package in the Nix config instead of installing things ad-hoc, which keeps the machine reproducible. Do not soften it to `uninstall` or `none`. Users are warned about its effect in README.md; this note is for anyone tempted to change the setting itself.
- Never commit `.no-mistakes/` validation evidence to this public repo. `.no-mistakes/` is gitignored; if a validation pipeline stages evidence into a branch, drop it before merging.

## Maintaining this file

Keep this file for knowledge useful to almost every future agent session in this project.
Do not repeat what the codebase already shows; point to the authoritative file or command instead.
Prefer rewriting or pruning existing entries over appending new ones.
When updating this file, preserve this bar for all agents and keep entries concise.
