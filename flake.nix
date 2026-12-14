{
  description = "dotfiles";

  inputs = {
    # Use `github:NixOS/nixpkgs/nixpkgs-26.05-darwin` to use Nixpkgs 26.05.
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-26.05-darwin";
    # Use `github:nix-darwin/nix-darwin/nix-darwin-26.05` to use Nixpkgs 26.05.
    nix-darwin.url = "github:nix-darwin/nix-darwin/nix-darwin-26.05";
    nix-darwin.inputs.nixpkgs.follows = "nixpkgs";

    home-manager.url = "github:nix-community/home-manager/release-26.05";
    home-manager.inputs.nixpkgs.follows = "nixpkgs";

    nix-homebrew.url = "github:zhaofengli/nix-homebrew";
  };

  outputs = inputs@{ self, nix-darwin, nix-homebrew, home-manager, nixpkgs }:
    let
      mkMac = user: machineModules: nix-darwin.lib.darwinSystem {
        specialArgs = { inherit user; };
        modules = [
          ./configuration.nix
          ./hosts/tedfan/darwin.nix
          nix-homebrew.darwinModules.nix-homebrew
          home-manager.darwinModules.home-manager
          {
            home-manager.useGlobalPkgs = true;
            home-manager.useUserPackages = true;
            home-manager.extraSpecialArgs = { inherit user; };
            home-manager.users.${user}.imports = [
              ./home.nix
              ./hosts/tedfan/home.nix
            ];
          }
        ] ++ machineModules;
      };
    in
    {
      darwinConfigurations = rec {
        mac = mac-tedfan;
        mac-tedfan = mkMac "tedfan" [ ];
        mac-yepengfan = mkMac "yepengfan" [
          ({ lib, ... }: {
            services.tailscale.enable = false;
            # Merge with the forced personal cask inventory.
            homebrew.casks = lib.mkForce [ "tailscale-app" ];
          })
        ];
        mac-yepengfan-mini = mkMac "yepengfan" [ ./hosts/tedfan/headless-mini.nix ];
      };
    };
}
