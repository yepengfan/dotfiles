{ lib, user, ... }:

{
  imports = [ ../../modules/finder-iphone-backup.nix ];

  services.finderIPhoneBackup = lib.mkIf (user == "yepengfan") {
    enable = true;
    smbSource = "//yepengfan@yepeng-ds1522._smb._tcp.local/Volume1";
    mountPoint = "/Volumes/Volume1";
    destinationDirectory = "iPhoneBackup";
  };
}
