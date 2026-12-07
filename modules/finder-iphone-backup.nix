{ config, lib, pkgs, ... }:

let
  cfg = config.services.finderIPhoneBackup;
  configureIPhoneBackup = pkgs.writeShellScript "configure-iphone-backup" ''
    set -euo pipefail

    share=${lib.escapeShellArg cfg.mountPoint}
    source=${lib.escapeShellArg cfg.smbSource}
    destination=${lib.escapeShellArg cfg.destinationDirectory}
    target="$share/$destination"
    relative_target="./$destination"
    mobile_sync="$HOME/Library/Application Support/MobileSync"
    backup="$mobile_sync/Backup"

    if ! /sbin/mount -t smbfs | /usr/bin/grep -F "$source on $share (smbfs," >/dev/null; then
      echo "iPhone backup setup skipped. Mount $source at $share and rebuild." >&2
      exit 0
    fi

    if ! /bin/mkdir -p "$mobile_sync" || ! /bin/ls -A "$mobile_sync" >/dev/null; then
      echo "iPhone backup setup skipped. Run the rebuild from a terminal with Full Disk Access." >&2
      exit 0
    fi

    if [[ -L "$backup" && "$(/usr/bin/readlink "$backup")" == "$target" ]]; then
      linked=true
    elif [[ -e "$backup" || -L "$backup" ]]; then
      echo "iPhone backup setup skipped. Preserve the existing $backup under another name with the iPhone disconnected, then rebuild." >&2
      exit 0
    else
      linked=false
    fi

    # Work relative to the mounted share so an unmount cannot redirect mkdir
    # to the local filesystem between mount verification and directory creation.
    if ! cd -P "$share" || [[ "$(pwd -P)" != "$share" ]] ||
       ! /bin/df -P . | SMB_SOURCE="$source" /usr/bin/awk '
         BEGIN { source = ENVIRON["SMB_SOURCE"] }
         NR == 2 && index($0, source) == 1 &&
           substr($0, length(source) + 1, 1) ~ /[[:space:]]/ { found = 1 }
         END { exit !found }
       '; then
      echo "iPhone backup setup skipped. The SMB mount at $share changed." >&2
      exit 0
    fi

    if [[ ! -e "$relative_target" && ! -L "$relative_target" ]]; then
      /bin/mkdir "$relative_target"
    fi
    if [[ -L "$relative_target" || ! -d "$relative_target" || ! -w "$relative_target" ||
          "$(/usr/bin/stat -f %d "$relative_target")" != "$(/usr/bin/stat -f %d .)" ]]; then
      echo "iPhone backup setup skipped. $target must be a writable directory on the SMB share." >&2
      exit 0
    fi

    if [[ "$linked" == false ]]; then
      ${pkgs.coreutils}/bin/ln -sT -- "$target" "$backup"
    fi
  '';
in
{
  options.services.finderIPhoneBackup = {
    enable = lib.mkEnableOption "redirecting Finder iPhone backups to a mounted SMB share";
    smbSource = lib.mkOption {
      type = lib.types.strMatching "//.+";
      description = "SMB source as shown by mount, including the SMB username if present.";
    };
    mountPoint = lib.mkOption {
      type = lib.types.strMatching "/Volumes/[^/]+";
      description = "Absolute path of the Finder-mounted share under /Volumes.";
    };
    destinationDirectory = lib.mkOption {
      type = lib.types.addCheck (lib.types.strMatching "[^/]+") (name: name != "." && name != "..");
      default = "iPhoneBackup";
      description = "Directory at the root of the share for Finder backups.";
    };
  };

  config = lib.mkIf cfg.enable {
    home.activation.configureIPhoneBackup = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
      run ${configureIPhoneBackup}
    '';
  };
}
