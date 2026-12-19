{ config, lib, user, ... }:

{
  options.dotfiles.headless.sshKeyOnly =
    lib.mkEnableOption "key-only authentication for the Mac mini's SSH server";

  config = {
    services.tailscale.enable = true;

    # Set display preferences for the user's session on this Mac only.
    home-manager.users.${user} = { lib, ... }: {
      home.activation.disableScreensaver = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
        run /usr/bin/defaults -currentHost write com.apple.screensaver idleTime -int 0
      '';
      home.activation.disableUniversalControl = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
        run /usr/bin/defaults -currentHost write com.apple.universalcontrol Disable -bool true
      '';
    };

    power = {
      restartAfterPowerFailure = true;
      sleep.computer = "never";
      sleep.harddisk = "never";
    };
    system.activationScripts.power.text = lib.mkAfter ''
      /usr/bin/pmset -a womp 1 tcpkeepalive 1 displaysleep 0
    '';

    # macOS includes these files in lexical order. Use an early drop-in so
    # OpenSSH reads these authentication settings before any later defaults.
    environment.etc."ssh/sshd_config.d/010-dotfiles-key-only.conf" =
      lib.mkIf config.dotfiles.headless.sshKeyOnly {
        text = ''
          AuthenticationMethods publickey
          PubkeyAuthentication yes
          PasswordAuthentication no
          KbdInteractiveAuthentication no
        '';
      };
  };
}
