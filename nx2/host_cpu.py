"""The x86-64 level this PC's CPU runs (nx2/build.py's -march; issue 363). The game is built on the PC it runs on, so a
CPU without x86-64-v3's features (AVX2, FMA, BMI2, MOVBE) gets x86-64-v2, or the x86-64 baseline. RX_MARCH, read by
build.py, still chooses."""
import os


def host_march():
    want = ("avx2", "fma", "bmi2", "movbe")
    try:
        if os.name == "nt":
            import ctypes
            pf = ctypes.windll.kernel32.IsProcessorFeaturePresent
            # (PF_AVX2_INSTRUCTIONS_AVAILABLE 40; PF_SSE4_2_INSTRUCTIONS_AVAILABLE 38. Windows reports no FMA/BMI2 bit, but
            # every AVX2 CPU has them, as x86-64-v3 counts them together)
            if pf(40):
                return "x86-64-v3"
            return "x86-64-v2" if pf(38) else "x86-64"
        with open("/proc/cpuinfo") as f:
            flags = f.read().split("flags", 1)[1].split(chr(10), 1)[0].split()
        if all(f in flags for f in want):
            return "x86-64-v3"
        return "x86-64-v2" if all(f in flags for f in ("sse4_2", "popcnt", "ssse3")) else "x86-64"
    except Exception:
        return "x86-64-v3"


def native_cpu(cc, flags):
    """(issue 182) What clang makes of -march=native here, from `clang -###`: its -target-cpu, -tune-cpu and
    -target-feature list, as "<cpu>_<tune>_<sha1 of the features>" (e.g. "znver4_znver4_3f1c09a2b4"). The flag itself names
    no CPU, so an object key made from it would stay the same when the CPU changes (a new CPU, the disk in another PC);
    build.py puts this name in the flags instead. None if clang doesn't say."""
    import hashlib
    import subprocess
    try:
        quiet = {"creationflags": 0x08000000} if os.name == "nt" else {}   # (CREATE_NO_WINDOW: no console from the launcher)
        out = subprocess.run([cc] + flags + ["-###", "-x", "c", "-c", os.devnull, "-o", os.devnull],
                             capture_output=True, text=True, timeout=60, **quiet).stderr
    except Exception:
        return None
    words = [w.strip('"') for w in out.split()]
    cpu = tune = ""
    feats = []
    for i, w in enumerate(words[:-1]):
        if w == "-target-cpu":
            cpu = words[i + 1]
        elif w == "-tune-cpu":
            tune = words[i + 1]
        elif w == "-target-feature":
            feats.append(words[i + 1])
    if not cpu or cpu == "native":
        return None
    feats = hashlib.sha1(" ".join(sorted(feats)).encode(), usedforsecurity=False).hexdigest()[:10]
    return "%s_%s_%s" % (cpu, tune or cpu, feats)


CPU_RECORD = "hookshot_cpu.txt"


def cpu_name():
    """This PC's CPU as Windows and Linux name it (Windows' registry ProcessorNameString, as the launcher reads it; Linux's
    /proc/cpuinfo model name), its spaces collapsed. "" if neither says"""
    name = ""
    try:
        if os.name == "nt":
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                name = winreg.QueryValueEx(k, "ProcessorNameString")[0]
        else:
            with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if line.startswith("model name"):
                        name = line.split(":", 1)[1]
                        break
    except Exception:
        pass
    return " ".join(str(name).split())


def write_cpu_record(out, march, native=None, name=None):
    """The game's own note of the CPU it was built for, beside it (CPU_RECORD): built_for=native (-march=native: this PC's
    CPU, issue 182) or the x86-64 level, and cpu=<the CPU's name>. A game folder copied to a PC with another CPU stops at its
    first instruction that CPU lacks, with no word of why: the launcher (LauncherForm.CopiedGame) and the folder's own
    hookshot.exe (builder/setup/setup.c) read this before Play and say to build the game again on that PC"""
    text = "built_for=%s\ncpu=%s\n" % ("native" if march == "native" else march, cpu_name() if name is None else name)
    if native:
        text += "native=%s\n" % native
    path = os.path.join(out, CPU_RECORD)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return path
