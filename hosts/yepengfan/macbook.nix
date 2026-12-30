{ lib, ... }:

{
  services.tailscale.enable = false;
  # Merge with the forced personal cask inventory.
  homebrew.casks = lib.mkForce [ "claude" "openusage" "tailscale-app" ];
}
