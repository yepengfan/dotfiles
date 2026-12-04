{ config, lib, pkgs, ... }:

let
  inherit (import ./identity.nix) githubUser macUser;
  inherit (config.homebrew) prefix user;
  brewfile = pkgs.writeText "Brewfile" config.homebrew.brewfile;
in
{
  system.defaults.finder.ShowPathbar = true;
  system.defaults.trackpad.TrackpadThreeFingerDrag = true;
  system.keyboard = {
    enableKeyMapping = true;
    # Caps Lock to right Control, matching the host's existing modifier setting.
    userKeyMapping = [{
      HIDKeyboardModifierMappingSrc = 30064771129;
      HIDKeyboardModifierMappingDst = 30064771300;
    }];
  };

  home-manager.backupFileExtension = "hm-bak";

  # Homebrew supplies interactive shells; Nix still generates system settings.
  programs.zsh.enable = false;
  programs.bash.enable = false;
  documentation.info.enable = false;
  environment.shells = [ "/opt/homebrew/bin/zsh" ];
  # Disabling nix-darwin's zsh module also disables its installer-file allowlist.
  environment.etc."zshenv".knownSha256Hashes = [
    "d07015be6875f134976fce84c6c7a77b512079c1c5f9594dfa65c70b7968b65f" # Original SSH setup
    "4e8f7cb9b699511f4ba5f9d5f8de1c9f5efb5c607de88faf5f58b8b9cb38edbf" # Determinate 3.24.4 SSH setup
  ];
  environment.etc."zshenv".text = ''
    if [[ -o rcs ]]; then
      if [[ -z "''${__NIX_DARWIN_SET_ENVIRONMENT_DONE-}" ]]; then
        . ${config.system.build.setEnvironment}
      fi
      [[ -r /etc/zshenv.local ]] && source /etc/zshenv.local
    fi
  '';
  # Run after Homebrew installation, including on the first bootstrap.
  system.activationScripts.postActivation.text = lib.mkAfter ''
    if [[ ! -x /opt/homebrew/bin/zsh ]]; then
      echo "Homebrew zsh is missing; cannot set the login shell." >&2
      exit 1
    fi
    if [[ "$(dscl . -read /Users/${macUser} UserShell)" != "UserShell: /opt/homebrew/bin/zsh" ]]; then
      dscl . -create /Users/${macUser} UserShell /opt/homebrew/bin/zsh
    fi
  '';

  nix-homebrew = {
    autoMigrate = true;
    taps."${githubUser}/homebrew-dotfiles" = pkgs.runCommandLocal "dotfiles-homebrew-tap" {} ''
      mkdir -p "$out"
      cp -R ${./homebrew}/. "$out/"
    '';
  };

  # Bundle's install --force-cleanup path ignores cleanup type filters.
  # Run the explicit cleanup command so App Store apps are preserved.
  system.activationScripts.homebrew.text = lib.mkIf config.homebrew.enable (lib.mkForce ''
    # mkForce replaces the combined activation, including nix-homebrew's setup hook.
    ${config.system.activationScripts.setup-homebrew.text}
    ${lib.optionalString config.nix-homebrew.mutableTaps ''
      # nix-homebrew creates Taps as root when staging the local tap on a fresh Mac.
      # Bundle needs to create sibling namespaces as the Homebrew user.
      /usr/sbin/chown -h ${lib.escapeShellArg user} ${lib.escapeShellArg "${config.nix-homebrew.prefixes.${prefix}.library}/Taps"}
    ''}
    echo >&2 "Homebrew bundle..."
    if [ -f "${prefix}/bin/brew" ]; then
      PATH="${prefix}/bin:${lib.makeBinPath [ pkgs.mas ]}:$PATH" \
        sudo --preserve-env=PATH --user=${lib.escapeShellArg user} --set-home \
        env HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_BUNDLE_NO_UPGRADE=1 \
        brew bundle cleanup --install --force --zap --no-mas --file=${brewfile}
    else
      echo >&2 "Homebrew setup did not create ${prefix}/bin/brew."
      exit 1
    fi
  '');

  homebrew = {
    # Update tools deliberately, separately from applying machine settings.
    onActivation.autoUpdate = lib.mkForce false;
    onActivation.upgrade = lib.mkForce false;
    taps = [
      "automic-vault/isotopes"
      "databricks/tap"
      "${githubUser}/dotfiles"
      "stablyai/orca"
    ];
    # Homebrew also loads the unversioned definition when inspecting Core Tools v4.
    # Use the native DSL for item-specific tap trust, without installing that formula.
    extraConfig = ''
      tap "azure/functions", trusted: { formula: "azure-functions-core-tools" }
    '';
    # This host owns its complete inventory, including tools also in the base.
    # Upstream package changes are adopted deliberately before zap cleanup.
    brews = lib.mkForce [
      "aws-vault"
      "awscli"
      "azure/functions/azure-functions-core-tools@4"
      "bash"
      "bat"
      "chafa"
      "colima"
      "databricks/tap/databricks"
      "direnv"
      "docker"
      "docker-compose"
      "eza"
      "fd"
      { name = "ffmpeg-full"; link = true; }
      "fzf"
      # Provides gh; Vault's hardener replaces upstream gh with this formula.
      # The two formulae conflict, so declare the final managed package only.
      "automic-vault/isotopes/gh-cli"
      "git"
      "git-delta"
      "git-filter-repo"
      "git-gui"
      "git-lfs"
      "gitleaks"
      "gnupg"
      "herdr"
      { name = "imagemagick-full"; link = true; }
      "jq"
      "k9s"
      "lazygit"
      "libpq"
      "libtiff"
      "mas"
      "minikube"
      "mkcert"
      "mysql-client"
      "neovim"
      "nss"
      "nvm"
      { name = "openssl@3"; link = true; }
      "p7zip"
      "php@8.1"
      "pi-coding-agent"
      "pipx"
      "poppler"
      "pyenv"
      "resvg"
      "ripgrep"
      "saml2aws"
      "sevenzip"
      "starship"
      "stow"
      { name = "texinfo"; link = true; }
      "tig"
      "tmux"
      "uv"
      "watch"
      "watchman"
      "yarn"
      "yazi"
      "yq"
      "zellij"
      "zoxide"
      "zsh"
      "zsh-autosuggestions"
      "zsh-syntax-highlighting"
    ];
    casks = lib.mkForce [
      "antigravity-cli"
      "automic-vault/isotopes/automic-vault"
      "azure-cli"
      "calibre"
      "claude-code"
      "codex"
      "codexbar"
      "cursor-cli"
      "dbeaver-community"
      "discord"
      "eudic"
      "font-hack-nerd-font"
      "font-jetbrains-mono-nerd-font"
      "font-symbols-only-nerd-font"
      "google-drive"
      "${githubUser}/dotfiles/ice-2"
      "input-source-pro"
      "istat-menus"
      "maccy"
      "macfuse"
      "moom"
      "obsidian"
      "opensuperwhisper"
      "session-manager-plugin"
      "stablyai/orca/orca"
      "thebrowsercompany-dia"
      "ticktick"
      "typora"
      "wetype"
      "wezterm"
      "zed"
      "zen"
      "zulu@17"
    ];
    masApps = {
      Amphetamine = 937984704;
      Xnip = 1221250572;
    };
  };
}
