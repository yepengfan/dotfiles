{ config, lib, ... }:

let
  identity = import ./identity.nix;
  dotfiles = "${config.home.homeDirectory}/.dotfiles";
  link = rel: {
    source = lib.mkForce (config.lib.file.mkOutOfStoreSymlink "${dotfiles}/hosts/yepengfan/${rel}");
    force = true;
  };
in
{
  imports = [ ./iphone-backup.nix ];

  # Homebrew owns software; retain only Home Manager's environment metadata.
  home.packages = lib.mkForce [ config.home.sessionVariablesPackage ];
  fonts.fontconfig.enable = lib.mkForce false;
  programs.man.enable = false;

  programs.zsh = {
    # Generate configuration without Nix package paths or plugin loaders.
    autosuggestion.enable = lib.mkForce false;
    syntaxHighlighting.enable = lib.mkForce false;
    initContent = lib.mkForce ''
      typeset -U path cdpath fpath manpath
      [[ -f "$HOME/.zshrc.local" ]] && source "$HOME/.zshrc.local"

      ${lib.concatStringsSep "\n" (lib.mapAttrsToList
        (name: value: "alias -- ${lib.escapeShellArg name}=${lib.escapeShellArg value}")
        (builtins.removeAttrs config.programs.zsh.shellAliases [ "cc" "co" ]))}
      unalias cc co 2>/dev/null || true
    '';
    shellAliases = {
      cat = "bat";
      ls = "eza";
      ll = "eza -la --icons --git";
      la = "eza -a --icons";
      lt = "eza --tree --icons --level=2";
      lg = "lazygit";
      v = "nvim";
      vim = "nvim";
      reload = "source ~/.zshrc";
    };
  };

  programs.git = {
    enable = true;
    package = null;
    signing.signer = "gpg";
    lfs = {
      enable = true;
      package = null;
    };
    settings = {
      user = identity.git;
      init.defaultBranch = "main";
      merge.conflictstyle = "diff3";
      diff.colorMoved = "default";
      credential.helper = "osxkeychain";
      pager = {
        diff = "delta";
        log = "delta";
        show = "delta";
        blame = "delta";
      };
      interactive.diffFilter = "delta --color-only";
      delta = {
        navigate = true;
        side-by-side = true;
        line-numbers = true;
      };
    };
  };
  # Keep upstream prompt settings; initialize the Homebrew binary in .zshrc.local.
  programs.starship.enableZshIntegration = false;

  # Merge individual shortcuts so other keyboard shortcuts survive activation.
  home.activation.configureKeyboardShortcuts = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    shortcut() {
      local id="$1" enabled="$2" character="$3" keycode="$4" modifiers="$5"
      run /usr/bin/defaults write com.apple.symbolichotkeys AppleSymbolicHotKeys -dict-add "$id" \
        "<dict><key>enabled</key><$enabled/><key>value</key><dict><key>type</key><string>standard</string><key>parameters</key><array><integer>$character</integer><integer>$keycode</integer><integer>$modifiers</integer></array></dict></dict>"
    }
    shortcut 60 true 32 49 1048576 # Command-Space selects the previous input source.
    shortcut 61 true 32 49 786432  # Control-Option-Space selects the next source in Input menu.
    shortcut 64 true 32 49 262144  # Control-Space opens Spotlight.
    # Leave screenshot shortcuts available for Xnip.
    shortcut 28 false 51 20 1179648  # Full screen to file
    shortcut 29 false 51 20 1441792  # Full screen to clipboard
    shortcut 30 false 52 21 1179648  # Selection to file
    shortcut 31 false 52 21 1441792  # Selection to clipboard
    shortcut 184 false 53 23 1179648 # Screenshot toolbar
    # Apply symbolic hotkeys to the active login session after writing preferences.
    if /bin/launchctl print "gui/$(/usr/bin/id -u)" >/dev/null 2>&1; then
      run /System/Library/PrivateFrameworks/SystemAdministration.framework/Resources/activateSettings -u
    fi
  '';

  # Vault reviews a regular file at a stable canonical path.
  home.activation.installPrPublisher = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    run /bin/mkdir -p "$HOME/.local/bin"
    if ! /usr/bin/cmp -s ${./files/bin/publish-pr} "$HOME/.local/bin/publish-pr"; then
      run /usr/bin/install -m 0755 ${./files/bin/publish-pr} "$HOME/.local/bin/publish-pr"
    fi
  '';

  home.file = {
    # Expose only the protected npm launcher ahead of nvm's selected version.
    ".local/share/av-npm/bin/npm" = {
      # Invoke AV's canonical script path so its command classifier sees npm's
      # arguments rather than the symlink path as the operation.
      text = ''
        #!/bin/sh
        exec /usr/local/bin/npm "$@"
      '';
      executable = true;
      force = true;
    };
    ".zshrc.local" = link "files/.zshrc.local";
    ".zprofile" = link "files/.zprofile";
    ".config/wezterm" = link "files/.config/wezterm";
    ".claude/settings.json" = link "files/.claude/settings.json";
    ".cursor/rules/lavish-human-review.mdc" = link "files/.cursor/rules/lavish-human-review.mdc";

    # Link only preferences, leaving Herdr's sockets and sessions outside Git.
    ".config/herdr".enable = lib.mkForce false;
    ".config/herdr/config.toml" = link "files/.config/herdr/config.toml";

    ".config/nvim".force = true;
    ".claude/CLAUDE.md" = link "files/AGENTS.md";
    ".pi/agent/AGENTS.md" = link "files/AGENTS.md";
    ".gemini/GEMINI.md" = link "files/AGENTS.md";
    ".codex/AGENTS.md" = link "files/AGENTS.md";
    ".config/opencode/AGENTS.md" = link "files/AGENTS.md";
    ".cursor/rules/global-agents.mdc" = {
      force = true;
      text = ''
        ---
        description: Global agent instructions (shared with Claude/Codex/opencode)
        alwaysApply: true
        ---

      '' + builtins.readFile ./files/AGENTS.md;
    };

    # The upstream Pi resources remain available, but are not enabled here.
    ".pi/agent/themes".enable = lib.mkForce false;
    ".pi/agent/extensions".enable = lib.mkForce false;
    ".pi/agent/models.json".enable = lib.mkForce false;
    ".pi/agent/settings.json".enable = lib.mkForce false;
  };
}
