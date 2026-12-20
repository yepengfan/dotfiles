{ config, lib, pkgs, user, ... }:

let
  ghAxiVersion = "0.1.54";
  ghAxi = pkgs.stdenvNoCC.mkDerivation {
    pname = "gh-axi";
    version = ghAxiVersion;
    src = pkgs.fetchurl {
      url = "https://registry.npmjs.org/gh-axi/-/gh-axi-${ghAxiVersion}.tgz";
      hash = "sha512-UwPZ9FcwtS++bGI8LGL2A2csy4S95AyFDeLG7pXGCSrgHH3grk+ue+ob28l9a3Ml7LbQfmIm1P6YRlx40vebsQ==";
    };
    toon = pkgs.fetchurl {
      url = "https://registry.npmjs.org/@toon-format/toon/-/toon-2.3.1.tgz";
      hash = "sha512-sWqEMeAJGMda9qRrfPKrX3C4c33CO9SJuvJzzrcBEn5sbDB+k6pSLkDsfN0rVnLQwR97MV3sDgVbcxQNsq8xVw==";
    };
    axiSdk = pkgs.fetchurl {
      url = "https://registry.npmjs.org/axi-sdk-js/-/axi-sdk-js-0.1.14.tgz";
      hash = "sha512-m4zQbGj7+xwOeLDMPhFE/+DGAvtX6tATNcQiBOHXTEoZoolF0jZKpO2gkGdydQ3p8y2gytfr8X3aGvSY9u/flQ==";
    };
    dontUnpack = true;
    installPhase = ''
      runHook preInstall
      root="$out/lib/node_modules/gh-axi"
      mkdir -p "$root" "$out/bin"
      tar -xzf "$src" --strip-components=1 -C "$root"
      mkdir -p "$root/node_modules/@toon-format/toon" "$root/node_modules/axi-sdk-js"
      tar -xzf "$toon" --strip-components=1 -C "$root/node_modules/@toon-format/toon"
      tar -xzf "$axiSdk" --strip-components=1 -C "$root/node_modules/axi-sdk-js"
      cat > "$out/bin/gh-axi" <<EOF
      #!${pkgs.runtimeShell}
      exec ${pkgs.nodejs_22}/bin/node "$root/dist/bin/gh-axi.js" "\$@"
      EOF
      chmod 0755 "$out/bin/gh-axi"
      runHook postInstall
    '';
    meta = { mainProgram = "gh-axi"; };
  };
in

{
  options.dotfiles.headless.sshKeyOnly =
    lib.mkEnableOption "key-only authentication for the Mac mini's SSH server";

  config = {
    environment.systemPackages = [ pkgs.nodejs_22 ghAxi ];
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
