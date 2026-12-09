# SPDX-License-Identifier: GPL-3.0-or-later
{
  description = "Sona Education 3 - accessible learning apps for blind and sighted learners";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAll = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      packages = forAll (pkgs: rec {
        sona-education-3 = pkgs.callPackage ./package.nix { };
        default = sona-education-3;
      });

      apps = forAll (pkgs: rec {
        sona-education-3 = {
          type = "app";
          program = "${self.packages.${pkgs.system}.default}/bin/sona-education-3";
        };
        default = sona-education-3;
      });

      devShells = forAll (pkgs: {
        default = pkgs.mkShell {
          nativeBuildInputs = [ pkgs.wrapGAppsHook3 pkgs.gobject-introspection ];
          buildInputs = [
            pkgs.gtk3
            pkgs.at-spi2-core
            pkgs.adwaita-icon-theme
            pkgs.gsettings-desktop-schemas
            pkgs.speechd
            pkgs.espeak-ng
            (pkgs.python3.withPackages (ps: [ ps.pygobject3 ]))
          ];
        };
      });

      # For NixOS users: add `sona-education-3.overlays.default` or use
      # `environment.systemPackages = [ sona-education-3.packages.${system}.default ];`
      overlays.default = final: prev: {
        sona-education-3 = final.callPackage ./package.nix { };
      };
    };
}
