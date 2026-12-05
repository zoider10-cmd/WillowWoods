"""scripts/renhdrum.py and host/rumble_renhdrum.c: RenHDrum (renhdrum.dll, renhdrum.so) built from third_party/renhdrum,
checked before it goes beside the game, and wired to the game's vibration. No network, no Rust, nothing loaded or run.
(Longshot's tests/test_renhdrum.py, 819a5967 / 24c63ed6 / a8b2d8cd, by Stellarznith and HumanBean: its `check` part;
its build and release parts are Longshot's own tooling, not taken.)

`check` reads the file's headers only. Over made-up PE and ELF images: a good one passes; one needing a library a player
would have to install (the VC++ Runtime, llvm-mingw's libunwind.dll or libc++; a libstdc++) fails and names it; one
without an export host/rumble_renhdrum.c binds fails and names it; one for another machine fails; one of the other
system's format fails (a Linux library named renhdrum.dll: Windows refuses it with a "Bad Image" box, 0xc000012f); a
file that is neither stops with a message, not a traceback. The script never loads the library.

The wiring: every RenHDrum function the module binds is in the header and in the check's list, and nothing of the
Switch engine (Switch pads keep host/hd_rumble.h); the DLL is loaded only from the game's own folder by full path, and a
missing or wrong one leaves the pads as they were; nn_hid.c's vibration HLE hands RenHDrum the game's four values;
pad_sdl.c chooses each pad's backend with host/vibration.h, keeps HOS_RUMBLE_BACKEND and HOS_DS_HD_HAPTICS as switches,
and lets everything go on a pad's disconnect and at the game's end (nnMain's return and the window's close path);
nx2/build.py and make_game.py put the DLL beside the game. When third_party/renhdrum/renhdrum.dll has been built here,
it passes the check too.

    python -I -B tests/test_renhdrum.py
"""
import contextlib
import hashlib
import importlib.util
import io
import os
import re
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rh = load("renhdrum_under_test", ROOT / "scripts" / "renhdrum.py")
EXPORTS = rh.EXPORTS
GOOD_IMPORTS = ("kernel32.dll", "ntdll.dll", "api-ms-win-core-synch-l1-2-0.dll", "api-ms-win-crt-heap-l1-1-0.dll")


