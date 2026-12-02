"""AMD's FSR library that is damaged or not made for this Windows (gpu/vk/vk_fsr4.cpp, load): Windows shows a blocking
error box at every start ("... is not made to run on Windows or has an error") when a thread without
SEM_FAILCRITICALERRORS loads such a DLL. load() is cut from the file and built for Windows' names against stand-ins that
record the thread's error mode at the moment the library is opened:
- when the loader is opened, the thread's mode has SEM_FAILCRITICALERRORS (the load fails quietly, no box)
- the bits the thread's mode already had are kept
- a library that does not load is still refused: load() returns false and says FSR_NO_LIBRARY, as before
No game or GPU required.

python -I -B tests/test_fsr4_bad_dll_quiet.py [--cxx g++]
"""
RUN_ALL_ARGS = ["--cxx", "{cxx}"]

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))   # (python -I leaves the check's own folder off the path)
from srccut import block

DRIVER = r'''#undef _WIN32
#define _WIN32 1   // (Windows' branch of load(), on any OS: its calls are the stand-ins below, no windows.h)
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>
static int fails;
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); fails++; } } while (0)
static void logf(const char*, ...) {}

// (Windows, as far as load() uses it)
typedef void* HMODULE;
typedef unsigned long DWORD;
typedef unsigned int UINT;
enum : DWORD { INVALID_FILE_ATTRIBUTES = 0xffffffffu, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR = 0x100,
               LOAD_LIBRARY_SEARCH_DEFAULT_DIRS = 0x1000 };
enum : UINT { SEM_FAILCRITICALERRORS = 1, SEM_NOGPFAULTERRORBOX = 2 };
static UINT thread_mode;          // (this thread's error mode)
static int opens;                 // (LoadLibraryExA calls)
static UINT mode_at_open = ~0u;   // (the mode the first of them ran under)
static UINT GetThreadErrorMode() { return thread_mode; }
static int SetThreadErrorMode(UINT m, UINT* old) {
    if (old) *old = thread_mode;
    return thread_mode = m, 1;
}
[[maybe_unused]] static UINT SetErrorMode(UINT m) {   // (the process-wide call: this thread's mode too)
    const UINT old = thread_mode;
    return thread_mode = m, old;
}
static DWORD GetFileAttributesA(const char*) { return 0; }   // (the file is there)
static HMODULE LoadLibraryExA(const char*, void*, DWORD) {   // (and is not a library Windows can load)
    if (!opens++) mode_at_open = thread_mode;
    return nullptr;
}
static DWORD GetLastError() { return 193; }   // (ERROR_BAD_EXE_FORMAT)

// (the file's own names load() uses)
enum FsrWhy { FSR_OK, FSR_NO_LIBRARY, FSR_NO_MODEL };
static std::atomic<int> g_why{-1};
constexpr const char* kLoader = "amd_fidelityfx_loader_vk.dll";
struct Header { int type; };
struct ffxQueryDescGetVersions {
    Header header;
    int createDescType;
    void* device;
    uint64_t* outputCount;
    uint64_t* versionIds;
    const char** versionNames;
};
enum { FFX_API_RETURN_OK = 0, FFX_API_QUERY_DESC_TYPE_GET_VERSIONS = 1, FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE = 2 };
typedef int (*PfnFfxCreateContext)(void*, void*, void*);
typedef int (*PfnFfxDestroyContext)(void*, void*);
typedef int (*PfnFfxQuery)(void*, Header*);
typedef int (*PfnFfxDispatch)(void*, void*);
typedef int (*PfnFfxConfigure)(void*, void*);
typedef void* (*ProcAddr)(void*, const char*);
static void* vkGetDeviceProcAddr(void*, const char*) { return nullptr; }
struct VkDeviceContext { void* vkDevice; void* vkPhysicalDevice; ProcAddr vkDeviceProcAddr; };
static struct { void* device = nullptr; void* physical = nullptr; } dev;
struct Library {
    std::mutex mu;
    bool tried = false, ok = false;
    HMODULE lib = nullptr;
    PfnFfxCreateContext create = nullptr;
    PfnFfxDestroyContext destroy = nullptr;
    PfnFfxQuery query = nullptr;
    PfnFfxDispatch dispatch = nullptr;
    PfnFfxConfigure configure = nullptr;
    uint64_t version_id = 0;
    VkDeviceContext device_context{};
};
static Library& lib() {
    static Library l;
    return l;
}
static std::vector<std::string> library_dirs() { return {"C:\\game\\bin"}; }
static void* symbol(const char*) { return nullptr; }
namespace tune {
static bool on() { return false; }
static void prepare_device() {}
static void* device_proc(void*, const char*) { return nullptr; }
}  // namespace tune

/* LOAD */

int main() {
    thread_mode = SEM_NOGPFAULTERRORBOX;   // (a bit the thread had before)
    const bool ok = load();
    CHECK(opens == 1);
    CHECK(mode_at_open != ~0u && (mode_at_open & SEM_FAILCRITICALERRORS));   // (no error box for a DLL that can't load)
    CHECK(mode_at_open != ~0u && (mode_at_open & SEM_NOGPFAULTERRORBOX));    // (the thread's own bits kept)
    CHECK(!ok && g_why.load() == FSR_NO_LIBRARY);                            // (refused, as before)
    if (fails) return 1;
    std::puts("OK: a damaged FSR library is opened with Windows' error box off, and refused");
    return 0;
}
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cxx", default="g++")
    args = ap.parse_args()
    src = (ROOT / "gpu/vk/vk_fsr4.cpp").read_text(encoding="utf-8")
    load = block(src, "\nbool load() {")
    code = DRIVER.replace("/* LOAD */", load)
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp) / "t.cpp", Path(tmp) / "t.exe"
        cpp.write_text(code, encoding="utf-8")
        subprocess.run([args.cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
                        "-Wno-builtin-macro-redefined", str(cpp), "-o", str(exe)], check=True)
        r = subprocess.run([str(exe)])
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
