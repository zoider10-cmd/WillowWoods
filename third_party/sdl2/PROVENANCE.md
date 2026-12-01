# SDL

The notices of the SDL libraries the Windows build ships, as `VERSION.txt` lists them: sdl2-compat 2.32.74
(github.com/libsdl-org/sdl2-compat, release-2.32.74) and SDL 3.4.20 (github.com/libsdl-org/SDL, release-3.4.20), both
under the zlib licence (`LICENSE.txt`). The DLLs themselves are not in the repository: they come with the build's tools.

Where the two DLLs come from (Willow Woods, 2026-12-01; the releases up to v0.1.10 carried SDL 2.32.10 as `SDL2.dll` and no
`SDL3.dll`, bug 188). Official release files, unchanged, each zip checked against the SHA-256 GitHub lists for it:

| File | Version | From | SHA-256 of the zip | SHA-256 of the DLL |
|---|---|---|---|---|
| `SDL3.dll` (2,848,768 bytes) | SDL 3.4.20 | https://github.com/libsdl-org/SDL/releases/download/release-3.4.20/SDL3-3.4.20-win32-x64.zip | `368bed8b24e44ad9ea372990814f2343fcfb9e468abb7f8f4a3bc146c7304752` | `66844f10251cc1c10619ed5d8e4e3224f564900ee6d69ba87d63de782addae40` |
| `SDL2.dll` (300,032 bytes) | sdl2-compat 2.32.74 | https://github.com/libsdl-org/sdl2-compat/releases/download/release-2.32.74/sdl2-compat-2.32.74-win32-x64.zip | `94a0184bc2d0670151a023656fb58e8f722fc001bda3a6a424234c88c5501cc0` | `60cc728ebfd0915c94760916cb26c240bd152361b13b3692154ac5794be91ebf` |

The sdl2-compat zip has an `SDL3.dll` of its own (2,848,256 bytes): not used, the one above is SDL's own 3.4.20.
`LICENSE.txt` is SDL 3.4.20's, byte for byte; sdl2-compat's is the same zlib licence under "Copyright (C) 2026 Sam
Lantinga". `tests/test_steam_controller_hint.py` checks, where the DLLs are, that each is the version `VERSION.txt` names.

tree-sha256: bc50e50c5dad69cc8591381c8d3d6170c4e6cd938e9f8f70eacbb48153c27e56
