"""The shader stamp is pinned (nx2/translator_files.py, THE PIN; the owner, 2026-12-02: "20 minutes is a long time for an
update"). The sources' own stamp moves with any edit of the translator's files, a comment or a log line too, and every
player then prepares every shader again. The build's stamp is PIN_STAMP while the sources are the ones it was decided
for (PIN_SOURCES); after an edit it is the sources' own again until someone decides: "keep" (no translated program
changes: players keep their shaders) or "new".

THIS CHECK FAILS WHEN A STAMPED FILE CHANGED AND NOBODY DECIDED. Then run one of:
    python nx2/translator_files.py keep "<why no translated program changes>"
    python nx2/translator_files.py new
When in doubt, new. No game files.

python -I -B tests/test_translator_pin.py
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MODULE = os.path.join(ROOT, "nx2", "translator_files.py")
failed = False


def check(ok, what):
    global failed
    if not ok:
        failed = True
        print("FAIL: " + what)


def load(path):
    spec = importlib.util.spec_from_file_location("translator_files_pin_test_%d" % abs(hash(path)), path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def tree(top):
    """a small gpu/vk with every stamped place, and a copy of the module beside it"""
    vk = os.path.join(top, "gpu", "vk")
    for d in ("eden", "sirit", "compat"):
        os.makedirs(os.path.join(vk, d))
        with open(os.path.join(vk, d, "a.cpp"), "w", newline="\n") as f:
            f.write("int %s;\n" % d)
    for n in ("vk_shader.cpp", "vk_bank.cpp", "vk_state.h"):
        with open(os.path.join(vk, n), "w", newline="\n") as f:
            f.write("// %s\nint x;\n" % n)
    os.makedirs(os.path.join(top, "nx2"))
    mod = os.path.join(top, "nx2", "translator_files.py")
    shutil.copyfile(MODULE, mod)
    return vk, mod


def run(mod, *args):
    return subprocess.run([sys.executable, "-I", "-B", mod] + list(args), capture_output=True, text=True, errors="replace")


def main():
    real = load(MODULE)
    vk = os.path.join(ROOT, "gpu", "vk")
    check(all(hasattr(real, n) for n in ("PIN_STAMP", "PIN_SOURCES", "PIN_KEPT", "sources", "stamp")), "the module has no pin")
    if failed:
        print("FAIL")
        return 1
    own = real.sources(vk)
    check(own == real.PIN_SOURCES,
          "a file of the shader translator changed (the sources' stamp is %s, the pin was decided for %s) and nobody decided: "
          "run  python nx2/translator_files.py keep \"<why no translated program changes>\"  (players keep their shaders)  or  "
          "python nx2/translator_files.py new  (every player prepares again, about 20 minutes). When in doubt, new."
          % (own, real.PIN_SOURCES))
    check(real.stamp(vk) == (real.PIN_STAMP if own == real.PIN_SOURCES else own), "stamp() is not the pin while the sources are the pin's")
    check(all(len(x) == 16 and all(c in "0123456789abcdef" for c in x) for x in (real.PIN_STAMP, real.PIN_SOURCES)), "the pin is not two 16 digit stamps")
    build = open(os.path.join(ROOT, "nx2", "build.py"), encoding="utf-8").read()
    check("translator_files.stamp(vk)" in build, "nx2/build.py no longer takes its shader stamp from translator_files.stamp")

    with tempfile.TemporaryDirectory() as top:
        tvk, mod = tree(top)
        m = load(mod)
        first = m.sources(tvk)
        check(m.stamp(tvk) == first and first != m.PIN_SOURCES, "sources the pin was not decided for do not get their own stamp")
        r = run(mod, "show", "--vk", tvk)
        check(r.returncode == 1 and "NOT the pin" in r.stdout, "show does not say that the sources are not the pin's: %s" % r.stdout[:200])
        # new: the pin becomes these sources'
        r = run(mod, "new", "--vk", tvk)
        m = load(mod)
        check(r.returncode == 0 and m.PIN_STAMP == first and m.PIN_SOURCES == first and m.stamp(tvk) == first, "new does not make the pin the sources' own")
        check(run(mod, "show", "--vk", tvk).returncode == 0, "show does not say yes once decided")
        # an edit that someone calls harmless: keep
        with open(os.path.join(tvk, "vk_shader.cpp"), "a", newline="\n") as f:
            f.write("// a comment\n")
        m = load(mod)
        second = m.sources(tvk)
        check(second != first and m.stamp(tvk) == second, "after an edit and before a decision the stamp is not the sources' own (an old cache could be read)")
        check(run(mod, "keep", "--vk", tvk).returncode == 2 and run(mod, "keep", "short", "--vk", tvk).returncode == 2, "keep without a real reason is taken")
        check(load(mod).PIN_SOURCES == first, "a refused keep changed the pin")
        r = run(mod, "keep", 'a comment was added; "nothing" the translator makes changes', "--vk", tvk)
        m = load(mod)
        check(r.returncode == 0 and m.PIN_STAMP == first and m.PIN_SOURCES == second and m.stamp(tvk) == first,
              "keep does not leave the stamp and move the sources: %s %s" % (r.stdout[:120], r.stderr[:200]))
        check(len(m.PIN_KEPT) == 1 and m.PIN_KEPT[0][0] == second and "comment" in m.PIN_KEPT[0][1], "keep does not write down what it was decided for and why")
        # a real change: new
        with open(os.path.join(tvk, "eden", "a.cpp"), "a", newline="\n") as f:
            f.write("int changed;\n")
        third = load(mod).sources(tvk)
        r = run(mod, "new", "--vk", tvk)
        m = load(mod)
        check(r.returncode == 0 and m.PIN_STAMP == third and m.PIN_SOURCES == third and m.stamp(tvk) == third and third not in (first, second),
              "new after a keep does not move the stamp")
        check(len(m.PIN_KEPT) == 1, "new lost the record of what was kept")
        # line ends alone change nothing
        with open(os.path.join(tvk, "vk_bank.cpp"), "rb") as f:
            data = f.read()
        with open(os.path.join(tvk, "vk_bank.cpp"), "wb") as f:
            f.write(data.replace(b"\n", b"\r\n"))
        check(load(mod).sources(tvk) == third, "Windows line ends moved the sources' stamp")
    print("FAIL" if failed else "PASS: the shader stamp is pinned, and an edit of the translator's files asks for a decision")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