def elf(needed=("libc.so.6", "libgcc_s.so.1", "libm.so.6"), exports=EXPORTS, machine=62):
    """A 64-bit ELF with three sections: .dynstr, .dynamic (DT_NEEDED each of `needed`), .dynsym (`exports`, defined)"""
    strtab = bytearray(b"\0")
    def add(name):
        at = len(strtab)
        strtab.extend(name.encode() + b"\0")
        return at
    needs = [add(n) for n in needed]
    syms = [add(n) for n in exports]
    dynamic = b"".join(struct.pack("<qQ", 1, n) for n in needs) + struct.pack("<qQ", 0, 0)
    dynsym = b"\0" * 24 + b"".join(struct.pack("<IBBHQQ", n, 0x12, 0, 7, 0x1000, 0) for n in syms)
    body = bytes(strtab), dynamic, dynsym
    at = 64
    offsets = []
    for part in body:
        offsets.append(at)
        at += len(part)
    shoff = at
    head = bytearray(64)
    head[0:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<H", head, 18, machine)
    struct.pack_into("<Q", head, 40, shoff)
    struct.pack_into("<HH", head, 58, 64, 4)
    # (Elf64_Shdr: name, type, flags, addr, offset, size, link, info, addralign, entsize: null, .dynstr, .dynamic, .dynsym)
    shdrs = struct.pack("<IIQQQQIIQQ", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    shdrs += struct.pack("<IIQQQQIIQQ", 0, 3, 0, 0, offsets[0], len(body[0]), 0, 0, 1, 0)
    shdrs += struct.pack("<IIQQQQIIQQ", 0, 6, 0, 0, offsets[1], len(body[1]), 1, 0, 8, 16)
    shdrs += struct.pack("<IIQQQQIIQQ", 0, 11, 0, 0, offsets[2], len(body[2]), 1, 0, 8, 24)
    return bytes(head) + b"".join(body) + shdrs


def pe(imports=GOOD_IMPORTS, exports=EXPORTS, machine=0x8664, magic=0x20B):
    """A PE image with one .rdata section: an export directory naming `exports`, an import table naming `imports`"""
    rva = 0x1000
    body = bytearray()

    def put(data, align=4):
        while len(body) % align:
            body.append(0)
        at = rva + len(body)
        body.extend(data)
        return at

    strings = {name: put(name.encode() + b"\0", 1) for name in tuple(imports) + tuple(exports)}
    export_dir = put(b"\0" * 40)
    funcs = put(b"\0" * (4 * len(exports)))
    names = put(b"\0" * (4 * len(exports)))
    ords = put(b"\0" * (2 * len(exports)))
    for i, name in enumerate(exports):
        struct.pack_into("<I", body, names - rva + 4 * i, strings[name])
        struct.pack_into("<H", body, ords - rva + 2 * i, i)
    struct.pack_into("<IIIIII", body, export_dir - rva + 16, 1, len(exports), len(exports), funcs, names, ords)
    import_dir = put(b"\0" * 20 * (len(imports) + 1))
    for i, name in enumerate(imports):
        struct.pack_into("<I", body, import_dir - rva + 20 * i + 12, strings[name])

    opt_size = 240
    raw_at = 0x200
    raw_size = (len(body) + 0x1FF) // 0x200 * 0x200
    out = bytearray(0x40)
    out[0:2] = b"MZ"
    struct.pack_into("<I", out, 0x3C, 0x40)
    out += b"PE\0\0" + struct.pack("<HHIIIHH", machine, 1, 0, 0, 0, opt_size, 0x2022)
    opt = bytearray(opt_size)
    struct.pack_into("<H", opt, 0, magic)
    dirs = 112 if magic == 0x20B else 96
    struct.pack_into("<IIII", opt, dirs, export_dir, 40, import_dir, 20 * (len(imports) + 1))
    out += opt
    # (Name, VirtualSize, VirtualAddress, SizeOfRawData, PointerToRawData)
    out += struct.pack("<8sIIII", b".rdata", len(body), rva, raw_size, raw_at)
    out += b"\0" * (raw_at - len(out))
    out += body + b"\0" * (raw_size - len(body))
    return bytes(out)


class Check(unittest.TestCase):
    def test_a_good_dll(self):
        self.assertEqual(rh.problems(pe()), [])
        machine, imports, exports = rh.pe_info(pe())
        self.assertEqual((machine, imports, exports), (0x8664, list(GOOD_IMPORTS), list(EXPORTS)))

    def test_a_runtime_a_player_lacks(self):
        for lib in ("vcruntime140.dll", "msvcp140.dll", "libunwind.dll", "libc++.dll", "libwinpthread-1.dll"):
            bad = rh.problems(pe(imports=GOOD_IMPORTS + (lib,)))
            self.assertEqual(len(bad), 1, lib)
            self.assertIn(lib, bad[0])

    def test_missing_exports(self):
        bad = rh.problems(pe(exports=EXPORTS[:4]))
        self.assertEqual(bad, ["no export %s (host/rumble_renhdrum.c binds it)" % n for n in EXPORTS[4:]])
        self.assertIn("renhdrum_xbox_rumble_tick", EXPORTS)   # (the module's RH_FUNCS: tests/test_renhdrum.py Ships)

    def test_elf(self):
        self.assertEqual(rh.problems(elf()), [])
        machine, needed, symbols = rh.elf_info(elf())
        self.assertEqual((machine, needed, symbols), (62, ["libc.so.6", "libgcc_s.so.1", "libm.so.6"], list(EXPORTS)))
        bad = rh.problems(elf(needed=("libc.so.6", "libstdc++.so.6")))
        self.assertEqual(len(bad), 1)
        self.assertIn("libstdc++.so.6", bad[0])
        self.assertEqual(rh.problems(elf(exports=EXPORTS[1:])), ["no export %s (host/rumble_renhdrum.c binds it)" % EXPORTS[0]])
        self.assertEqual(rh.problems(elf(machine=183)), ["machine 0xb7, not x86-64"])

    def test_another_machine(self):
        self.assertEqual(rh.problems(pe(machine=0x14C)), ["machine 0x14c, not x86-64"])

    def test_not_a_pe(self):
        for data in (b"", b"MZ" + b"\0" * 10, b"\x7fELF" + b"\0" * 200, b"\x7fELF\x02\x01" + b"\xff" * 100):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                rh.problems(data)

    def test_the_command(self):
        with tempfile.TemporaryDirectory() as d:
            for name, data, want in (("good.dll", pe(), 0), ("bad.dll", pe(imports=("libunwind.dll",)), 1)):
                path = os.path.join(d, name)
                with open(path, "wb") as f:
                    f.write(data)
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(rh.main(["check", path]), want)
                self.assertIn(hashlib.sha256(data).hexdigest(), out.getvalue())
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                rh.main(["check", os.path.join(d, "none.dll")])

    def test_the_other_systems_format(self):
        # (a Linux library named renhdrum.dll: Windows will not load it, "Bad Image" 0xc000012f; and a DLL named .so)
        with tempfile.TemporaryDirectory() as d:
            for name, data in (("renhdrum.dll", elf()), ("renhdrum.so", pe())):
                path = os.path.join(d, name)
                with open(path, "wb") as f:
                    f.write(data)
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(rh.main(["check", path]), 1, name)
                self.assertIn("not usable", out.getvalue(), name)

    def test_nothing_is_loaded(self):
        src = (ROOT / "scripts" / "renhdrum.py").read_text(encoding="utf-8")
        for word in ("ctypes", "LoadLibrary", "CDLL", "WinDLL"):
            self.assertNotIn(word, src, "scripts/renhdrum.py must not load the DLL it checks")


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class Ships(unittest.TestCase):
    def test_the_source(self):
        here = ROOT / "third_party" / "renhdrum"
        for f in ("Cargo.toml", "Cargo.lock", "build.rs", "src/lib.rs", "src/ffi.rs", "include/renhdrum.h", "NOTICE",
                  "LICENSE-MIT", "LICENSE-APACHE"):
            self.assertTrue((here / f).is_file(), f)
        note = (here / "PROVENANCE.md").read_text(encoding="utf-8")
        self.assertIn("upstream: https://github.com/trzz1214/RenHDrum/archive/refs/tags/v0.7.2.tar.gz", note)
        self.assertRegex(note, r"\nupstream-sha256: [0-9a-f]{64}\n")
        toml = (here / "Cargo.toml").read_text(encoding="utf-8").replace("\r", "")
        self.assertRegex(toml, r"(?m)^\[dependencies\]\n\s*(^\[|\Z)",
                         "RenHDrum gained a dependency the library links: review it, and its licence")
        # (each crates.io package Cargo.lock names carries its SHA-256: cargo --locked checks it)
        lock = (here / "Cargo.lock").read_text(encoding="utf-8")
        for block in lock.split("[[package]]")[1:]:
            if "source = " in block:
                self.assertIn('source = "registry+https://github.com/rust-lang/crates.io-index"', block)
                self.assertRegex(block, r'checksum = "[0-9a-f]{64}"')
        build_rs = (here / "build.rs").read_text(encoding="utf-8")
        self.assertIn('Path::new("vendor/opus")', build_rs)
        self.assertIn('.define("PACKAGE_VERSION", "\\"1.5.2\\"")', build_rs)
        self.assertIn("libopus 1.5.2", read("third_party/opus/PROVENANCE.md"))
        # (its upstream bytes kept: some files have CRLF lines, and the tree-sha256 reads them)
        self.assertIn("third_party/renhdrum/** -text", read(".gitattributes"))

    def test_the_module_binds_what_ships(self):
        header = read("third_party/renhdrum/include/renhdrum.h")
        self.assertIn("#define RENHDRUM_VERSION 0x000702", header)
        module = read("host/rumble_renhdrum.c")
        self.assertIn('#include "../third_party/renhdrum/include/renhdrum.h"', module)
        self.assertIn("#define RH_ABI 0x000702u", module)
        bound = ["renhdrum_" + n for n in re.findall(r"^\s*X\([^,]+, (\w+), \(", module, re.M)]
        self.assertEqual(sorted(bound), sorted(EXPORTS))
        for name in bound:
            self.assertIn(name + "(", header)
        self.assertFalse([n for n in bound if "engine" in n or "settings" in n], "Switch pads keep host/hd_rumble.h")

    def test_newer_compatible_versions(self):
        # (RENHDRUM_ABI_COMPATIBLE: the same major version, this one or newer; 0.5's exact major.minor check refused 0.7)
        self.assertIn("#define RENHDRUM_ABI_COMPATIBLE(v)", read("third_party/renhdrum/include/renhdrum.h"))
        self.assertIn("if ((v >> 16) != (RH_ABI >> 16) || v < RH_ABI) {", read("host/rumble_renhdrum.c"))

    def test_strength_past_100_and_the_lift(self):
        # (Longshot ca830e89: a Bluetooth DualSense's and a Steam Controller's own volume stops at 100 %, so above it the
        # values carry RenHDrum's Intensity; the cable's samples get the strength after the DSP, never both)
        module = read("host/rumble_renhdrum.c")
        self.assertIn('rh.store_set(loud, "gain", percent);', module)
        self.assertIn("const float vl = over ? ll : al, vh = over ? lh : ah;", module)
        self.assertIn("if (usb_dsp) rh.dualsense_dsp_set_half_target(usb_dsp, right, al, fl, ah, fh);", module)
        self.assertIn("if (bt_dsp) rh.dualsense_dsp_set_half_target(bt_dsp, right, vl, fl, vh, fh);", module)
        self.assertIn("if (sv_dsp) rh.dualsense_dsp_set_half_target(sv_dsp, right, vl, fl, vh, fh);", module)
        # ("Lift weak rumble": off unless HOS_RUMBLE_LIFT asks, and kept to RenHDrum's 0 to 100)
        self.assertIn('getenv("HOS_RUMBLE_LIFT")', module)
        self.assertIn("low_boost = low_boost < 0 ? 0 : low_boost > 100 ? 100 : low_boost;", module)
        self.assertIn("HOS_RUMBLE_LIFT", read("docs/development.md"))

    def test_loaded_safely(self):
        module = read("host/rumble_renhdrum.c")
        # (its own folder, by full path: no PATH or current folder; a bad file fails quietly, without a Bad Image box)
        self.assertIn("GetModuleFileNameW(NULL, path", module)
        self.assertIn("LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32", module)
        self.assertIn("SetThreadErrorMode(SEM_FAILCRITICALERRORS", module)
        # (a missing function or another version: not loaded, and every rh_ call does nothing)
        self.assertIn("FreeLibrary(m);", module)
        self.assertIn("if ((v >> 16) != (RH_ABI >> 16) || v < RH_ABI) {", module)
        for fn in ("void rh_push(", "void rh_tick(", "void rh_ds_triggers(", "int rh_usb_open(", "int rh_bt_open(",
                   "int rh_steam_open(", "int rh_pad_open(", "void rh_shutdown("):
            body = module[module.index(fn):]
            body = body[:body.index("\n}\n")]
            self.assertRegex(body, r"if \(!rh_ok", fn + " must do nothing without RenHDrum")

    def test_the_game_feeds_it(self):
        hid = read("host/nn_hid.c")
        send = hid[hid.index("static void vibration_send(uint64_t handle, uint64_t value) {"):]
        send = send[:send.index("\n}\n")]
        self.assertIn("rh_push(dev, v);", send)
        self.assertLess(send.index("hos_sdl_rumble_hd(dev, v);"), send.index("rh_push(dev, v);"))

    def test_pad_sdl_chooses_and_lets_go(self):
        pad = read("host/pad_sdl.c")
        self.assertIn('#include "vibration.h"', pad)
        self.assertIn('vibration_force(getenv("HOS_RUMBLE_BACKEND"))', pad)
        self.assertIn('getenv("HOS_DS_HD_HAPTICS")', pad)
        self.assertIn("vib_choose(i, vib_mode, now);", pad)
        self.assertIn("const int vib_mode = strength <= 0 ? VIB_MODE_OFF : VIB_MODE_AUTO;", pad)
        # (a pad that goes away lets go of what played it, before SDL closes it)
        gone = pad[pad.index('disconnected (SDL)'):]
        self.assertLess(gone.index("vib_leave(i, now);"), gone.index("hos_sdl_pad_close(pads[i].gc);"))
        # (RenHDrum is never loaded for a Switch pad or a pad it does not know, nor with =hd or =motors)
        rh_for = pad[pad.index("static int vib_rh_for(int kind) {"):]
        rh_for = rh_for[:rh_for.index("\n}\n")]
        for word in ("VIB_FORCE_HD", "VIB_FORCE_MOTORS", "VIB_PAD_OTHER", "VIB_PAD_SWITCH"):
            self.assertIn(word, rh_for)
        down = pad[pad.index("void hos_sdl_vibration_shutdown(void) {"):]
        down = down[:down.index("\n}\n")]
        self.assertIn("rh_shutdown();", down)
        self.assertIn("if (InterlockedExchange(&pads_stopped, 1)) return;", down)
        self.assertIn("TryAcquireSRWLockExclusive(&pad_poll_lock)", down)
        # (both ways the game ends)
        self.assertIn("hos_sdl_vibration_shutdown();", read("host/hos_main.c"))
        close = read("host/hos_relaunch.c")
        close = close[close.index("void hos_close_finish(void) {"):]
        self.assertIn("hos_sdl_vibration_shutdown();", close[:close.index("\n}\n")])

    def test_the_game_folder_gets_it(self):
        build = read("nx2/build.py")
        self.assertIn('copy_renhdrum(out, "renhdrum.dll")', build)
        self.assertIn('copy_renhdrum(out, "renhdrum.so")', build)
        self.assertIn('"renhdrum.dll"]', read("nx2/make_game.py"))

    def test_the_built_dll(self):
        dll = ROOT / "third_party" / "renhdrum" / "renhdrum.dll"
        if not dll.is_file():
            self.skipTest("no renhdrum.dll built here (python -I scripts/renhdrum.py build)")
        self.assertEqual(rh.problems(dll.read_bytes(), "windows"), [])


if __name__ == "__main__":
    unittest.main()
