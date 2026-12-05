# RenHDrum

(Willow Woods) First taken from Longshot (https://git.magicbean.dev/MagicBeanDev/Longshot, GPL-3.0-or-later) at its commit
`9046a8d7`, where HumanBean vendored it (a8b2d8cd, #1888); since updated straight from RenHDrum's own tag (Longshot
ca830e89 by HumanBean took v0.7.1 the same way). RenHDrum itself is Three-Dola's.

RenHDrum is the HD Rumble and DualSense haptics core the game's fine haptics come from: it turns the console's own
vibration values (a low and a high band, an amplitude and a frequency each, per side) into the four-channel 48 kHz audio
a DualSense's voice coils play on a USB cable. Copyright (c) 2026 Three-Dola, MIT OR Apache-2.0 (`LICENSE-MIT`,
`LICENSE-APACHE`, `NOTICE`).

These are the files of <https://github.com/trzz1214/RenHDrum> at the **v0.7.2** tag (commit
`923d65c8559ba0e4ef14555c0b03b032430fe293`) that the library is built from, unmodified: `Cargo.toml`, `Cargo.lock` (no
dependency the library links; one build dependency, the `cc` crate, with the two it needs), `build.rs`, `src/`,
`include/renhdrum.h` (the C ABI `host/rumble_renhdrum.c` binds at run time; `RENHDRUM_VERSION 0x000702`; a DLL of the same
major version and at least this one is taken, as its `RENHDRUM_ABI_COMPATIBLE` says), the licences and the notice. Its tests, examples, documentation and integrations are left out, and so are the
repository's GPL-3.0-or-later parts (`integrations/brontide`, `integrations/recomp-c/reference`).

`vendor/opus/` (libopus 1.5.2, BSD 3-clause, which `build.rs` compiles into the library for the DualSense's Bluetooth
speaker) is left out too: it is the same release as `third_party/opus`, file for file but for its Windows line endings
and three headers no file it builds includes (`celt/fixed_c5x.h`, `celt/fixed_c6x.h`, `src/tansig_table.h`), and
`scripts/renhdrum.py` puts `third_party/opus` where `build.rs` reads it (without `celt/opus_custom_demo.c`, a program of
its own that upstream's copy does not have). Its licence is `third_party/opus/COPYING`.

upstream: https://github.com/trzz1214/RenHDrum/archive/refs/tags/v0.7.2.tar.gz
upstream-sha256: 81fd00e435e479a1795ff3979aae3b24143704c3e29c0b62283b5ebae22b6622
upstream-root: RenHDrum-0.7.2

**How it reaches the game.** `python -I scripts/renhdrum.py build` compiles it into `renhdrum.dll` (ignored by git) for
x86_64-pc-windows-gnullvm, with the Rust on this PC (rustup's `cargo`) and the llvm-mingw the game is built with (its clang
compiles libopus too, from `third_party/opus`); cargo fetches the `cc` crate from crates.io and checks it by the SHA-256
`Cargo.lock` gives. `nx2/build.py` copies `renhdrum.dll` beside the game when it is here, and `host/rumble_renhdrum.c`
loads it from the game's own folder by full path; without it every controller keeps its motors or its own HD rumble, as
before.

**A newer RenHDrum.** Replace these files with the new tag's, change the commit and the three `upstream` lines, run
`python -I scripts/check_third_party.py --update renhdrum`, and check `host/rumble_renhdrum.c`'s `RH_ABI` against the new
`include/renhdrum.h`.

tree-sha256: 3847d3f9e34ae23c43a80b9f4dc4563d515d50fe28e2e8129d8344a637107141
