{ config, lib, ... }:

{
  options.dotfiles.headless.sshKeyOnly =
    lib.mkEnableOption "key-only authentication for the Mac mini's SSH server";

  config = {
    services.tailscale.enable = true;

    power = {
      restartAfterPowerFailure = true;
      sleep.computer = "never";
      sleep.harddisk = "never";
    };
    system.activationScripts.power.text = lib.mkAfter ''
      /usr/bin/pmset -a womp 1 tcpkeepalive 1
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
