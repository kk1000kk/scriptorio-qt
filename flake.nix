{
  description = "Development shell for scriptorio-qt: uv plus the libraries that the PySide6 wheel needs";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
      ];
      forAllSystems = nixpkgs.lib.genAttrs systems;
    in
    {
      devShells = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          # The PySide6 wheel brings its own Qt, but that Qt loads these shared
          # libraries from the system. Without them the import fails on NixOS.
          libraries = with pkgs; [
            stdenv.cc.cc.lib # libstdc++
            dbus
            fontconfig
            freetype
            glib
            krb5.lib
            libglvnd # libGL, libEGL
            libxkbcommon
            mesa # libgbm
            wayland
            libx11
            libxext
            libxrender
            libxcb
            libxcb-util
            libxcb-cursor
            libxcb-image
            libxcb-keysyms
            libxcb-render-util
            libxcb-wm
            zlib
            zstd
          ];
          python = pkgs.python313;
        in
        {
          default = pkgs.mkShell {
            packages = [
              pkgs.uv
              python
            ];
            env = {
              LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath libraries;
              # uv uses the Nix python: a downloaded one would need patched loaders.
              UV_PYTHON = python.interpreter;
              UV_PYTHON_DOWNLOADS = "never";
            };
            # The action icons of the window come from an XDG icon theme.
            shellHook = ''
              export XDG_DATA_DIRS=${pkgs.kdePackages.breeze-icons}/share:${pkgs.hicolor-icon-theme}/share''${XDG_DATA_DIRS:+:$XDG_DATA_DIRS}
            '';
          };
        }
      );
    };
}
