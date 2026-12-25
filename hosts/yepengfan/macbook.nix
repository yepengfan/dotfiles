{ lib, ... }:

{
  services.tailscale.enable = false;
  # Merge with the forced personal cask inventory.
  homebrew.casks = lib.mkForce [ "openusage" "tailscale-app" ];
}
