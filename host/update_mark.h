/* (Willow Woods) Whether an update of this game folder was cut short. nx2/make_game.py makes .willow-update in the folder
   before it swaps the first new file in, and takes it away when all of them are. The game's program is that first file, so a
   folder with old and new files has a program that looks here, whatever starts it: an older launcher, a starter, the player.
   The folder is found from the program alone (its own folder, or the one above a "bin"), not as hos_paths.h does it:
   that needs image.bin, which may be missing then. Anything of that name counts, a link to nothing too.
   tests/test_update_mark_game.py */
#pragma once
#include <stdlib.h>
#include <string.h>

#define HOS_UPDATE_UNFINISHED "An update of this game didn't finish, so some of its files may be old and some new.\n\n" \
                              "Keep the game folder as it is, with your saves. Update the game again to finish it."

/* A game without a window (HOS_HEADLESS): nobody may be there to close a message */
static inline int hos_update_headless(void) {
    const char *headless = getenv("HOS_HEADLESS");
    return headless && *headless && strcmp(headless, "0");
}

#ifdef _WIN32
#include <wchar.h>
#include <windows.h>

static inline int hos_update_unfinished(void) {
    static const wchar_t mark[] = L".willow-update";
    static wchar_t path[32768 + 16];
    const DWORD n = GetModuleFileNameW(NULL, path, 32768);
    if (!n || n >= 32768) return 0;
    wchar_t *end = path + n;
    while (end > path && end[-1] != L'\\' && end[-1] != L'/') end--;
    if (end == path) return 0;
    memcpy(end, mark, sizeof mark);
    if (GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES) return 1;
    if (end - path < 5 || _wcsnicmp(end - 4, L"bin", 3) != 0 || (end[-5] != L'\\' && end[-5] != L'/')) return 0;
    memcpy(end - 4, mark, sizeof mark);
    return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES;
}
#else
#include <fcntl.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>

/* This program's path in path (cap bytes; its name may end in " (deleted)"), 0 when it isn't known; *replaced: its file has been replaced or deleted since */
static inline int hos_update_program(char *path, size_t cap, int *replaced) {
    static const char gone[] = " (deleted)";
    const ssize_t n = readlink("/proc/self/exe", path, cap - 1);
    if (n <= 0 || (size_t)n >= cap - 1) return 0;
    path[n] = 0;
    const size_t tail = sizeof gone - 1;
    *replaced = (size_t)n > tail && !strcmp(path + n - tail, gone);
    return 1;
}

static inline int hos_update_unfinished(void) {
    static const char mark[] = ".willow-update";
    char path[8192 + 16];
    int replaced;
    struct stat st;
    if (!hos_update_program(path, 8192, &replaced)) return 0;
    char *end = strrchr(path, '/');
    if (!end) return 0;
    end++;
    memcpy(end, mark, sizeof mark);
    if (!lstat(path, &st)) return 1;
    if (end - path < 5 || memcmp(end - 5, "/bin/", 5) != 0) return 0;
    memcpy(end - 4, mark, sizeof mark);
    return !lstat(path, &st);
}

/* This program's file has been replaced or deleted: started again, it would be the old one, with new files */
static inline int hos_update_replaced(void) {
    char path[8192];
    int replaced = 0;
    return hos_update_program(path, sizeof path, &replaced) && replaced;
}
#endif
