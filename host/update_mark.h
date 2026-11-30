/* (Willow Woods) Whether an update of this game folder was cut short: nx2/make_game.py's .willow-update. It doesn't look yet */
#pragma once
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
static inline int hos_update_unfinished(void) { return 0; }
