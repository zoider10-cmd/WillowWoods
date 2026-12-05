/* (Longshot 819a5967, by Stellarznith with YG and HumanBean; a8b2d8cd and 9046a8d7, by HumanBean) What plays each
   controller's vibration. Pure: no SDL, no state; host/pad_sdl.c decides with it and tests/test_vibration_pick.py
   compiles it.

   The game sends a value per side: a low and a high band, an amplitude and a frequency each. Each pad plays it one way:
     VIB_MOTORS     SDL's rumble, the bands mapped onto two motors (host/nn_hid.c's rumble_map): every pad SDL opens
     VIB_HD         the Switch pads' own HD rumble packets (host/hd_rumble.h): the bands as they are
     VIB_RH_DS_USB  RenHDrum (host/rumble_renhdrum.c): a DualSense on a cable, its voice coils through its own sound card
     VIB_RH_DS_BT   RenHDrum: a DualSense over Bluetooth, its voice coils through HID report 0x36 (0x32 without HD Haptics)
     VIB_RH_XBOX    RenHDrum: an Xbox One or Series pad's four motors, its triggers' too
     VIB_RH_STEAM   RenHDrum: a Steam Controller (2026)'s grips, HID report 0x88 (experimental in RenHDrum)

   (Willow Woods) There is no Vibration row: the Insert menu's Rumble strength at 0 is Off, anything else Auto, which plays
   the best a pad can do (vibration_pick below) and falls back as before where it can't (no renhdrum.dll beside the game,
   no sound card or HID device): a DualSense's motors, the others' motors. Unlike Longshot, a Switch pad keeps our own HD
   rumble (host/hd_rumble.h): RenHDrum's engine for it (Longshot's VIB_RH_SWITCH, with its USB refresh) is not taken.
   HOS_RUMBLE_BACKEND=hd keeps RenHDrum out, =motors plays the motors everywhere (Longshot's Basic). */
#pragma once
#include <stdlib.h>
#include <string.h>

enum { VIB_MODE_AUTO = 0, VIB_MODE_BASIC = 1, VIB_MODE_OFF = 2 };   /* (Longshot's Vibration row; here Off is a Rumble strength of 0) */
enum { VIB_FORCE_AUTO = 0, VIB_FORCE_MOTORS, VIB_FORCE_HD, VIB_FORCE_RENHDRUM };   /* HOS_RUMBLE_BACKEND */
enum { VIB_PAD_OTHER = 0, VIB_PAD_DUALSENSE, VIB_PAD_XBOX, VIB_PAD_SWITCH, VIB_PAD_STEAM };
enum { VIB_NONE = 0, VIB_MOTORS, VIB_HD, VIB_RH_DS_USB, VIB_RH_DS_BT, VIB_RH_XBOX, VIB_RH_STEAM };
/* A Steam Controller (2026) by its USB ids (Valve's 0x28de): 0x1302 on a cable, 0x1303 Bluetooth, 0x1304 its dongle */
enum { VIB_STEAM_VENDOR = 0x28de, VIB_STEAM_CABLE = 0x1302, VIB_STEAM_BLUETOOTH = 0x1303, VIB_STEAM_DONGLE = 0x1304 };
static inline int vibration_steam_2026(unsigned vendor, unsigned product) {
    return vendor == VIB_STEAM_VENDOR && product >= VIB_STEAM_CABLE && product <= VIB_STEAM_DONGLE;
}

/* HOS_RUMBLE_BACKEND: unset or auto, motors, hd, renhdrum (anything else: auto) */
static inline int vibration_force(const char *env) {
    if (!env || !*env) return VIB_FORCE_AUTO;
    if (!strcmp(env, "motors")) return VIB_FORCE_MOTORS;
    if (!strcmp(env, "hd")) return VIB_FORCE_HD;
    if (!strcmp(env, "renhdrum")) return VIB_FORCE_RENHDRUM;
    return VIB_FORCE_AUTO;
}

/* A pad, from SDL's type for it (sdl: 2 or 3, whose numbers differ), its name and its USB ids: a DualSense or DualSense
   Edge, an Xbox One or Series pad (an Xbox 360 pad has no trigger motors: it is any other pad here), a Switch Pro
   Controller or Joy-Con, a Steam Controller (2026) (by its ids: Steam's stand-in pad for it has others). A DualShock 4 is
   Sony's too, but its sound card is two channels and it has no voice coils: another pad. */
static inline int vibration_pad_kind(int sdl, int type, const char *name, unsigned vendor, unsigned product) {
    if (vibration_steam_2026(vendor, product)) return VIB_PAD_STEAM;
    if (sdl == 3) {   /* SDL_GamepadType: 3 XBOXONE, 6 PS5, 7 to 10 Switch Pro and Joy-Cons */
        if (type == 6) return VIB_PAD_DUALSENSE;
        if (type == 3) return VIB_PAD_XBOX;
        if (type >= 7 && type <= 10) return VIB_PAD_SWITCH;
    } else if (sdl == 2) {   /* SDL_GameControllerType: 2 XBOXONE, 7 PS5, 5 Switch Pro, 11 to 13 Joy-Cons */
        if (type == 7) return VIB_PAD_DUALSENSE;
        if (type == 2) return VIB_PAD_XBOX;
        if (type == 5 || (type >= 11 && type <= 13)) return VIB_PAD_SWITCH;
    }
    if (name && strstr(name, "DualSense")) return VIB_PAD_DUALSENSE;   /* (an SDL without the type) */
    return VIB_PAD_OTHER;
}

/* What plays a pad. mode: the Vibration row; force: HOS_RUMBLE_BACKEND; kind: vibration_pad_kind; wireless: 1 Bluetooth,
   0 a cable, -1 SDL cannot say; hd: the pad takes our HD rumble (a Switch pad, an SDL with the effect call); rh: RenHDrum
   is loaded (never with HOS_RUMBLE_BACKEND=hd or motors); ds_usb: a DualSense's four-channel sound card is there; hid:
   the pad's HID device can be written (a DualSense's over Bluetooth, a Steam Controller's). */
static inline int vibration_pick(int mode, int force, int kind, int wireless, int hd, int rh, int ds_usb, int hid) {
    if (mode == VIB_MODE_OFF) return VIB_NONE;
    if (mode == VIB_MODE_BASIC || force == VIB_FORCE_MOTORS) return VIB_MOTORS;
    switch (kind) {
    case VIB_PAD_DUALSENSE:
        if (rh && wireless != 1 && ds_usb) return VIB_RH_DS_USB;   /* (its sound card is there: it is on a cable) */
        /* (Bluetooth: its HID device. =renhdrum takes it where SDL can't say how it is connected, too) */
        if (rh && hid && (wireless == 1 || (wireless < 0 && force == VIB_FORCE_RENHDRUM))) return VIB_RH_DS_BT;
        return VIB_MOTORS;
    case VIB_PAD_XBOX: return rh ? VIB_RH_XBOX : VIB_MOTORS;
    case VIB_PAD_SWITCH: return hd ? VIB_HD : VIB_MOTORS;   /* (Willow Woods: our own HD rumble, never RenHDrum's) */
    case VIB_PAD_STEAM: return rh && hid ? VIB_RH_STEAM : VIB_MOTORS;
    default: return VIB_MOTORS;
    }
}

/* The Vibration strength (percent, 100 the game's own) as a gain on samples or motor speeds: 0 to 2 */
static inline float vibration_gain(int percent) {
    if (percent <= 0) return 0.0f;
    return percent >= 200 ? 2.0f : (float)percent / 100.0f;
}
