// Mako Launcher (Ocarina of Time PC recompile, by sharkiix; based on Hookshot, GPL-3). The window players open first: update
// check (the same GitHub release and graphics patch rules as host/hos_update.c), the game's settings (hookshot_options.ini, the
// Insert menu's file), the fix switches (AMD fixes, basic controller mode) (hookshot_env.txt, read by the game at start), language, saves folders, and PLAY.
// It sits beside the game's exe. One window drawn by hand (no stock controls): a dark navy theme taken from the shark logo,
// animated light streaks and bubbles, hover fades. Built with the .NET Framework's own csc (C# 5, nothing to install): build.ps1.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Globalization;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("Willow Woods Launcher")]
[assembly: System.Reflection.AssemblyProduct("Willow Woods")]
[assembly: System.Reflection.AssemblyCompany("sharkiix")]
[assembly: System.Reflection.AssemblyVersion("3.3.0.0")]

// A seed's ID, as gpu/vk/oot_rando.h makes and reads it (oot_rando_id, oot_rando_from_id): 15 characters, XXXXX-XXXXX-XXXXX,
// of the seed's random part and every setting, with a checksum. Bits, low first: the format's version 4, the random part 31,
// 16 settings of 2 bits in the table's order, the checksum 8. And the longer one, 20 characters, made only when a setting
// past the sixteenth is set: the version 2, the random part 31, 28 settings of 2 bits, a bit that is 0, the checksum 8.
// And 25 characters, made only when a setting past the 28th is set: the version 3, the random part 31, 41 settings of 2
// bits, the checksum 8. And the longest, 30 characters (2026-11-22, the 25's being full), made only when a setting past
// the 41st is set: the version 4, the random part 31, 53 settings of 2 bits, a bit that is 0, the checksum 8.
// And 35 characters (2026-11-27, the 30's being full), made only when a setting past the 53rd is set: the version 5,
// the random part 31, 66 settings of 2 bits, the checksum 8.
static class RandoId {
    const string Alphabet = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";
    const int Bits = 75, Check = 8, Slots = 16, FormatVersion = 1;
    const int LongBits = 100, LongSlots = 28, LongVersion = 2;
    const int XlBits = 125, XlSlots = 41, XlVersion = 3;
    const int XxlBits = 150, XxlSlots = 53, XxlVersion = 4;
    const int X3lBits = 175, X3lSlots = 66, X3lVersion = 5;
    static int FormBits(int form) { return form == 4 ? X3lBits : form == 3 ? XxlBits : form == 2 ? XlBits : form == 1 ? LongBits : Bits; }
    static int FormSlots(int form) { return form == 4 ? X3lSlots : form == 3 ? XxlSlots : form == 2 ? XlSlots : form == 1 ? LongSlots : Slots; }
    static int FormVersion(int form) { return form == 4 ? X3lVersion : form == 3 ? XxlVersion : form == 2 ? XlVersion : form == 1 ? LongVersion : FormatVersion; }

    static void Put(byte[] bits, ref int n, uint value, int width) { for (int i = 0; i < width; i++) bits[n++] = (byte)(value >> i & 1); }
    static uint Get(byte[] bits, ref int n, int width) { uint v = 0; for (int i = 0; i < width; i++) v |= (uint)bits[n++] << i; return v; }
    static uint Sum(byte[] bits, int total) {   // (FNV-1a over the bits before the checksum, folded to its width)
        uint h = 0x811c9dc5u;
        unchecked { for (int i = 0; i < total - Check; i++) h = (h ^ bits[i]) * 0x01000193u; }
        return (h ^ h >> 8 ^ h >> 16 ^ h >> 24) & ((1u << Check) - 1);
    }
    // (how many choices each setting has, in the table's order: the page's rows. A setting of more than 4 choices takes two
    //  slots of 2 bits, its low bits in the first, as gpu/vk/oot_rando.h oot_rando_width: Triforce Hunt's two, 2026-12-03)
    static int[] counts;
    static int[] Counts {
        get {
            if (counts == null) {
                var c = new int[LauncherForm.RandoRows.Length - 1];
                for (int i = 1; i < LauncherForm.RandoRows.Length; i++) c[i - 1] = ((string[])LauncherForm.RandoRows[i][2]).Length;
                counts = c;
            }
            return counts;
        }
    }
    static int Width(int[] of, int i) { return i < of.Length && of[i] > 4 ? 2 : 1; }
    // (the slots of the settings' choices: one out of its setting's range is the game's own)
    static uint[] SlotsOf(int[] choices) {
        var of = Counts;
        var slots = new List<uint>();
        for (int i = 0; i < of.Length; i++) {
            uint v = i < choices.Length && choices[i] > 0 && choices[i] < of[i] ? (uint)choices[i] : 0;
            for (int k = 0; k < Width(of, i); k++) slots.Add(v >> (2 * k) & 3);
        }
        return slots.ToArray();
    }
    static uint Choice(uint[] slots, int i) { return i < slots.Length ? slots[i] : 0; }

    public static string Make(int seed, int[] settings) {
        var choices = SlotsOf(settings);
        bool longer = false;
        for (int i = Slots; i < LongSlots; i++) longer |= Choice(choices, i) != 0;
        bool xl = false, xxl = false;
        for (int i = LongSlots; i < XlSlots; i++) xl |= Choice(choices, i) != 0;
        for (int i = XlSlots; i < XxlSlots; i++) xxl |= Choice(choices, i) != 0;
        bool x3l = false;
        for (int i = XxlSlots; i < X3lSlots; i++) x3l |= Choice(choices, i) != 0;
        return Make(seed, settings, x3l ? 4 : xxl ? 3 : xl ? 2 : longer ? 1 : 0);
    }

    // (longer: the 20 characters, which hold the settings past the sixteenth; else the 15)
    public static string Make(int seed, int[] choices, bool longer) { return Make(seed, choices, longer ? 1 : 0); }

    // (form 0: the 15 characters, 1: the 20, 2: the 25, which hold the settings past the 28th, 3: the 30, past the 41st)
    public static string Make(int seed, int[] settings, int form) {
        var choices = SlotsOf(settings);
        int total = FormBits(form);
        var bits = new byte[total];
        int n = 0;
        Put(bits, ref n, (uint)FormVersion(form), 4);
        Put(bits, ref n, (uint)seed & 0x7fffffffu, 31);
        for (int i = 0; i < FormSlots(form); i++) Put(bits, ref n, Choice(choices, i), 2);
        n = total - Check;   // (the longer one's bit before the checksum stays 0)
        Put(bits, ref n, Sum(bits, total), Check);
        var sb = new StringBuilder();
        for (int c = 0; c < total / 5; c++) {
            int at = c * 5;
            if (c > 0 && c % 5 == 0) sb.Append('-');
            sb.Append(Alphabet[(int)Get(bits, ref at, 5)]);
        }
        return sb.ToString();
    }

    // (null and the seed and its choices, or what is wrong with the text. counts: how many choices each setting has)
    public static string Read(string text, int[] counts, out int seed, out int[] choices) {
        seed = 0; choices = new int[counts.Length];
        var bits = new byte[X3lBits];
        int n = 0;
        foreach (char raw in text) {
            char ch = char.ToUpperInvariant(raw);
            if (ch == '-' || ch == ' ' || ch == '\t' || ch == '\r' || ch == '\n') continue;
            if (ch == 'O') ch = '0';
            if (ch == 'I' || ch == 'L') ch = '1';
            int at = Alphabet.IndexOf(ch);
            if (at < 0) return "it has a character no seed ID has";
            if (n == X3lBits) return "it is too long (a seed ID has 15, 20, 25, 30 or 35 characters)";
            Put(bits, ref n, (uint)at, 5);
        }
        if (n < Bits) return "it is too short (a seed ID has 15, 20, 25, 30 or 35 characters)";
        if (n != Bits && n != LongBits && n != XlBits && n != XxlBits && n != X3lBits) return "it is not as long as a seed ID is (15, 20, 25, 30 or 35 characters)";
        int total = n;
        int form = n == X3lBits ? 4 : n == XxlBits ? 3 : n == XlBits ? 2 : n == LongBits ? 1 : 0;
        bool longer = form == 1 || form == 3;   // (a spare bit before the checksum, 0)
        n = total - Check;
        if (Get(bits, ref n, Check) != Sum(bits, total)) return "a typo? Its checksum does not match";
        n = 0;
        if (Get(bits, ref n, 4) != (uint)FormVersion(form)) return "it is from another version of the randomizer";
        seed = (int)Get(bits, ref n, 31);
        var slot = new int[FormSlots(form)];
        for (int i = 0; i < slot.Length; i++) slot[i] = (int)Get(bits, ref n, 2);
        int first = 0;
        for (int i = 0; i < counts.Length; first += Width(counts, i), i++) {   // (a setting's slots this form has not: 0)
            int v = 0;
            for (int k = 0; k < Width(counts, i); k++)
                if (first + k < slot.Length) v |= slot[first + k] << (2 * k);
            if (v >= counts[i]) return "it has a setting this version does not have";
            choices[i] = v;
        }
        for (int i = first; i < slot.Length; i++)   // (a slot no setting of the table has)
            if (slot[i] != 0) return "it has a setting this version does not have";
        if (longer && Get(bits, ref n, 1) != 0) return "it has a setting this version does not have";
        return null;
    }
}

// ---- the saves to play ----
// The game has one save folder a game (user\save, user\save_rando, user\save_mq) and its load menu lists one save of the
// player's own and five it makes itself. A save here is that whole folder under a name: the one being played is in the
// game's folder, the others wait in <game folder>\user\save_slots\<save folder>\<name>. Choosing another moves the one
// played out to its name and the chosen one in, so each keeps its own progress. There are ten to begin with, "Save 1"
// to "Save 10": the first is the saves the player had, the others are empty (a new game), and nothing is moved or
// written until another is chosen. An empty one of those is a slot without a name ("Slot 3: empty"), and is given one
// when it is first played (SaveNameForm); more can be made, with a name, beyond the ten.
// <game folder>\user\save_slots\<save folder>.txt: the name being played, then every name in its order; one of the
// ten slots there are to begin with has its number before its name ("3|Zelda"), so that deleting it makes it slot 3,
// empty, again (a list written before that has no numbers: a slot still named "Save 3" is slot 3).
// The randomizer's record of the checks collected (rando\collected.txt) goes with its save, and so does its seed: the
// randomizer's settings (the options file's rando_ lines but the switch) and the seed's files (mods\rando-seed) are
// kept for each of the randomizer's saves in <game folder>\user\save_slots\seeds, so that two saves made on two
// seeds are each played on its own. A save's seed is the one it was last played on: it is kept when Play is pressed,
// not when another save is chosen (a new seed made for the next save, while this one was still the one in the game,
// became this one's: seen in play). A save without one yet takes the seed there is. tests/test_save_slots.py
public static class SaveSlots {
    public const string Folder = "save_slots";
    public const string First = "Save 1";
    public const int Defaults = 10;

    public static string Root(string dir, string saveFolder) { return Path.Combine(dir, "user", Folder, saveFolder); }
    static string ListFile(string dir, string saveFolder) { return Path.Combine(dir, "user", Folder, saveFolder + ".txt"); }

    static bool Same(string a, string b) { return string.Equals(a, b, StringComparison.OrdinalIgnoreCase); }
    static bool Has(List<string> names, string name) { return names.Exists(n => Same(n, name)); }

    // (every save's name in its order; out: the one being played)
    public static List<string> Names(string dir, string saveFolder, out string current) {
        var names = new List<string>();
        current = null;
        bool listed = false;
        try {
            string[] lines = File.ReadAllLines(ListFile(dir, saveFolder));
            for (int i = 0; i < lines.Length; i++) {
                string n = SaveCopies.Clean(i == 0 ? lines[i] : lines[i].Substring(lines[i].IndexOf('|') + 1));   // (a slot's number is before its name)
                if (n.Length == 0) continue;
                listed = true;
                if (i == 0) current = n;
                else if (!Has(names, n)) names.Add(n);
            }
        } catch { }
        // (with no list yet there are ten, "Save 1" to "Save 10": the first is the saves in the game, the others are empty)
        if (!listed) { current = First; for (int i = 1; i <= Defaults; i++) names.Add("Save " + i); }
        // (a save waiting in its folder that the list forgot is still a save)
        try {
            foreach (string d in Directory.GetDirectories(Root(dir, saveFolder))) {
                string n = Path.GetFileName(d);
                if (n == SaveCopies.Clean(n) && !Has(names, n)) names.Add(n);
            }
        } catch { }
        if (current == null || !Has(names, current)) {
            if (current == null) current = names.Count > 0 && !Directory.Exists(Path.Combine(Root(dir, saveFolder), names[0])) ? names[0] : First;
            if (!Has(names, current)) names.Insert(0, current);
        }
        return names;
    }
    public static string Current(string dir, string saveFolder) { string c; Names(dir, saveFolder, out c); return c; }
    public static List<string> Names(string dir, string saveFolder) { string c; return Names(dir, saveFolder, out c); }

    // ---- the randomizer's seed of a save ----
    // <game folder>\user\save_slots\seeds\<name>.txt: the options file's rando_ lines (not rando_on: the game played is
    // the launcher's choice); <name>\: the seed's files, mods\rando-seed as it was.
    const string Rando = "save_rando";
    static string SeedRoot(string dir) { return Path.Combine(dir, "user", Folder, "seeds"); }
    static string OptionsFile(string dir) { return Path.Combine(dir, "hookshot_options.ini"); }
    static string SeedMod(string dir) { return Path.Combine(dir, "mods", "rando-seed"); }
    static bool SeedLine(string line) { return line.StartsWith("rando_") && !line.StartsWith("rando_on="); }

    static List<string> SeedLines(string dir) {
        var lines = new List<string>();
        try { foreach (string l in File.ReadAllLines(OptionsFile(dir))) if (SeedLine(l)) lines.Add(l.Trim()); } catch { }
        return lines;
    }

    static List<string> ReadSeedLines(string dir) {
        var lines = new List<string>();
        if (File.Exists(OptionsFile(dir))) foreach (string l in File.ReadAllLines(OptionsFile(dir))) if (SeedLine(l)) lines.Add(l.Trim());
        return lines;
    }

    // Nothing more is changed: the game is open, or an update has begun. Asked after each question and right before each
    // change (one opened between this and the change isn't seen). builder/linux/willow_play.py check_closed is the same
    public class NotNow : IOException { public NotNow(string message) : base(message) { } }
    public static Func<bool> GameOpen = LauncherForm.GameRunning;   // (a check puts its own here)
    public static void CheckClosed(string dir) {
        if (UpdateState.Unfinished(dir)) throw new NotNow(UpdateState.Says);
        if (GameOpen()) throw new NotNow(Fork.Name + " is open, so nothing more was changed. Close it, then try again.");
    }

    static void FilesIn(string top, string under, List<string> found) {
        foreach (string f in Directory.GetFiles(Path.Combine(top, under))) found.Add(Path.Combine(under, Path.GetFileName(f)));
        foreach (string d in Directory.GetDirectories(Path.Combine(top, under))) FilesIn(top, Path.Combine(under, Path.GetFileName(d)), found);
    }
    static List<string> FilesIn(string top) {
        var found = new List<string>();
        FilesIn(top, "", found);
        found.Sort(StringComparer.Ordinal);
        return found;
    }
    static int Fill(Stream from, byte[] to) {
        int had = 0, got;
        while (had < to.Length && (got = from.Read(to, had, to.Length - had)) > 0) had += got;
        return had;
    }
    static bool SameFile(string a, string b) {
        if (new FileInfo(a).Length != new FileInfo(b).Length) return false;
        byte[] x = new byte[65536], y = new byte[65536];
        using (var one = File.OpenRead(a)) using (var two = File.OpenRead(b))
            while (true) {
                int n = Fill(one, x);
                if (n != Fill(two, y)) return false;
                if (n == 0) return true;
                for (int i = 0; i < n; i++) if (x[i] != y[i]) return false;
            }
    }
    // whether two folders hold the same files, each with the same bytes
    public static bool SameTree(string a, string b) {
        try {
            List<string> files = FilesIn(a), others = FilesIn(b);
            if (files.Count != others.Count) return false;
            for (int i = 0; i < files.Count; i++)
                if (files[i] != others[i] || !SameFile(Path.Combine(a, files[i]), Path.Combine(b, files[i]))) return false;
            return true;
        } catch { return false; }
    }
    // `to` made a copy of `from`, read again to check it, and on the drive. (The copy's files can have been read-only ones)
    static void SafeCopy(string from, string to) {
        SaveCopies.CopyTree(from, to);
        if (!SameTree(from, to)) throw new IOException("The copy of " + from + " isn't the same as it, so it isn't used.");
        SaveBackup.Flush(FilesIn(to).ConvertAll(f => Path.Combine(to, f)));
    }

    // where to's new copy is made, where the old one waits, and where that is then taken away: on its own drive, with names no
    // save has. In mods\ they start with a dot: the game loads every other folder there as a mod (host/mods.c)
    public static string Stage(string dir) { return Path.Combine(dir, "user", "willow_stage"); }
    // a seed's folder that is safe elsewhere taken away, under a name that says so first: half of one is never set aside
    public static void TakeAway(string dir, string path) {
        string gone = SwapNames(dir, SeedMod(dir))[2];
        RemoveTree(gone);
        Directory.Move(path, gone);
        RemoveTree(gone);
    }
    static string[] SwapNames(string dir, string to) {
        if (to == SeedMod(dir)) return new[] { Path.Combine(dir, "mods", ".n"), Path.Combine(dir, "mods", ".o"), Path.Combine(dir, "mods", ".d") };
        string slots = Path.Combine(dir, "user", Folder);
        return new[] { Path.Combine(slots, ".n"), Path.Combine(slots, ".o", Path.GetFileName(to)), Path.Combine(slots, ".d") };
    }
    // Whether anything says that there is a save of that name: the list, its saves that wait, or its seed's settings. It
    // throws when that can't be read. builder/linux/willow_play.py is_save is the same
    static bool IsSave(string dir, string name) {
        string list = ListFile(dir, Rando), seed = Path.Combine(SeedRoot(dir), name) + ".txt", waits = Path.Combine(Root(dir, Rando), name);
        if (File.Exists(list)) foreach (string l in File.ReadAllLines(list)) if (Same(l.Substring(l.LastIndexOf('|') + 1).Trim(), name)) return true;
        return File.Exists(seed) || File.Exists(seed + ".was") || Directory.Exists(waits) || File.Exists(waits + ".collected.txt");
    }
    // Where SeedSet lets a save's old kept files wait while it writes the new settings. A stop or a held file can leave them
    // there beside settings that aren't theirs, so they are the save's only when they fit those (SeedFind)
    static string NewSeedsOld(string dir, string name) { return Path.Combine(dir, "user", Folder, ".g", name); }
    // where an old one that a stop left can be: where it waits now, and for a kept one X.old (until 2026-11-30), when that is no save's
    static List<string> OldLeft(string dir, string to) {
        var found = new List<string> { SwapNames(dir, to)[1] };
        if (to != SeedMod(dir) && !IsSave(dir, Path.GetFileName(to) + ".old")) found.Add(to + ".old");
        return found;
    }
    // `to` made a copy of `from` (null: taken away), as builder/linux/willow_play.py replace_tree: the copy is whole before
    // the old one goes. then() is run with the new one in place; when that or anything before it fails, the old one comes
    // back. An old one that a stop left is never lost
    static void ReplaceTree(string dir, string from, string to, Action then) {
        string[] names = SwapNames(dir, to);
        string part = names[0], old = names[1], gone = names[2];
        var lefts = OldLeft(dir, to);
        foreach (string left in lefts) {
            if (!Directory.Exists(to) && Directory.Exists(left)) {   // (stopped between the two moves below)
                Directory.CreateDirectory(Path.GetDirectoryName(to));
                Directory.Move(left, to);
            }
            if (Directory.Exists(left)) Protect(dir, left, "It was left by a change that was stopped.", null, true);
        }
        RemoveTree(part);   // (ours: a copy that isn't finished, and one that was replaced or is kept elsewhere)
        RemoveTree(gone);
        foreach (string left in lefts) if (Directory.Exists(left)) { Directory.Move(left, gone); RemoveTree(gone); }
        bool had = false, placed = false;
        try {
            if (from != null) {
                Directory.CreateDirectory(Path.GetDirectoryName(to));
                Directory.CreateDirectory(Path.GetDirectoryName(part));
                SafeCopy(from, part);
            }
            Directory.CreateDirectory(Path.GetDirectoryName(old));
            CheckClosed(dir);
            if (Directory.Exists(to)) { Directory.Move(to, old); had = true; }
            if (from != null) { Directory.Move(part, to); placed = true; }
            if (then != null) then();
        } catch {
            if (placed) Directory.Move(to, part);
            if (had) Directory.Move(old, to);
            try { RemoveTree(part); } catch { }   // (it takes room, on a drive that may be full)
            throw;
        }
        try { if (had) { Directory.Move(old, gone); RemoveTree(gone); } } catch { }
    }

    // the seeds set aside, numbered: each with its settings and why. Nothing here ever takes one away
    public static string AsideRoot(string dir) { return Path.Combine(dir, "user", "willow_seeds_set_aside"); }
    static bool Number(string name) { int n; return int.TryParse(name, NumberStyles.None, CultureInfo.InvariantCulture, out n); }
    // every seed kept for a save, and every one set aside
    static List<string> KeptCopies(string dir) {
        var found = new List<string>();
        if (Directory.Exists(SeedRoot(dir)))
            foreach (string d in Directory.GetDirectories(SeedRoot(dir))) if (File.Exists(d + ".txt")) found.Add(d);
        if (Directory.Exists(AsideRoot(dir)))
            foreach (string d in Directory.GetDirectories(AsideRoot(dir))) if (Number(Path.GetFileName(d))) found.Add(Path.Combine(d, "seed"));
        return found;
    }
    // It throws when a seed's list or stamp is there but can't be read: it may be whole (SeedWhole says not, then).
    // builder/linux/willow_play.py must_read is the same
    static void MustRead(string files) {
        foreach (string name in new[] { "rando_manifest.txt", "rando_stamp.txt" }) {
            string path = Path.Combine(files, name);
            if (Directory.Exists(path)) continue;
            try { File.ReadAllBytes(path); }
            catch (FileNotFoundException) { }
            catch (DirectoryNotFoundException) { }
        }
    }
    // The seed in files copied aside, when it is whole (half: whatever is there) and no kept or set aside one is the very same.
    // The folder of such a copy, null when there is nothing to protect. It throws when it isn't safe: then it must stay.
    // builder/linux/willow_play.py protect is the same
    static string Protect(string dir, string files, string why, IEnumerable<string> lines, bool half) {
        if (!half && SeedWhole(files).Length == 0) {
            MustRead(files);
            if (SeedWhole(files).Length == 0) return null;   // (again: it may be that it couldn't be read the first time alone)
        }
        if (half && !HasFiles(files)) return null;
        foreach (string copy in KeptCopies(dir)) if (!Same(Path.GetFullPath(copy), Path.GetFullPath(files)) && SameTree(files, copy)) return copy;
        CheckClosed(dir);
        string root = AsideRoot(dir), part = Path.Combine(root, ".n");
        Directory.CreateDirectory(root);
        RemoveTree(part);   // (ours, from a run that was stopped: never finished)
        string there;
        try {
            SafeCopy(files, Path.Combine(part, "seed"));
            WriteWhole(Path.Combine(part, "settings.txt"), new List<string>(lines ?? ReadSeedLines(dir)).ToArray());
            WriteWhole(Path.Combine(part, "why.txt"), new[] { why, "It was in: " + files.Substring(dir.TrimEnd('\\').Length + 1) });
            int last = 0;
            foreach (string d in Directory.GetDirectories(root))
                if (Number(Path.GetFileName(d))) last = Math.Max(last, int.Parse(Path.GetFileName(d), CultureInfo.InvariantCulture));
            there = Path.Combine(root, (last + 1).ToString("0000", CultureInfo.InvariantCulture));
            Directory.Move(part, there);
        } catch {
            try { RemoveTree(part); } catch { }
            throw;
        }
        return Path.Combine(there, "seed");
    }

    // a folder taken away, its read-only files too; a link to one (a junction), the link alone
    public static void RemoveTree(string path) {
        if (!Directory.Exists(path)) return;
        if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0) {
            Directory.Delete(path, false);
            return;
        }
        foreach (string f in Directory.GetFiles(path)) {
            File.SetAttributes(f, FileAttributes.Normal);
            File.Delete(f);
        }
        foreach (string d in Directory.GetDirectories(path)) RemoveTree(d);
        Directory.Delete(path, false);
    }
    // (whole, or as it was. Windows can fail between its two renames: then the old one is under the backup's name)
    public static void WriteWhole(string path, string[] lines) {
        string part = path + ".part", back = path + ".back";
        try {
            File.WriteAllLines(part, lines, new UTF8Encoding(false));
            if (!File.Exists(path)) {
                File.Move(part, path);
                return;
            }
            if (File.Exists(back)) File.Delete(back);
            File.Replace(part, path, back);
        } catch {
            if (!File.Exists(path) && File.Exists(back)) File.Move(back, path);
            try { if (File.Exists(path) && File.Exists(part)) File.Delete(part); } catch { }   // (it takes room; never the backup)
            throw;
        }
        try { File.Delete(back); } catch { }
    }
    static void MoveFolder(string from, string to, List<Action> undo) {
        Directory.Move(from, to);
        undo.Add(delegate { Directory.Move(to, from); });   // (neither this nor File.Move ever goes over what is there)
    }
    static void MoveFile(string from, string to, List<Action> undo) {
        File.Move(from, to);
        undo.Add(delegate { File.Move(to, from); });
    }
    // every step back, the last first, whichever fails. false: not all is back
    static bool UndoAll(List<Action> undo) {
        bool all = true;
        for (int i = undo.Count - 1; i >= 0; i--) { try { undo[i](); } catch { all = false; } }
        return all;
    }

    // there only while a save is changed for another (builder/linux/willow_play.py's too): nothing is played or changed then
    public static string Switching(string dir) { return Path.Combine(dir, "user", "willow_switching.txt"); }
    public static string Stopped(string dir) {
        return !File.Exists(Switching(dir)) ? null : "Changing the save was cut short, so nothing was changed: the saves may be in the wrong places.\n\n" +
            "Choose Play to see whether it can be undone. Until then, keep the game folder as it is, with all its saves.";
    }

    // Whether a seed's files are all there (its stamp, its list, and each file on that), and are the seed of these settings.
    // builder/linux/willow_play.py seed_ok is the same. An older launcher's copies could stop part way
    public static bool SeedOk(string files, IEnumerable<string> lines) {
        // (and its Chests: with those off, there is none)
        string stamp = SeedWhole(files);
        long number, chests;
        return StampSays(stamp, "seed", out number) && number == Setting(lines, "rando_seed") &&
               (!StampSays(stamp, "chests", out chests) || chests == Setting(lines, "rando_chests"));
    }
    // the first line of a seed's stamp when its files are all there, else ""
    public static string SeedWhole(string files) {
        try {
            int listed = 0;
            foreach (string l in File.ReadAllLines(Path.Combine(files, "rando_manifest.txt"))) {
                if (l.Trim().Length == 0) continue;
                listed++;
                var f = new FileInfo(Path.Combine(files, l.Trim().Replace('/', '\\')));
                if (!f.Exists || f.Length == 0) return "";
            }
            string[] stamp = File.ReadAllLines(Path.Combine(files, "rando_stamp.txt"));
            return listed > 0 && stamp.Length > 0 ? stamp[0] : "";
        } catch { return ""; }
    }
    static bool StampSays(string stamp, string word, out long value) {
        Match m = Regex.Match(stamp, @"\b" + word + @" (-?\d+)\b");
        value = 0;
        return m.Success && long.TryParse(m.Groups[1].Value, out value);
    }
    static long Setting(IEnumerable<string> lines, string key) {
        long value = 0;
        foreach (string l in lines) {
            int eq = l.IndexOf('=');
            if (eq > 0 && l.Substring(0, eq).Trim() == key && !long.TryParse(l.Substring(eq + 1).Trim(), out value)) return long.MinValue;   // (no seed has it)
        }
        return value;
    }
    // (a stamp's words for settings that move no item, on its first line in older seeds: tools/rando/rando_seed.py QOL_STAMP)
    static readonly Regex QolWords = new Regex(@" intro skipped| talks skipped| rupees \d+| skulltulas by day| scrubs cheap");
    static string NoQol(string stamp) { return QolWords.Replace(stamp, "").Trim(); }
    static string StampSettings(string stamp) { return Regex.Replace(NoQol(stamp), @"^placement \d+ ", "").Trim(); }

    // Whether the save's kept seed is whole, its files taken from the seed there is when they aren't and that is surely the same
    // one: its number, Chests and Dungeon keys are the kept settings', the stamp is the same when the copy still has one, and
    // the copy's own list is there, with no item, door or boss elsewhere. With no list it can't be told. The kept settings
    // stay. builder/linux/willow_play.py seed_repair is the same
    public static bool SeedRepair(string dir, string name) {
        if (KeptOk(dir, name)) return true;
        string text, files, own = "";
        SeedFind(dir, name, out text, out files);
        string[] lines = KeptLines(dir, name);
        string mod = LiveFind(dir), stamp = SeedWhole(mod), kept = Path.Combine(files, "rando_stamp.txt");
        long said;
        if (lines.Length == 0 || !SeedOk(mod, lines)) return false;
        if (StampSays(stamp, "chests", out said) && said != Setting(lines, "rando_chests")) return false;
        if (StampSays(stamp, "keys", out said) && said != Setting(lines, "rando_keys")) return false;
        try { if (File.Exists(kept)) foreach (string l in File.ReadAllLines(kept)) { own = l; break; } } catch { return false; }
        if (own.Trim().Length > 0 && NoQol(own) != NoQol(stamp)) return false;
        if (ItemsOf(files).Count == 0 || Moved(files, mod)) return false;
        mod = LiveSettle(dir);
        SeedSettle(dir, name);
        ReplaceTree(dir, mod, Path.Combine(SeedRoot(dir), name), null);
        return true;
    }
    static string[] KeptLines(string dir, string name) {
        string text, files;
        SeedFind(dir, name, out text, out files);
        try { return File.ReadAllLines(text); } catch { return new string[0]; }
    }
    static bool KeptOkAt(string files, string text) { return File.Exists(text) && SeedOk(files, File.ReadAllLines(text)); }
    static bool KeptOk(string dir, string name) {
        string text, files;
        SeedFind(dir, name, out text, out files);
        try { return KeptOkAt(files, text); } catch { return false; }
    }
    // Where a save's kept settings and files are now. A stopped change can have left them under another name: the files
    // (ReplaceTree, SeedSet), and the settings beside files that are still theirs (SeedKeep). Nothing is moved: only looking
    // never changes a file
    static void SeedFind(string dir, string name, out string text, out string files) {
        string kept = Path.Combine(SeedRoot(dir), name);
        text = kept + ".txt";
        files = kept;
        try {
            if (!Directory.Exists(kept)) foreach (string left in OldLeft(dir, kept)) if (files == kept && Directory.Exists(left)) files = left;
            if (files == kept && !Directory.Exists(kept) && KeptOkAt(NewSeedsOld(dir, name), text)) files = NewSeedsOld(dir, name);
            if (!File.Exists(text) && File.Exists(text + ".was") && SeedOk(files, File.ReadAllLines(text + ".was"))) text += ".was";
        } catch { }
    }
    // (the two put back under their own names, before they are changed or used)
    static void SeedSettle(string dir, string name) {
        string text, files, kept = Path.Combine(SeedRoot(dir), name);
        SeedFind(dir, name, out text, out files);
        if (files != kept || text != kept + ".txt") CheckClosed(dir);
        if (files != kept) {
            Directory.CreateDirectory(Path.GetDirectoryName(kept));
            Directory.Move(files, kept);
        }
        if (text != kept + ".txt") File.Move(text, kept + ".txt");
    }
    // Where the seed there is, is now: a swap that was stopped can have left it under the name it waits in (ReplaceTree)
    static string LiveFind(string dir) {
        string mod = SeedMod(dir), old = SwapNames(dir, mod)[1];
        return !Directory.Exists(mod) && Directory.Exists(old) ? old : mod;
    }
    static string LiveSettle(string dir) {
        string now = LiveFind(dir), mod = SeedMod(dir);
        if (now != mod) { CheckClosed(dir); Directory.Move(now, mod); }
        return mod;
    }
    // (whether there is rightly no seed: the settings were read, and say that Chests are off)
    static bool RightlyNone(string files, IEnumerable<string> lines) {
        bool said = false;
        foreach (string l in lines) if (l.Trim().StartsWith("rando_chests=")) said = true;
        return said && Setting(lines, "rando_chests") == 0 && !Directory.Exists(files);
    }
    // the save's kept seed: "whole", "none" (rightly), "not made" (a new save's) or "damaged" (all else)
    public static string SeedState(string dir, string name) {
        string text, files;
        SeedFind(dir, name, out text, out files);
        string[] lines = KeptLines(dir, name);
        if (KeptOk(dir, name)) return "whole";
        if (RightlyNone(files, lines)) return "none";
        if (lines.Length > 0 && Setting(lines, "rando_chests") != 0 && !Directory.Exists(files) && Same(Current(dir, Rando), name) && IsEmpty(dir, Rando, name)) return "not made";
        return "damaged";
    }
    // (the seed there is, is whole but not the settings' own: made again, its items move. It can be what the save was played on:
    //  "Start the game anyway", once the tool had failed)
    static bool SeedChangesUnasked(string dir) {
        var lines = ReadSeedLines(dir);
        return SeedWhole(LiveFind(dir)).Length > 0 && !(SeedOk(LiveFind(dir), lines) && Setting(lines, "rando_chests") != 0);
    }
    // (the seed there is, isn't whole: a file is missing or empty, or its tool didn't finish it. false with none)
    public static bool SeedBad(string dir) { return Directory.Exists(LiveFind(dir)) && SeedWhole(LiveFind(dir)).Length == 0; }

    // a save's kept seed taken away, its settings first, with what stopped changes left of it
    static void SeedRemove(string dir, string name) {
        string kept = Path.Combine(SeedRoot(dir), name);
        foreach (string end in new[] { ".txt", ".txt.was", ".txt.part", ".txt.back" }) if (File.Exists(kept + end)) File.Delete(kept + end);
        RemoveTree(kept);   // (asked for: the save goes with its seed. Never X.old's, when that is a save)
        foreach (string left in OldLeft(dir, kept)) RemoveTree(left);
        RemoveTree(NewSeedsOld(dir, name));
    }
    static bool SeedLeft(string dir, string name) {
        string kept = Path.Combine(SeedRoot(dir), name);
        return File.Exists(kept + ".txt") || File.Exists(kept + ".txt.was") || Directory.Exists(kept) || OldLeft(dir, kept).Exists(Directory.Exists) ||
            Directory.Exists(NewSeedsOld(dir, name));
    }
    // The seed there is now kept as that save's: it is the one it is played on from now. Only a whole one of these settings, or
    // rightly none. Other settings wait under another name while the files change: cut short between the two, the save has
    // no seed of its own and takes the one there is (PlaySeed), never one with another's settings. It throws when it can't
    // be kept, and then the one kept before is as it was (or, at the very end, there is none).
    // A whole one whose place it takes is set aside first, unless the player chose that or its items are where they were
    public static void SeedKeep(string dir, string name, bool chosen = false) {
        if (Stopped(dir) != null) return;
        string mod = LiveFind(dir);
        string[] lines = ReadSeedLines(dir).ToArray();
        bool none = RightlyNone(mod, lines);
        if (!none && !SeedOk(mod, lines)) return;
        CheckClosed(dir);
        mod = LiveSettle(dir);
        SeedSettle(dir, name);
        string root = SeedRoot(dir), kept = Path.Combine(root, name), text = kept + ".txt", aside = text + ".was";
        Directory.CreateDirectory(root);
        bool there = File.Exists(text), other = there && string.Join("\n", File.ReadAllLines(text)) != string.Join("\n", lines);
        if (there && (none ? !Directory.Exists(kept) : SameTree(mod, kept))) {
            if (other) WriteWhole(text, lines);   // (its files are the very same: the settings alone)
            return;
        }
        if (none) Protect(dir, kept, "Chests were turned off for \"" + name + "\".", KeptLines(dir, name), false);   // (nothing takes its place)
        else if (!chosen && (ItemsOf(kept).Count == 0 || Moved(kept, mod))) Protect(dir, kept, "Another seed was made for \"" + name + "\".", KeptLines(dir, name), false);
        if (other) {
            if (File.Exists(aside)) File.Delete(aside);
            File.Move(text, aside);
        }
        try { ReplaceTree(dir, none ? null : mod, kept, null); }
        catch {
            if (other) File.Move(aside, text);
            throw;
        }
        WriteWhole(text, lines);
        try { if (File.Exists(aside)) File.Delete(aside); } catch { }
    }
    static bool RandoOn(string dir) {
        try { foreach (string l in File.ReadAllLines(OptionsFile(dir))) if (l.Trim() == "rando_on=1") return true; } catch { }
        return false;
    }
    static string NotFinished(string name) {
        return "The randomizer seed of \"" + name + "\" isn't finished, so nothing was changed. Choose Play first, to make it again.";
    }
    public static bool SeedKept(string dir, string name) {
        string text, files;
        SeedFind(dir, name, out text, out files);
        return File.Exists(text);
    }

    // (the randomizer's settings that move no item: changed on a save being played, its seed is written again as it was,
    // tools/rando/rando_seed.py QOL_STAMP and the stamp's second line; the others are the game's side's alone)
    static readonly HashSet<string> NoItemKeys = new HashSet<string> { "rando_skip_intro", "rando_skip_cutscenes", "rando_start_rupees",
        "rando_skulltulas_day", "rando_hints", "rando_water_gate", "rando_ageless", "rando_ageless_items", "rando_ageless_tunics", "rando_chest_size", "rando_bridge_medallions", "rando_ammo_pickups", "rando_rupee_fill", "rando_ganon_bridge", "rando_infinite_ammo", "rando_epona_song", "rando_castle_guards", "rando_free_scarecrow", "rando_any_fish", "rando_skull_kid_fast", "rando_skip_tower", "rando_archery_wins", "rando_fast_push", "rando_soil_bottle", "rando_gerudo_guards", "rando_house_hints", "rando_fast_crawl", "rando_low_health" };
    // (bug 165: two of them do move items where dungeon doors or bosses are shuffled. The seed tool reads them to choose what
    //  is behind each door: Either age's items changed alone, 813 of 1,052 spoiler lines changed. Either age's swords move
    //  none, but an old file's 2 there is the items too. The same in builder/linux/willow_play.py no_item_keys)
    static readonly string[] DoorKeys = { "rando_entrances", "rando_entrances_mix", "rando_boss_shuffle" };
    static readonly HashSet<string> DoorsRead = new HashSet<string> { "rando_ageless_items", "rando_ageless_tunics" };
    static string Line(Dictionary<string, string> lines, string key) { string v; return lines.TryGetValue(key, out v) ? v : "0"; }
    static bool MovesNoItem(string key, Dictionary<string, string> was, Dictionary<string, string> now) {
        if (!NoItemKeys.Contains(key)) return false;
        bool doors = false;
        foreach (string d in DoorKeys) doors |= Line(was, d) != "0" || Line(now, d) != "0";
        if (!doors) return true;
        if (key == "rando_ageless") return Line(was, key) != "2" && Line(now, key) != "2";
        return !DoorsRead.Contains(key);
    }

    // What each check of a seed gives, by its checks.txt: a check is its actor's hash, else its area, name and place (not
    // the spoiler's words, which a newer version may say otherwise). Empty with no such list.
    static Dictionary<string, string> ItemsOf(string files) {
        var found = new Dictionary<string, string>(StringComparer.Ordinal);
        string path = Path.Combine(files, "checks.txt");
        if (!File.Exists(path)) return found;
        foreach (string line in File.ReadAllLines(path)) {
            string[] f = line.Split('|');
            if (!line.StartsWith("#") && f.Length >= 8) found[f[6].Length > 0 && f[6] != "-" ? f[6] : f[2] + "|" + f[1] + "|" + f[4]] = f[7];
        }
        return found;
    }
    // (what is behind each door, or which boss is in each room)
    static HashSet<string> DoorsOf(string files, string name) {
        var found = new HashSet<string>(StringComparer.Ordinal);
        string path = Path.Combine(files, name);
        if (File.Exists(path))
            foreach (string line in File.ReadAllLines(path)) {
                string[] f = line.Split('|');
                if (line.Trim().Length > 0) found.Add(f[0] + "|" + (f.Length > 1 ? f[1] : ""));
            }
        return found;
    }
    // The seed there is now has an item, a door or a boss elsewhere than the one kept for that save (bug 166: a seed written
    // again moved its items). A check only one lists says nothing (a newer version's list is longer), but with fewer than
    // half in both they can't be the same seed. Nothing kept to compare with: false. builder/linux/willow_play.py
    // items_moved is the same.
    static bool Moved(string kept, string mod) {
        var was = ItemsOf(kept);
        if (was.Count == 0) return false;
        var now = ItemsOf(mod);
        int both = 0;
        foreach (var check in was) {
            string item;
            if (!now.TryGetValue(check.Key, out item)) continue;
            if (item != check.Value) return true;
            both++;
        }
        if (both * 2 < was.Count) return true;
        foreach (string doors in new[] { "entrances.txt", "boss_doors.txt" })
            if (!DoorsOf(kept, doors).SetEquals(DoorsOf(mod, doors))) return true;
        return false;
    }
    // The save's own seed put back, as its player chose. null, or why not: then nothing was changed
    public static string SeedOwn(string dir, string name) {
        string state = SeedState(dir, name);
        if (state != "whole" && state != "none" && !SeedRepair(dir, name))
            return "The copy kept of the seed of \"" + name + "\" is damaged or missing, and the seed there is now can't be used to repair it. So nothing was " +
                   "changed or started.\n\nYour progress is safe. To try making its own seed again, choose another save (with no other, make one), then this one again, " +
                   "and choose Play. It asks before it makes the seed again, as items can still move. If you aren't sure, keep the game folder as it is " +
                   "and ask for help:\nhttps://github.com/zoider10-cmd/WillowWoods/issues";
        Protect(dir, LiveSettle(dir), "The own seed of \"" + name + "\" was put back in its place.", null, false);
        SeedIn(dir, name);
        return null;
    }
    // Before the seed tool, which takes the seed there is away before it writes the new one: that seed kept as the save's
    // (own), when it has none, or copied aside. The folder of a whole copy of it, else null. It throws: the tool must not run
    static string SeedGuard(string dir, string name, bool own) {
        string mod = LiveSettle(dir), kept = Path.Combine(SeedRoot(dir), name), why = "It was about to be made again, for \"" + name + "\".";
        SeedSettle(dir, name);
        string old = SwapNames(dir, mod)[1];
        if (Directory.Exists(old)) {   // (beside the one there is: once the tool takes that away, it would be taken for it)
            Protect(dir, old, "It was left by a change that was stopped.", null, true);
            CheckClosed(dir);
            TakeAway(dir, old);
        }
        bool there = File.Exists(kept + ".txt"), ok = KeptOk(dir, name);
        if (own && !ok && SeedOk(mod, ReadSeedLines(dir)) && (!there || ItemsOf(kept).Count > 0 && !Moved(kept, mod))) {
            if (there && !SeedRepair(dir, name)) return Protect(dir, mod, why, null, false);
            SeedKeep(dir, name);
        }
        // (half a seed has the last list of its items. With no stamp or no list it can be a player's, or a whole old one)
        bool loose = !File.Exists(Path.Combine(mod, "rando_stamp.txt")) || !File.Exists(Path.Combine(mod, "rando_manifest.txt"));
        return Protect(dir, mod, why, null, SeedBad(dir) && (loose || !ok));
    }

    // why a save isn't played: it also waits with files, as one that isn't (v0.1.10's change of save could be cut short so, with
    // no mark). null: it doesn't. builder/linux/willow_play.py save_waits is the same
    public static string Twice(string dir, string saveFolder) {
        string name = Current(dir, saveFolder), root = Root(dir, saveFolder);
        if (Directory.Exists(root)) foreach (string there in Directory.GetDirectories(root))
            if (Same(Path.GetFileName(there), name) && HasFiles(there))
                return "Saves named \"" + name + "\" are in two places, so nothing was changed or started. Changing the save was probably cut short in an older version, " +
                       "and the files can't say which belong together:\n\n" + there + "\n" + Path.Combine(dir, "user", saveFolder) + "\n\nKeep both folders, and the rest " +
                       "of the game folder, as they are, and ask for help:\nhttps://github.com/zoider10-cmd/WillowWoods/issues";
        return null;
    }

    // Play's steps with the seed, with no window of their own: builder/linux/willow_play.py prepare's, one for one. ask(what,
    // its words, the save): the answer, "" for none. tell(words). tool(): the seed tool's problem, or null. false: the game
    // is not to be started. It throws NotNow when the game was opened meanwhile, or an error: nothing more is changed then
    public static bool PlaySeed(string dir, Func<string, string, string, string> asking, Action<string> tell, Func<string> tool) {
        string name = Current(dir, Rando);
        Func<string, string, string> ask = delegate(string what, string words) {   // (a question can stay open long)
            string answer = asking(what, words, name);
            CheckClosed(dir);
            return answer;
        };
        string twice = Twice(dir, Rando);
        if (twice != null) { tell(twice); return false; }
        bool own = !IsEmpty(dir, Rando, name), chosen = false;
        if (own && SeedDiffers(dir, name)) {
            string answer = ask("seed", "");
            if (answer == "own") {
                string no = SeedOwn(dir, name);
                if (no != null) { tell(no); return false; }
            } else if (answer != "new") return false;
            own = answer == "own";
            chosen = !own;
        }
        string state = SeedState(dir, name);
        if (own && (SeedBad(dir) || !Directory.Exists(LiveFind(dir)) && Setting(ReadSeedLines(dir), "rando_chests") != 0) && state != "whole" && state != "none" &&
            ask("again", "The randomizer seed of \"" + name + "\" was cut short or damaged, or is gone, and there is no whole copy of it. It has to be made again. " +
                "Its items can move: places you already checked may hold something else. What is left of it is set aside first.\n\nMake the seed again?") != "yes") return false;
        if (own && !SeedBad(dir) && SeedChangesUnasked(dir) && state != "whole" && state != "none" &&
            ask("changes", "The randomizer seed there is now wasn't made with the settings there are now, and \"" + name + "\" has no whole copy of its own. Making the " +
                "seed for these settings can move its items: places you already checked may hold something else. The seed there is now is set aside first." +
                "\n\nMake the seed for these settings?") != "yes") return false;
        string before = null;
        if (!Keeping(name, ask, delegate { before = SeedGuard(dir, name, own); })) return false;
        // ---- the tool, and what it made ----
        string mod = SeedMod(dir), kept = Path.Combine(SeedRoot(dir), name), stamp = SeedWhole(mod);
        bool mine = SeedOk(mod, ReadSeedLines(dir)), back = false, lost = false;
        CheckClosed(dir);
        string problem = tool();
        CheckClosed(dir);
        if (own && File.Exists(kept + ".txt")) {
            bool bad = SeedWhole(mod).Length == 0 && Setting(ReadSeedLines(dir), "rando_chests") != 0;
            bool keptOk = KeptOk(dir, name), listed = ItemsOf(kept).Count > 0;
            if (keptOk && (bad || listed && (problem != null || Moved(kept, mod)))) { SeedIn(dir, name); back = true; }
            // (a copy with no list can't say whether its items moved: the seed there was before the tool can, and comes back)
            else if (keptOk && (listed || before == null || ItemsOf(before).Count == 0)) { }
            else if (mine && before != null && (bad || problem != null || Moved(before, mod))) {
                // (half a seed never replaces the one there is, but the one there was before the tool can come back)
                if (!bad && problem == null && StampSettings(stamp) != StampSettings(SeedWhole(mod))) lost = true;   // (other settings': not surely this save's)
                else {
                    bool again = problem == null && !bad;
                    ReplaceTree(dir, before, mod, null);
                    if (again) SeedKeep(dir, name);   // (the very same settings' seed: surely this save's, and not put back each time)
                    back = true;
                }
            } else if (!keptOk && problem == null && !bad && listed && Moved(kept, mod)) lost = true;
        }
        if (lost) problem = "Making the seed of \"" + name + "\" again moved its items. The copy kept for this save isn't whole, so it can't be put back.";
        if (problem == null && back)
            return ask("back", "The seed of \"" + name + "\" was made again, but it wasn't whole or its items would have moved, so it was not kept. The save's own seed and " +
                       "settings were put back, as they were when you last played it. Any randomizer setting changed since is undone.\n\nStart the game?") == "yes";
        // (an unfinished seed is never kept or played, also when the tool says all is well: the next Play would make it again)
        if (SeedBad(dir)) {
            tell("The randomizer seed could not be made, and the one there is not finished, so the game was not started: your items would be moved when it is " +
                 "made again. Choose Play to try again.\n\n" + problem);
            return false;
        }
        if (problem == null) return Keeping(name, ask, delegate { SeedKeep(dir, name, chosen); });
        string go = ask(lost ? "moved" : "failed", problem + (back ? "\n\nThe save's own seed and settings were put back, as they were when you last played it." : ""));
        if (go != "yes") {
            if (lost && before != null && SeedWhole(before).Length > 0) ReplaceTree(dir, before, mod, null);   // (what there was before: else the next Play takes the one that moved for its own)
            return false;
        }
        return !lost || Keeping(name, ask, delegate { SeedKeep(dir, name); });   // (what it is played on from now: else this is asked each time)
    }
    // (act() copies the save's seed, and is tried again as often as the player wants. false: the game is not to be started)
    static bool Keeping(string name, Func<string, string, string> ask, Action act) {
        while (true) {
            try { act(); return true; }
            catch (NotNow) { throw; }
            catch (Exception ex) {
                if (!(ex is IOException || ex is UnauthorizedAccessException)) throw;
                if (ask("keep", "The seed of \"" + name + "\" could not be copied to keep it safe, so the game was not started:\n" + ex.Message +
                        "\n\nIf the launcher was closed while it made a seed, the seed may still be being made: wait a minute, then choose Retry. " +
                        "Else the drive may be full: make some room on it, then try again. If it says a path is too long, move the game to a folder with a " +
                        "shorter path, or give the save a shorter name.") != "again") return false;
            }
        }
    }

    // (the seed there is now is not the one that save was last played on: settings that move no item aside. A line one
    //  side leaves out is 0, as the seed tool reads it: the owner was asked 2026-11-20 for "rando_frogs=0" in the options
    //  file against none in the save's, the same seed)
    public static bool SeedDiffers(string dir, string name) {
        try { return SeedKept(dir, name) && SeedChanges(dir, name).Count > 0; } catch { return false; }
    }

    // (Willow Woods: what differs between that save's seed and the settings now, in the Randomizer page's words, e.g.
    //  "Chests: Overworld -> All"; settings that move no item left out, as SeedDiffers does)
    public static List<string> SeedChanges(string dir, string name) {
        var said = new List<string>();
        try {
            var was = new Dictionary<string, string>(); var now = new Dictionary<string, string>();
            foreach (string l in KeptLines(dir, name)) Put(was, l);
            foreach (string l in SeedLines(dir)) Put(now, l);
            var keys = new SortedSet<string>(was.Keys, StringComparer.Ordinal); keys.UnionWith(now.Keys);
            foreach (string k in keys) {
                string a, b;
                was.TryGetValue(k, out a); now.TryGetValue(k, out b);
                if ((a ?? "0") == (b ?? "0") || MovesNoItem(k, was, now)) continue;   // (a line left out is 0)
                if (k == "rando_seed") { said.Add("Seed number:  " + (a ?? "none") + "  →  " + (b ?? "none")); continue; }
                string label = k; string[] choices = null; int[] values = null;
                foreach (var row in LauncherForm.RandoRows)
                    if ((string)row[0] == k) { label = (string)row[1]; choices = (string[])row[2]; values = (int[])row[3]; }
                said.Add(label + ":  " + Choice(a, choices, values) + "  →  " + Choice(b, choices, values));
            }
        } catch { }
        return said;
    }
    static void Put(Dictionary<string, string> into, string line) {
        line = line.Trim(); int eq = line.IndexOf('=');
        if (eq > 0 && SeedLine(line)) into[line.Substring(0, eq).Trim()] = line.Substring(eq + 1).Trim();
    }
    static string Choice(string value, string[] choices, int[] values) {
        int v;
        if (value == null || !int.TryParse(value, out v)) v = 0;   // (a line not written: the setting's first choice, 0)
        if (choices != null && values != null) for (int i = 0; i < values.Length && i < choices.Length; i++) if (values[i] == v) return choices[i];
        return value ?? "0";
    }

    // That save's seed made the one there is: its settings in the options file, its files in mods\rando-seed. It stays
    // kept. A save that has none yet: nothing, it takes the one there is.
    // Both or neither. The seed there was, is the caller's to protect first
    public static void SeedIn(string dir, string name) {
        SeedSettle(dir, name);
        string kept = Path.Combine(SeedRoot(dir), name);
        if (!File.Exists(kept + ".txt")) return;
        string[] lines = OptionsWith(dir, File.ReadAllLines(kept + ".txt"));
        ReplaceTree(dir, Directory.Exists(kept) ? kept : null, SeedMod(dir), delegate { WriteWhole(OptionsFile(dir), lines); });
    }
    // the options file's lines, with a seed's settings in place of the ones there
    static string[] OptionsWith(string dir, string[] kept) {
        var lines = File.Exists(OptionsFile(dir)) ? new List<string>(File.ReadAllLines(OptionsFile(dir))) : new List<string>();
        int at = lines.FindIndex(SeedLine);
        lines.RemoveAll(SeedLine);
        if (at < 0 || at > lines.Count) at = lines.FindIndex(l => l.StartsWith("options_version=") || l.StartsWith("pad_"));
        if (at < 0) at = lines.Count;
        foreach (string l in kept) if (l.Trim().Length > 0) lines.Insert(at++, l.Trim());
        return lines.ToArray();
    }

    // (the randomizer's lines a save has: its own seed's, else the ones set now)
    // That save has a seed of its own (made by New seed), not only the settings set.
    public static bool HasSeed(string dir, string name) { try { return File.Exists(Path.Combine(SeedRoot(dir), name) + ".txt"); } catch { return false; } }

    public static List<string> SeedOf(string dir, string name) {
        var lines = new List<string>();
        try {
            string kept = Path.Combine(SeedRoot(dir), name) + ".txt";
            if (!File.Exists(kept)) return SeedLines(dir);
            foreach (string l in File.ReadAllLines(kept)) if (l.Trim().Length > 0) lines.Add(l.Trim());
        } catch { }
        return lines;
    }

    // That save's seed made these lines (the New seed button: the settings chosen and a new seed's number). The seed's
    // files are not made here: Play makes them. The save in the game has them set in the options file at once.
    public static string SeedSet(string dir, string name, List<string> lines) {
        if (UpdateState.Unfinished(dir)) return UpdateState.Says;
        if (SaveSlots.Stopped(dir) != null) return SaveSlots.Stopped(dir);
        try {
            var keep = lines.FindAll(SeedLine);
            string root = SeedRoot(dir), kept = Path.Combine(root, name);
            Directory.CreateDirectory(root);
            // (the files go aside first, whole: never another seed's files with these settings, nor half of them with the old)
            string gone = NewSeedsOld(dir, name);
            CheckClosed(dir);
            SeedSettle(dir, name);
            var lefts = OldLeft(dir, kept);
            lefts.Add(gone);
            foreach (string left in lefts) Protect(dir, left, "It was left by a change that was stopped.", null, true);
            Protect(dir, kept, "A new seed was made for \"" + name + "\".", KeptLines(dir, name), false);   // (an empty save's too)
            if (Same(Current(dir, Rando), name)) Protect(dir, LiveSettle(dir), "A new seed was made for \"" + name + "\".", null, false);
            CheckClosed(dir);
            foreach (string left in lefts) RemoveTree(left);
            Directory.CreateDirectory(Path.GetDirectoryName(gone));
            bool had = Directory.Exists(kept);
            if (had) Directory.Move(kept, gone);
            try { WriteWhole(kept + ".txt", keep.ToArray()); }
            catch {
                if (had) Directory.Move(gone, kept);
                throw;
            }
            try { RemoveTree(gone); } catch { }
            if (Same(Current(dir, Rando), name)) SeedIn(dir, name);   // (its files are gone with the kept ones: made at Play)
            return null;
        } catch (Exception ex) { return ex.Message; }
    }

    // A new seed confirmed for that save (New seed's window). startOver: its progress goes first, so that none is ever left on
    // another seed. Returns null, or what went wrong
    public static string SetNewSeed(string dir, string name, List<string> lines, bool startOver) {
        if (startOver) {
            string error = StartOver(dir, Rando, name, true);
            if (error != null) return error + "\n\nThe save's seed and its settings were not changed, but some of its progress may be gone already.";
        }
        string no = SeedSet(dir, name, lines);
        return no == null || !startOver ? no : no + "\n\nThe save's old progress is gone, but its new seed could not be set.";
    }
    // A save for a new game: the first that holds nothing and has no seed of its own, else one more (NewName). null: it
    // could not be made.
    public static string Free(string dir, string saveFolder) {
        if (UpdateState.Unfinished(dir)) return null;
        string current;
        foreach (string n in Names(dir, saveFolder, out current))
            if (!Same(n, current) && IsEmpty(dir, saveFolder, n) && !(saveFolder == Rando && SeedKept(dir, n))) return n;
        string made = NewName(dir, saveFolder);
        return Add(dir, saveFolder, made) == null ? made : null;
    }

    // A save moved up (by < 0) or down in its list.
    public static string Move(string dir, string saveFolder, string name, int by) {
        if (UpdateState.Unfinished(dir)) return UpdateState.Says;
        if (SaveSlots.Stopped(dir) != null) return SaveSlots.Stopped(dir);
        string current;
        var names = Names(dir, saveFolder, out current);
        int at = names.FindIndex(n => Same(n, name));
        if (at < 0) return "That save is not there any more.";
        int to = Math.Max(0, Math.Min(names.Count - 1, at + by));
        if (to == at) return null;
        try {
            string moved = names[at];
            names.RemoveAt(at); names.Insert(to, moved);
            Write(dir, saveFolder, current, names);
            return null;
        } catch (Exception ex) { return ex.Message; }
    }

    // A few words that tell one seed from another at a glance, for the lists (not the seed itself): three of the game's
    // things, by the seed and its settings. "" for a save with no seed of its own that is not the one in the game.
    static readonly string[] TagWords = { "Bow", "Bomb", "Hook", "Hammer", "Lens", "Boots", "Sword", "Shield", "Ocarina", "Bottle", "Mask", "Fairy",
        "Deku", "Goron", "Zora", "Rupee", "Heart", "Key", "Song", "Skull", "Egg", "Arrow", "Nut", "Stick", "Cucco", "Epona", "Navi", "Owl", "Gem", "Wallet", "Bean", "Frog" };
    public static string SeedTag(string dir, string name) {
        try {
            List<string> lines;
            string kept = Path.Combine(SeedRoot(dir), name) + ".txt";
            if (File.Exists(kept)) { lines = new List<string>(); foreach (string l in File.ReadAllLines(kept)) if (l.Trim().Length > 0) lines.Add(l.Trim()); }
            else if (Same(Current(dir, Rando), name)) lines = SeedLines(dir);
            else return "";
            if (!lines.Exists(l => l.StartsWith("rando_seed=") && l != "rando_seed=0")) return "";
            lines.Sort(StringComparer.Ordinal);
            uint h = 0x811c9dc5u;
            unchecked { foreach (char c in string.Join("\n", lines.ToArray())) h = (h ^ c) * 0x01000193u; }
            int n = TagWords.Length;
            return TagWords[h % n] + " · " + TagWords[(h / (uint)n) % n] + " · " + TagWords[(h / (uint)(n * n)) % n];
        } catch { return ""; }
    }

    // Which of the ten slots there are to begin with each save is: name -> 1..10. A save made beyond them, or a copy, is
    // none. The list's lines say it ("3|Zelda"); a line without a number that is still "Save 3" is slot 3, when no other is.
    static Dictionary<string, int> Slots(string dir, string saveFolder) {
        var slots = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        var used = new HashSet<int>();
        var plain = new List<string>();
        string[] lines = null;
        try { lines = File.ReadAllLines(ListFile(dir, saveFolder)); } catch { }
        bool listed = false;
        for (int i = 1; lines != null && i < lines.Length; i++) {
            int bar = lines[i].IndexOf('|'), n;
            string name = SaveCopies.Clean(lines[i].Substring(bar + 1));
            if (name.Length == 0) continue;
            listed = true;
            if (bar > 0 && int.TryParse(lines[i].Substring(0, bar), out n) && n >= 1 && n <= Defaults && used.Add(n)) slots[name] = n;
            else plain.Add(name);
        }
        if (!listed && (lines == null || lines.Length == 0 || SaveCopies.Clean(lines[0]).Length == 0))
            for (int i = 1; i <= Defaults; i++) plain.Add("Save " + i);
        foreach (string name in plain) {
            int n;
            if (Unnamed(name) && int.TryParse(name.Substring(5), out n) && n >= 1 && n <= Defaults && !slots.ContainsKey(name) && used.Add(n)) slots[name] = n;
        }
        return slots;
    }
    // (the slot a save is, 1 to 10, or 0: one made beyond them)
    public static int SlotOf(string dir, string saveFolder, string name) {
        int n;
        return Slots(dir, saveFolder).TryGetValue(name, out n) ? n : 0;
    }

    static void Write(string dir, string saveFolder, string current, List<string> names, Dictionary<string, int> slots = null) {
        Directory.CreateDirectory(Path.Combine(dir, "user", Folder));
        WriteWhole(ListFile(dir, saveFolder), ListLines(current, names, slots ?? Slots(dir, saveFolder)));   // (as the list has them: no name changed)
    }
    static string[] ListLines(string current, List<string> names, Dictionary<string, int> slots) {
        var lines = new List<string> { current };
        foreach (string name in names) { int n; lines.Add(slots.TryGetValue(name, out n) ? n + "|" + name : name); }
        return lines.ToArray();
    }

    static bool HasFiles(string path) {
        return Directory.Exists(path) && Directory.GetFiles(path, "*", SearchOption.AllDirectories).Length > 0;
    }

    // (a save that holds nothing: the one played with no saves in the game's folder, or one waiting with no folder)
    public static bool IsEmpty(string dir, string saveFolder, string name) {
        return !HasFiles(Same(Current(dir, saveFolder), name) ? Path.Combine(dir, "user", saveFolder) : Path.Combine(Root(dir, saveFolder), name));
    }
    // (one of the slots there are to begin with, not named by the player yet)
    public static bool Unnamed(string name) { return Regex.IsMatch(name ?? "", @"^Save \d+$"); }
    // (what the lists say for a save: an empty slot without a name is "Slot 3:  empty")
    public static string Shown(string name, bool empty) {
        return !empty ? name : Unnamed(name) ? "Slot " + name.Substring(5) + ":  empty" : name + "   (empty)";
    }

    // (the names given when the name's box is left empty: one more slot without a name, "Save 11", named when it is
    // first played as the ten are; and for a copy "<the save> copy", then "<the save> copy 2")
    public static string NewName(string dir, string saveFolder) {
        string current;
        var names = Names(dir, saveFolder, out current);
        for (int i = Defaults + 1; ; i++) if (!Has(names, "Save " + i)) return "Save " + i;   // (after the ten, whatever they are named now)
    }
    public static string CopyName(string dir, string saveFolder, string name) {
        string current;
        var names = Names(dir, saveFolder, out current);
        string stem = SaveCopies.Clean(name + " copy");
        if (!Has(names, stem)) return stem;
        for (int i = 2; ; i++) if (!Has(names, stem + " " + i)) return stem + " " + i;
    }

    // A save of that name, empty: a new game when it is played. With no name, one more slot (NewName). Returns null, or
    // what went wrong.
    public static string Add(string dir, string saveFolder, string name) {
        if (UpdateState.Unfinished(dir)) return UpdateState.Says;
        if (SaveSlots.Stopped(dir) != null) return SaveSlots.Stopped(dir);
        string clean = SaveCopies.Clean(name), current;
        if (clean.Length == 0) clean = NewName(dir, saveFolder);
        var names = Names(dir, saveFolder, out current);
        if (Has(names, clean)) return "There is already a save named \"" + clean + "\".";
        try { names.Add(clean); Write(dir, saveFolder, current, names); return null; } catch (Exception ex) { return ex.Message; }
    }

    public static string Rename(string dir, string saveFolder, string name, string to) {
        if (UpdateState.Unfinished(dir)) return UpdateState.Says;
        if (SaveSlots.Stopped(dir) != null) return SaveSlots.Stopped(dir);
        string clean = SaveCopies.Clean(to), current;
        if (clean.Length == 0) return "Give the save a name.";
        var names = Names(dir, saveFolder, out current);
        int at = names.FindIndex(n => Same(n, name));
        if (at < 0) return "That save is not there any more.";
        if (!Same(name, clean) && Has(names, clean)) return "There is already a save named \"" + clean + "\".";
        if (saveFolder == Rando && !Same(name, clean) && SeedLeft(dir, clean)) return "There is a seed of an older save named \"" + clean + "\". Choose another name.";
        var undo = new List<Action>();
        try {
            string from = Path.Combine(Root(dir, saveFolder), names[at]), dest = Path.Combine(Root(dir, saveFolder), clean);
            if (names[at] != clean) {
                if (saveFolder == Rando) {   // (its seed goes with it, its files before its settings)
                    CheckClosed(dir);
                    SeedSettle(dir, names[at]);
                    string seed = Path.Combine(SeedRoot(dir), names[at]), to2 = Path.Combine(SeedRoot(dir), clean);
                    if (Directory.Exists(seed)) MoveFolder(seed, to2, undo);
                    if (File.Exists(seed + ".txt")) MoveFile(seed + ".txt", to2 + ".txt", undo);
                }
                if (Directory.Exists(from)) MoveFolder(from, dest, undo);
                if (File.Exists(from + ".collected.txt")) MoveFile(from + ".collected.txt", dest + ".collected.txt", undo);
            }
            if (Same(current, names[at])) current = clean;
            var slots = Slots(dir, saveFolder);   // (the slot it is goes with it to its new name)
            int slot;
            if (slots.TryGetValue(names[at], out slot)) { slots.Remove(names[at]); slots[clean] = slot; }
            names[at] = clean;
            Write(dir, saveFolder, current, names, slots);
            return null;
        } catch (Exception ex) {
            return ex.Message + (UndoAll(undo) ? "" : "\n\nNot all of it could be put back. Keep the game folder as it is and ask for help.");
        }
    }

    // A copy of the save named `name`, whole, as one more save named `to`: the two go their own ways from then on.
    // With no name, "<the save> copy" (CopyName). Returns null, or what went wrong (then nothing is made).
    public static string Copy(string dir, string saveFolder, string name, string to) {
        if (UpdateState.Unfinished(dir)) return UpdateState.Says;
        if (SaveSlots.Stopped(dir) != null) return SaveSlots.Stopped(dir);
        string clean = SaveCopies.Clean(to), current;
        if (clean.Length == 0) clean = CopyName(dir, saveFolder, name);
        var names = Names(dir, saveFolder, out current);
        int at = names.FindIndex(n => Same(n, name));
        if (at < 0) return "That save is not there any more.";
        if (Has(names, clean)) return "There is already a save named \"" + clean + "\".";
        bool played = Same(current, names[at]);
        string root = Root(dir, saveFolder), from = played ? Path.Combine(dir, "user", saveFolder) : Path.Combine(root, names[at]);
        if (!HasFiles(from)) return "That save is empty: there is nothing to copy.";
        string dest = Path.Combine(root, clean), part = dest + ".part";
        bool ownSeed = saveFolder == Rando && SeedKept(dir, names[at]), seedMade = false;
        if (saveFolder == Rando && played && !ownSeed && SeedBad(dir))   // (before anything is copied)
            return NotFinished(names[at]) + (RandoOn(dir) ? "" : " The randomizer is off: turn it on before that, or Play doesn't make it.");
        try {
            if (Directory.Exists(dest)) return "\"" + clean + "\" has saves waiting already. Look in:\n" + dest;
            if (Directory.Exists(part)) Directory.Delete(part, true);
            SaveCopies.CopyTree(from, part);
            if (saveFolder == Rando) {   // (its seed first: the copy is played on the seed its save was, or isn't made)
                CheckClosed(dir);
                if (SeedLeft(dir, clean)) {   // (of a save that is gone)
                    var of = OldLeft(dir, Path.Combine(SeedRoot(dir), clean));
                    of.Add(Path.Combine(SeedRoot(dir), clean));
                    of.Add(NewSeedsOld(dir, clean));
                    foreach (string files in of)
                        Protect(dir, files, "It was kept for \"" + clean + "\", a save that is gone.", KeptLines(dir, clean), false);
                    SeedRemove(dir, clean);
                }
                if (ownSeed) SeedSettle(dir, names[at]);
                seedMade = true;
                string seed = Path.Combine(SeedRoot(dir), names[at]), to2 = Path.Combine(SeedRoot(dir), clean);
                if (played && !ownSeed) SeedKeep(dir, clean);
                else if (ownSeed) {
                    ReplaceTree(dir, Directory.Exists(seed) ? seed : null, to2, null);
                    File.Copy(seed + ".txt", to2 + ".txt", true);
                }
            }
            Directory.Move(part, dest);   // (whole, or not there)
            // (the randomizer's record of the checks collected is copied with its save)
            string record = played ? (saveFolder == "save_rando" ? Path.Combine(dir, "rando", "collected.txt") : null) : from + ".collected.txt";
            try { if (record != null && File.Exists(record)) File.Copy(record, dest + ".collected.txt", true); } catch { }
            names.Insert(at + 1, clean);
            Write(dir, saveFolder, current, names);
            return null;
        } catch (Exception ex) {
            try { if (seedMade && !Directory.Exists(dest)) SeedRemove(dir, clean); } catch { }
            try { RemoveTree(part); } catch { }
            return ex.Message;
        }
    }

    // (Willow Woods) A save emptied for a new seed, its name kept, with its record of the checks collected; its seed goes (the
    // new one is set after). (Until 2026-11-23 what it held was kept first as a copy, "<name> before a new seed <date>"; the
    // owner asked for no copy: Save copies' "Keep a copy" is there for one wanted)
    // (keepSeed: the save's own seed is left, for a seed just made for it: New seed's "Use this save")
    public static string StartOver(string dir, string saveFolder, string name, bool keepSeed = false) {
        if (UpdateState.Unfinished(dir)) return UpdateState.Says;
        if (SaveSlots.Stopped(dir) != null) return SaveSlots.Stopped(dir);
        string current;
        var names = Names(dir, saveFolder, out current);
        int at = names.FindIndex(n => Same(n, name));
        if (at < 0) return "That save is not there any more.";
        bool played = Same(current, names[at]);
        string from = played ? Path.Combine(dir, "user", saveFolder) : Path.Combine(Root(dir, saveFolder), names[at]);
        try {
            string record = played ? (saveFolder == Rando ? Path.Combine(dir, "rando", "collected.txt") : null) : from + ".collected.txt";
            CheckClosed(dir);
            if (record != null && File.Exists(record)) File.Delete(record);
            CheckClosed(dir);
            if (played) { foreach (string f in Directory.GetFiles(from)) File.Delete(f); foreach (string d in Directory.GetDirectories(from)) Directory.Delete(d, true); }
            else if (Directory.Exists(from)) Directory.Delete(from, true);
            if (saveFolder == Rando && !keepSeed) {
                CheckClosed(dir);
                SeedRemove(dir, names[at]);
            }
            return null;
        } catch (Exception ex) {
            return ex.Message;
        }
    }

    // A save that is not being played, and what it held, gone for good. One of the ten slots there are to begin with is
    // not taken from the list: it is that slot, empty and without a name, again ("Slot 3: empty").
    public static string Delete(string dir, string saveFolder, string name) {
        if (UpdateState.Unfinished(dir)) return UpdateState.Says;
        if (SaveSlots.Stopped(dir) != null) return SaveSlots.Stopped(dir);
        string current;
        var names = Names(dir, saveFolder, out current);
        int at = names.FindIndex(n => Same(n, name));
        if (at < 0) return "That save is not there any more.";
        if (Same(current, names[at])) return "That is the save being played. Choose another first.";
        try {
            string path = Path.Combine(Root(dir, saveFolder), names[at]);
            CheckClosed(dir);
            if (Directory.Exists(path)) Directory.Delete(path, true);
            CheckClosed(dir);
            if (File.Exists(path + ".collected.txt")) File.Delete(path + ".collected.txt");
            CheckClosed(dir);
            if (saveFolder == Rando) SeedRemove(dir, names[at]);   // (an error is told, and Delete can be chosen again)
            var slots = Slots(dir, saveFolder);
            int slot;
            bool one = slots.TryGetValue(names[at], out slot);
            slots.Remove(names[at]);
            string back = "Save " + slot;
            if (one && (Same(names[at], back) || !Has(names, back))) { names[at] = back; slots[back] = slot; }
            else names.RemoveAt(at);
            Write(dir, saveFolder, current, names, slots);
            return null;
        } catch (Exception ex) { return ex.Message; }
    }

    // The save named `name` made the one the game plays: the one played goes out to its name, whole, and the chosen one
    // comes in (an empty one leaves the game's folder empty: a new game). Returns null, or what went wrong (then the
    // saves are as they were).
    // (the owner, 2026-12-04: choosing a save that had a seed of its own showed that seed's settings in place of the ones they had,
    //  with no word of it: "all the chosen settings changed back to default". Nothing was lost; nothing said so.)
    // What to tell the player after a change of save, or null: the settings shown are now that save's seed's. A setting a line
    // does not name is 0; the seed's number and the randomizer's switch don't count. tests/test_save_settings_note.py
    public static string SettingsNote(string saveFolder, string was, string now, bool nowHasSeed, IEnumerable<string> before, IEnumerable<string> after) {
        if (saveFolder != Rando || !nowHasSeed || was == null || now == null || Same(was, now)) return null;
        Func<IEnumerable<string>, Dictionary<string, string>> read = lines => {
            var d = new Dictionary<string, string>();
            foreach (string l in lines ?? new string[0]) {
                int eq = l.IndexOf('=');
                if (eq <= 0) continue;
                string k = l.Substring(0, eq).Trim(), v = l.Substring(eq + 1).Trim();
                if (k == "rando_seed" || k == "rando_on" || v == "0" || v.Length == 0) continue;
                d[k] = v;
            }
            return d;
        };
        var a = read(before); var b = read(after);
        bool same = a.Count == b.Count;
        if (same) foreach (var kv in a) { string v; if (!b.TryGetValue(kv.Key, out v) || v != kv.Value) { same = false; break; } }
        if (same) return null;
        return "\"" + now + "\" has a seed of its own, so the Randomizer page now shows that seed's settings, not the ones you had.\n\n" +
               "The settings you had are kept with \"" + was + "\": choose that save again and they are back.\n\n" +
               "To play \"" + now + "\" with other settings, change them and press New seed (that replaces its seed).";
    }
    // Select, and what to tell the player after it (SettingsNote): note is null when there is nothing to say
    public static string SelectSaying(string dir, string saveFolder, string name, out string note) {
        note = null;
        string was = Current(dir, saveFolder);
        var before = saveFolder == Rando ? SeedLines(dir) : null;
        string error = Select(dir, saveFolder, name);
        if (error == null && saveFolder == Rando) note = SettingsNote(saveFolder, was, name, HasSeed(dir, name), before, SeedLines(dir));
        return error;
    }
    public static string Select(string dir, string saveFolder, string name) {
        if (UpdateState.Unfinished(dir)) return UpdateState.Says;
        if (SaveSlots.Stopped(dir) != null) return SaveSlots.Stopped(dir);
        string current;
        var names = Names(dir, saveFolder, out current);
        int at = names.FindIndex(n => Same(n, name));
        if (at < 0) return "That save is not there any more.";
        if (Same(current, names[at])) return null;
        string game = Path.Combine(dir, "user", saveFolder), root = Root(dir, saveFolder);
        string outTo = Path.Combine(root, current), from = Path.Combine(root, names[at]);
        // (the randomizer's record of the checks collected is its save's)
        string record = saveFolder == "save_rando" ? Path.Combine(dir, "rando", "collected.txt") : null;
        var moves = new List<string[]>();
        var made = new List<string>();
        SavePlan.Plan plan = null;
        try {
            Directory.CreateDirectory(root);
            if (HasFiles(game) && Directory.Exists(outTo)) return "\"" + current + "\" has saves waiting already, so nothing was changed. Look in:\n" + outTo;
            CheckClosed(dir);
            string mod = SeedMod(dir), held = Path.Combine(dir, "mods", ".s"), stage = Stage(dir), copy = SwapNames(dir, mod)[0];
            if (saveFolder == Rando) {
                // (the save that goes out keeps the seed it was last played on, kept at its Play; one never played from here,
                //  the seed there is now)
                bool none = !SeedKept(dir, current);
                if (none && HasFiles(game) && SeedBad(dir) && RandoOn(dir)) return NotFinished(current);
                LiveSettle(dir);
                if (none) SeedKeep(dir, current);
                else if (HasFiles(game)) SeedRepair(dir, current);   // (an older launcher's copy could stop part way)
                // (a damaged copy never stops a change of save: the seed there is, is set aside when no copy is the same)
                string state = SeedState(dir, current);
                if (SeedKept(dir, names[at]))
                    Protect(dir, mod, "\"" + current + "\" was played, then another save was chosen.", null, HasFiles(game) && state != "whole" && state != "none");
                var left = new List<string> { held };   // (what a stopped change left: safe first, or it stays)
                if (Directory.Exists(mod)) left.Add(SwapNames(dir, mod)[1]);
                if (Directory.Exists(stage)) foreach (string d in Directory.GetDirectories(stage))
                    if (Path.GetFileName(d).StartsWith("rando-seed") || Path.GetFileName(d) == "played") left.Add(d);
                foreach (string path in left)
                    if (Directory.Exists(path)) {
                        Protect(dir, path, "It was left by a change that was stopped.", null, !path.EndsWith(".new"));
                        if (Path.GetDirectoryName(path) == Path.GetDirectoryName(mod)) TakeAway(dir, path);
                        else RemoveTree(path);   // (the stage's: mods\ can be on another drive, or not be there)
                    }
                RemoveTree(SwapNames(dir, mod)[2]);   // (one that was being taken away: it is safe elsewhere)
                SeedSettle(dir, names[at]);
            }
            CheckClosed(dir);
            if (HasFiles(stage)) {   // (an old change's other files: they stay, in a folder of their own. That one ended well, or it would be Stopped)
                int n = 1;
                while (Directory.Exists(stage + "_" + n)) n++;
                Directory.Move(stage, stage + "_" + n);
            } else RemoveTree(stage);
            // ---- all that has to be copied or written, made beside its place (SavePlan) ----
            foreach (string folder in new[] { stage, Path.Combine(dir, "rando"), Path.Combine(dir, "mods") }) Directory.CreateDirectory(folder);
            made.Add(stage);
            Action<string, string[]> ready = delegate(string path, string[] lines) {   // (the file's next text, ready beside it, and its moves)
                foreach (string end in new[] { SavePlan.NewEnd, SavePlan.OldEnd }) if (File.Exists(path + end)) File.Delete(path + end);   // (an old change's: that one is over)
                made.Add(path + SavePlan.NewEnd);
                SavePlan.At("write " + path);
                WriteWhole(path + SavePlan.NewEnd, lines);
                SaveBackup.Flush(new[] { path + SavePlan.NewEnd });
                if (File.Exists(path)) moves.Add(new[] { path, path + SavePlan.OldEnd });
                moves.Add(new[] { path + SavePlan.NewEnd, path });
            };
            if (Directory.Exists(game)) moves.Add(new[] { game, HasFiles(game) ? outTo : Path.Combine(stage, "empty") });
            if (Directory.Exists(from)) moves.Add(new[] { from, game });
            else {
                Directory.CreateDirectory(Path.Combine(stage, "new"));
                moves.Add(new[] { Path.Combine(stage, "new"), game });
            }
            if (record != null)
                foreach (var m in new[] { new[] { outTo + ".collected.txt", Path.Combine(stage, "old_record.txt") }, new[] { record, outTo + ".collected.txt" },
                                          new[] { from + ".collected.txt", record } })
                    if (File.Exists(m[0])) moves.Add(m);
            if (saveFolder == Rando && SeedKept(dir, names[at])) {   // (its seed and settings, or both as they were)
                string kept = Path.Combine(SeedRoot(dir), names[at]);
                bool files = Directory.Exists(kept);
                RemoveTree(copy);
                if (files) {
                    made.Add(copy);
                    SavePlan.At("copy");
                    SafeCopy(kept, copy);
                }
                if (Directory.Exists(mod)) moves.Add(new[] { mod, held });   // (beside it: mods\ can be on another drive than user\)
                if (files) moves.Add(new[] { copy, mod });
                ready(OptionsFile(dir), OptionsWith(dir, File.ReadAllLines(kept + ".txt")));
            }
            ready(ListFile(dir, saveFolder), ListLines(names[at], names, Slots(dir, saveFolder)));
            CheckClosed(dir);
            plan = SavePlan.Write(dir, current, names[at], moves);
            // ---- and now only moves ----
            SavePlan.Run(dir, plan, delegate { CheckClosed(dir); });
            return null;
        } catch (Exception ex) {
            if (!SaveBackup.Ours(ex)) throw;
            if (!File.Exists(Switching(dir))) {   // (nothing was moved, or all of it is done)
                if (plan == null) foreach (string path in made)
                    try { if (File.Exists(path)) File.Delete(path); else RemoveTree(path); } catch (Exception left) { if (!SaveBackup.Ours(left)) throw; }
                return ex.Message;
            }
            if (ex is NotNow)
                return "Changing the save stopped part way: " + ex.Message + "\n\nClose the game. The next time the launcher is started, it asks to undo the change. Don't start " +
                       "the game any other way before that.";
            try {
                SavePlan.Undo(dir, plan ?? SavePlan.Read(dir), delegate { CheckClosed(dir); });
                return ex.Message;
            } catch (Exception again) {
                if (!(again is SavePlan.NotProved) && !SaveBackup.Ours(again)) throw;
                return "Changing the save failed (" + ex.Message + "), and it could not all be put back (" + again.Message + ").\n\nNothing more will be changed. Keep the game " +
                       "folder as it is, with all its saves. The next time the launcher is started, it asks to undo the change if that is safe. If it can't, ask for " +
                       "help:\nhttps://github.com/zoider10-cmd/WillowWoods/issues";
            }
        }
    }
}

// (Willow Woods) A change of save, written down before it begins: builder/linux/willow_plan.py's, in the same file (each can
// undo the other's). Its notes there say why each rule is there. After the plan there are only moves, each on one drive
public static class SavePlan {
    const string First = "willow-switch 1", Help = "https://github.com/zoider10-cmd/WillowWoods/issues";
    public const string NewEnd = ".wnew", OldEnd = ".wold";   // (a file's next text, ready beside it, and its last one)
    static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);
    public static Action<string> At = delegate { };   // (a check's: told of each step just before it, and can stop it)

    // the places aren't as one point of the plan says: where it stopped can't be told
    public class NotProved : Exception { public NotProved(string why) : base(why) { } }
    public class Plan {
        public string From = "?", To = "?";
        public List<string[]> Moves = new List<string[]>();   // (source, target, what is moved)
    }

    static string Path_(string dir, string rel) { return Path.Combine(dir, rel.Replace('/', '\\')); }
    static bool There(string path) { return File.Exists(path) || Directory.Exists(path); }
    static bool IsLink(string path) { return (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0; }
    static string Hex(byte[] hash) { return BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant(); }
    static string Sha(string path) {
        using (var sha = System.Security.Cryptography.SHA256.Create())
        using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) return Hex(sha.ComputeHash(f));
    }
    // (where a link leads is never looked at, only what it is: Windows says that in its own words, so one of Linux's isn't the same)
    static string LinkSha(string path) {
        using (var sha = System.Security.Cryptography.SHA256.Create()) return Hex(sha.ComputeHash(new UTF8Encoding(false).GetBytes(SaveBackup.Real(path))));
    }
    static void Files(string top, string rel, List<string> found) {
        foreach (var e in new DirectoryInfo(Path.Combine(top, rel.Replace('/', '\\'))).GetFileSystemInfos()) {
            string at = rel.Length == 0 ? e.Name : rel + "/" + e.Name;
            if ((e.Attributes & FileAttributes.Directory) != 0 && (e.Attributes & FileAttributes.ReparsePoint) == 0) Files(top, at, found);
            else found.Add(at);
        }
    }
    static int Bytes(byte[] a, byte[] b) {
        for (int i = 0; i < a.Length && i < b.Length; i++) if (a[i] != b[i]) return a[i] - b[i];
        return a.Length - b.Length;
    }
    // what is there: null, or a file's, a folder's or a link's SHA-256 (a folder's: each file's path and SHA-256, in their bytes' order)
    public static string What(string path) {
        if (!There(path)) return null;
        if (IsLink(path)) return "link " + LinkSha(path);
        if (File.Exists(path)) return "file " + Sha(path);
        var names = new List<string>();
        Files(path, "", names);
        var keyed = names.ConvertAll(n => new KeyValuePair<byte[], string>(Utf8.GetBytes(n), Path_(path, n)));
        keyed.Sort((a, b) => Bytes(a.Key, b.Key));
        using (var all = new MemoryStream()) {
            foreach (var one in keyed) {
                all.Write(one.Key, 0, one.Key.Length);
                byte[] rest = Encoding.ASCII.GetBytes("\0" + (IsLink(one.Value) ? LinkSha(one.Value) : Sha(one.Value)) + "\n");
                all.Write(rest, 0, rest.Length);
            }
            using (var sha = System.Security.Cryptography.SHA256.Create()) return "dir " + Hex(sha.ComputeHash(all.ToArray()));
        }
    }

    // each place the plan names, and what must be there (null: nothing) once its first `point` moves are made. null: it is no plan
    public static Dictionary<string, string> Places(Plan plan, int point) {
        var found = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var m in plan.Moves) { found[m[0]] = null; found[m[1]] = null; }
        for (int n = 0; n < plan.Moves.Count; n++) {
            string rel = plan.Moves[n][n < point ? 1 : 0];
            if (found[rel] != null) return null;
            found[rel] = plan.Moves[n][2];
        }
        return found;
    }
    static bool Same(Dictionary<string, string> a, Dictionary<string, string> b) {
        foreach (var e in a) if (b[e.Key] != e.Value) return false;   // (the same plan's: the same places)
        return true;
    }
    // how many of its moves are made, when every place is as just one point of it says
    public static int Where(string dir, Plan plan) {
        var now = new Dictionary<string, string>(StringComparer.Ordinal);
        try { foreach (string rel in Places(plan, 0).Keys) now[rel] = What(Path_(dir, rel)); }
        catch (Exception ex) { if (!SaveBackup.Ours(ex)) throw; throw new NotProved("a file can't be read: " + ex.Message); }
        int found = -1;
        for (int n = 0; n <= plan.Moves.Count; n++)
            if (Same(Places(plan, n), now)) { if (found >= 0) throw new NotProved("something was changed since"); found = n; }
        if (found < 0) throw new NotProved("something was changed since");
        return found;
    }
    static bool Safe(string rel) {
        if (rel.IndexOfAny(new[] { '\\', ':', '|', '\r', '\n' }) >= 0) return false;
        string[] parts = rel.Split('/');
        foreach (string p in parts) if (p == "" || p == "." || p == "..") return false;
        const string options = "hookshot_options.ini";
        return parts.Length > 1 ? parts[0] == "user" || parts[0] == "mods" || parts[0] == "rando" : rel == options || rel == options + NewEnd || rel == options + OldEnd;
    }
    static Plan Checked(Plan plan) {
        var points = new List<Dictionary<string, string>>();
        bool good = plan.Moves.Count > 0;
        foreach (var m in plan.Moves)
            good = good && m.Length == 3 && Safe(m[0]) && Safe(m[1]) && m[2] != null && (m[2].StartsWith("file ") || m[2].StartsWith("dir ") || m[2].StartsWith("link "));
        for (int n = 0; good && n <= plan.Moves.Count; n++) {
            var p = Places(plan, n);
            good = p != null && !points.Exists(o => Same(o, p));
            points.Add(p);
        }
        if (!good) throw new FormatException("it isn't a plan");
        return plan;
    }

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern bool MoveFileEx(string from, string to, uint flags);
    // (never over anything, never to another drive by copying, and on the drive when it returns: 8, write through)
    static void MoveOne(string from, string to) {
        At("move " + from + " -> " + to);
        if (There(to)) throw new IOException(to + " is there");
        if (!MoveFileEx(from, to, 8)) throw new IOException(new System.ComponentModel.Win32Exception().Message + " (" + from + ")");
    }

    // the plan of these moves (source and target, paths of the game's), whole and on the drive before it is used
    public static Plan Write(string dir, string from, string to, List<string[]> moves) {
        var plan = new Plan { From = from, To = to };
        foreach (var m in moves) {
            string a = m[0].Substring(dir.TrimEnd('\\').Length + 1), b = m[1].Substring(dir.TrimEnd('\\').Length + 1);
            plan.Moves.Add(new[] { a.Replace('\\', '/'), b.Replace('\\', '/'), What(m[0]) });
        }
        Checked(plan);
        if (Where(dir, plan) != 0) throw new FormatException("it would not begin at its beginning");
        var lines = new List<string> { First, "from=" + from, "to=" + to };
        foreach (var m in plan.Moves) lines.Add("move " + string.Join("|", m));
        lines.Add("end " + lines.Count);
        string path = SaveSlots.Switching(dir), part = path + ".part";
        At("plan " + part);
        byte[] data = Utf8.GetBytes(string.Join("\n", lines.ToArray()) + "\n");
        using (var f = new FileStream(part, FileMode.Create, FileAccess.Write, FileShare.None)) { f.Write(data, 0, data.Length); f.Flush(true); }
        MoveOne(part, path);
        return plan;
    }
    // the plan there is. FormatException: it isn't whole, or is an older version's mark
    public static Plan Read(string dir) {
        string[] lines;
        try { lines = File.ReadAllText(SaveSlots.Switching(dir), Utf8).Split('\n'); }
        catch (ArgumentException) { lines = new[] { "" }; }   // (not text)
        int n = lines.Length;
        if (n < 3 || lines[0] != First || lines[n - 1] != "" || lines[n - 2] != "end " + (n - 2)) throw new FormatException("what was written down isn't whole, or an older version wrote it");
        var plan = new Plan();
        for (int i = 1; i < n - 2; i++) {
            if (lines[i].StartsWith("move ")) plan.Moves.Add(lines[i].Substring(5).Split('|'));
            else if (lines[i].StartsWith("from=")) plan.From = lines[i].Substring(5);
            else if (lines[i].StartsWith("to=")) plan.To = lines[i].Substring(3);
        }
        return Checked(plan);
    }

    // its moves made. closed() is asked before each: when that throws, it stops there. Any other error too: undo it
    public static void Run(string dir, Plan plan, Action closed) {
        foreach (var m in plan.Moves) { closed(); MoveOne(Path_(dir, m[0]), Path_(dir, m[1])); }
        Finish(dir, plan);
    }
    // its moves undone, the last first. NotProved: nothing was moved
    public static void Undo(string dir, Plan plan, Action closed) {
        for (int n = Where(dir, plan) - 1; n >= 0; n--) { closed(); MoveOne(Path_(dir, plan.Moves[n][1]), Path_(dir, plan.Moves[n][0])); }
        Finish(dir, plan);
    }
    static void Finish(string dir, Plan plan) {
        At("done");
        File.Delete(SaveSlots.Switching(dir));
        try { Clear(dir, plan); } catch (Exception ex) { if (!SaveBackup.Ours(ex)) throw; }   // (it takes room, and the next change takes it away)
    }
    // what a change that is over leaves: its copies, old texts, and the seed that was played (it was protected first)
    static void Clear(string dir, Plan plan) {
        foreach (var m in plan.Moves) for (int i = 0; i < 2; i++) {
            string path = Path_(dir, m[i]);
            if ((m[i].EndsWith(NewEnd) || m[i].EndsWith(OldEnd)) && File.Exists(path)) { At("clear " + path); File.SetAttributes(path, FileAttributes.Normal); File.Delete(path); }
            else if ((m[i] == "mods/.n" || m[i] == "mods/.s") && Directory.Exists(path)) SaveSlots.TakeAway(dir, path);
        }
        At("clear stage");
        SaveSlots.RemoveTree(SaveSlots.Stage(dir));
    }

    // Whether no change of save is cut short any more: one that was done is finished, and any other is undone after asking,
    // when that is proved. ask(words): true to undo it. The backup is made before this (LauncherForm.OnShown, OnPlay)
    public static bool Recover(string dir, Func<string, bool> ask, Action<string> tell, Action closed) {
        if (!File.Exists(SaveSlots.Switching(dir))) return true;
        try {
            var plan = Read(dir);
            if (Where(dir, plan) == plan.Moves.Count) { closed(); Finish(dir, plan); return true; }
            if (!ask("Changing from \"" + plan.From + "\" to \"" + plan.To + "\" was cut short. Every file was checked, and it can be undone: \"" + plan.From +
                     "\" is then the save played, with its progress, Tracker record, seed and settings, as before.\n\nUntil it is undone, no save is changed " +
                     "and the game isn't started.\n\nUndo it? (Recommended)")) return false;
            closed();
            Undo(dir, plan, closed);
            return true;
        } catch (Exception ex) {
            if (!(ex is NotProved) && !SaveBackup.Ours(ex)) throw;
            tell(ex is SaveSlots.NotNow ? ex.Message :
                 "Changing the save was cut short, so no save is changed and the game isn't started: the saves may be in the wrong places. It can't be put right by itself: " +
                 ex.Message + ".\n\nKeep the game folder as it is, with all its saves, and ask for help:\n" + Help + "\n\nWhat was being done is in:\n" + SaveSlots.Switching(dir));
            return false;
        }
    }
}

// (Willow Woods) The backup made before this version first changes a save, a seed, a record or a setting: builder/linux/
// willow_backup.py's, in the same files (each reads the other's). Its notes there say why each rule is there.
public static class SaveBackup {
    public const int Step = 1;   // (willow_backup.py STEP: one more with each release that changes saves in a new way)
    const string ListName = "backup.txt", MarkName = "unfinished.txt", First = "willow-backup 1";
    public const string Unfinished = "A Willow Woods backup that isn't finished. It can be replaced.";
    static readonly string[][] Areas = { new[] { "s", "user/save_slots" }, new[] { "c", "user/save_copies" }, new[] { "m", "mods/rando-seed" },
                                         new[] { "a", "user/willow_seeds_set_aside" } };
    // (a seed, or what is made from one: left out of an incomplete backup when there is no room for it)
    static readonly string[] Big = { "user/save_slots/seeds/", "user/save_slots/.n/", "user/save_slots/.o/", "user/save_slots/.g/", "user/save_slots/.d/", "user/willow_seeds_set_aside/", "user/willow_stage", "mods/" };
    static readonly string[] Trees = { "user/save", "user/save.old", "user/save_rando", "user/save_rando.old", "user/save_mq", "user/save_mq.old",
        "user/save_slots", "user/save_copies", "user/willow_seeds_set_aside", "mods/rando-seed", "mods/.n", "mods/.o", "mods/.d", "mods/.s" };
    static readonly string[] Written = { "hookshot_options.ini", "hookshot_cosmetics.ini", "hookshot_env.txt", "language.txt", "rando_last_settings.txt",
        "item_slots.txt", "wheel_layout.txt", "hookshot_version.txt", "user/play_mode.txt", "user/hookshot_options.ini", "user/mouse_sens.txt",
        "user/willow_switching.txt", "rando/collected.txt", "rando/junk.txt", "rando/doors_seen.txt", "rando/boss_rooms_seen.txt", "rando/hints_heard.txt",
        "rando/run_stats.txt", "rando/my_check_rules.txt", "rando/launcher_played.txt", "rando/last_run.txt", "rando/last_cosmetics.txt" };
    static readonly string[] Ends = { "", ".part", ".new", ".back", ".hosnew", ".wnew", ".wold" };   // (what a stopped write leaves)
    static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);   // (a name it can't write is an error)
    const string Help = "https://github.com/zoider10-cmd/WillowWoods/issues";

    // the backup can't be made, and why, in the player's words
    public class Failed : Exception { public Failed(string why) : base(why) { } }
    // the player chose Cancel as it was made: nothing was changed
    public class Cancelled : Exception { }
    class Meanwhile : Exception { public Meanwhile(Exception why) : base(why.Message, why) { } }
    public static Action<string> At = delegate { };   // (a check's: told of each step just before it, and can stop it)
    public static Func<string, long> Free = FreeOn;   // (a check's own in its place)

    public class Seen {
        public SortedDictionary<string, string> Files = new SortedDictionary<string, string>(StringComparer.Ordinal);   // (path: its size, times and place on the drive)
        public Dictionary<string, long> Sizes = new Dictionary<string, long>();
        public SortedDictionary<string, string> Links = new SortedDictionary<string, string>(StringComparer.Ordinal), Problems = new SortedDictionary<string, string>(StringComparer.Ordinal);
        public SortedSet<string> Dirs = new SortedSet<string>(StringComparer.Ordinal);
        public bool Same(Seen o) { return Text() == o.Text(); }
        string Text() {
            var t = new StringBuilder();
            foreach (var f in Files) t.Append(f.Key).Append('|').Append(f.Value).Append('\n');
            foreach (var f in Links) t.Append("link ").Append(f.Key).Append('|').Append(f.Value).Append('\n');
            foreach (var f in Problems) t.Append("problem ").Append(f.Key).Append('|').Append(f.Value).Append('\n');
            foreach (string d in Dirs) t.Append("dir ").Append(d).Append('\n');
            return t.ToString();
        }
    }
    class Entry { public string Sha; public long Size; }
    class Record {
        public Dictionary<string, string> About = new Dictionary<string, string>();
        public Dictionary<string, Entry> Files = new Dictionary<string, Entry>();
        public List<string> Dirs = new List<string>();
        public string Says(string word) { string v; return About.TryGetValue(word, out v) ? v : ""; }
    }

    public static string Root(string dir) { return Path.Combine(dir, "backups"); }
    static string At_(string top, string rel) { return Path.Combine(top, rel.Replace('/', '\\')); }
    // where a file of the game's folder is in a backup: no copy's path is too long where its source's isn't
    public static string Short(string rel) {
        foreach (var a in Areas) if (rel == a[1] || rel.StartsWith(a[1] + "/", StringComparison.Ordinal)) return a[0] + rel.Substring(a[1].Length);
        return "o/" + rel;
    }
    static bool IsBig(string rel) { foreach (string b in Big) if (rel.StartsWith(b, StringComparison.Ordinal)) return true; return false; }
    static string Full(string path) { string p = Path.GetFullPath(path); return p.Length > 3 ? p.TrimEnd('\\') : p; }
    static bool IsLink(string path) { return (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0; }
    static bool There(string path) { return File.Exists(path) || Directory.Exists(path); }

    // ---- where a path really is, and which file it is ----
    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern IntPtr CreateFile(string name, uint access, uint share, IntPtr security, uint how, uint flags, IntPtr template);
    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern uint GetFinalPathNameByHandle(IntPtr file, StringBuilder path, uint size, uint flags);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern bool GetDiskFreeSpaceEx(string folder, out ulong mine, out ulong total, out ulong free);
    // (through every link; as it is written when Windows can't say)
    public static string Real(string path) {
        path = Full(path);
        IntPtr h = CreateFile(path, 0, 7, IntPtr.Zero, 3, 0x02000000, IntPtr.Zero);   // (any sharing, as it is there, folders too)
        if (h == new IntPtr(-1)) return path;
        try {
            var found = new StringBuilder(32768);
            uint n = GetFinalPathNameByHandle(h, found, (uint)found.Capacity, 0);
            string real = n == 0 || n >= found.Capacity ? path : found.ToString();
            if (real.StartsWith(@"\\?\UNC\")) real = @"\\" + real.Substring(8);
            else if (real.StartsWith(@"\\?\")) real = real.Substring(4);
            return Full(real);
        } finally { CloseHandle(h); }
    }
    static bool Inside(string path, string top) {
        path = Real(Nearest(path)) + Full(path).Substring(Nearest(path).Length); top = Real(top);
        return string.Equals(path, top, StringComparison.OrdinalIgnoreCase) || path.StartsWith(top.TrimEnd('\\') + "\\", StringComparison.OrdinalIgnoreCase);
    }
    // (the path, or the folder above it that is there)
    static string Nearest(string path) {
        path = Full(path);
        while (!There(path)) { string up = Path.GetDirectoryName(path); if (up == null) break; path = up; }
        return path;
    }
    // (the space this account may use: GetDiskFreeSpaceEx knows its quota, and a drive mounted in a folder)
    static long FreeOn(string folder) {
        ulong mine, total, free;
        if (!GetDiskFreeSpaceEx(folder.TrimEnd('\\') + "\\", out mine, out total, out free)) throw new System.ComponentModel.Win32Exception();
        return (long)Math.Min(mine, (ulong)long.MaxValue);
    }

    // ---- what is there ----
    static string Stamp(string path, out long size) {
        var f = new FileInfo(path);
        size = f.Length;
        return size + " " + f.LastWriteTimeUtc.Ticks + " " + f.CreationTimeUtc.Ticks;
    }
    static void Note(Seen seen, string rel, string path) {
        try { Utf8.GetByteCount(rel); } catch (EncoderFallbackException) { seen.Problems[rel.Length + " letters, one of which can't be written"] = "its name can't be listed"; return; }
        long size;
        seen.Files[rel] = Stamp(path, out size);
        seen.Sizes[rel] = size;
    }
    static void Walk(Seen seen, string dir, string rel) {
        seen.Dirs.Add(rel);
        try {
            foreach (var e in new DirectoryInfo(At_(dir, rel)).GetFileSystemInfos()) {
                string at = rel + "/" + e.Name;
                if ((e.Attributes & FileAttributes.ReparsePoint) != 0) seen.Problems[at] = "it is a link, which could lead anywhere";
                else if ((e.Attributes & FileAttributes.Directory) != 0) Walk(seen, dir, at);
                else Note(seen, at, e.FullName);
            }
        } catch (Exception ex) {
            if (!Ours(ex)) throw;
            seen.Problems[rel] = ex.Message;
        }
    }
    public static bool Ours(Exception ex) {
        return ex is IOException || ex is UnauthorizedAccessException || ex is System.ComponentModel.Win32Exception || ex is System.Security.SecurityException ||
               ex is FormatException || ex is ArgumentException || ex is NotSupportedException || ex is OverflowException;
    }
    // every file, folder and link a backup holds, and what can't be held
    public static Seen Look(string dir, string place) {
        var seen = new Seen();
        var tops = new List<string>(Trees);
        foreach (var pair in new[] { new[] { "user", "willow_stage*" }, new[] { "rando", "test_*.txt" } })
            if (Directory.Exists(Path.Combine(dir, pair[0])))
                foreach (string p in Directory.GetFileSystemEntries(Path.Combine(dir, pair[0]), pair[1])) tops.Add(pair[0] + "/" + Path.GetFileName(p));
        foreach (string w in Written) foreach (string end in Ends) tops.Add(w + end);
        foreach (string rel in tops) {
            string[] parts = rel.Split('/');
            bool good = true;
            for (int n = 1; n <= parts.Length && good; n++) {   // (a link here is the player's own, such as mods\ on another drive: followed, and said)
                string at = string.Join("/", parts, 0, n), path = At_(dir, at);
                try { if (!IsLink(path)) continue; } catch (Exception ex) { if (!Ours(ex)) throw; break; }   // (not there)
                string target = Real(path);
                if (!There(path) || Inside(place, target) || Inside(target, place) || Inside(dir, target)) {
                    seen.Problems[at] = "it is a link that can't be followed (to " + target + ")";
                    good = false;
                } else seen.Links[at] = target;
            }
            string whole = At_(dir, rel);
            if (!good || !There(whole)) continue;
            try {
                if (Directory.Exists(whole)) Walk(seen, dir, rel);
                else Note(seen, rel, whole);
            } catch (Exception ex) {
                if (!Ours(ex)) throw;
                seen.Problems[rel] = ex.Message;
            }
        }
        return seen;
    }

    // ---- one that is made ----
    static Record Read(string top) {
        string[] lines = File.ReadAllText(Path.Combine(top, ListName), Utf8).Split('\n');
        int n = lines.Length;
        if (n < 3 || lines[0] != First || lines[n - 1] != "" || lines[n - 2] != "end " + (n - 2)) throw new FormatException("its list isn't whole");
        var found = new Record();
        for (int i = 1; i < n - 2; i++) {
            int at = lines[i].IndexOf(' ');
            string word = at < 0 ? lines[i] : lines[i].Substring(0, at), rest = at < 0 ? "" : lines[i].Substring(at + 1);
            if (word == "file") {
                string[] f = rest.Split(new[] { ' ' }, 3);
                found.Files[f[2]] = new Entry { Sha = f[0], Size = long.Parse(f[1], CultureInfo.InvariantCulture) };
            } else if (word == "dir") found.Dirs.Add(rest);
            else if (word != "link" && word != "missing") found.About[word] = rest;
        }
        return found;
    }
    static string Hex(byte[] hash) {
        var t = new StringBuilder();
        foreach (byte b in hash) t.Append(b.ToString("x2"));
        return t.ToString();
    }
    static string Sha(string path) {
        using (var sha = System.Security.Cryptography.SHA256.Create()) using (var f = File.OpenRead(path)) return Hex(sha.ComputeHash(f));
    }
    // it is there as its list says: each file with its size (full: and its SHA-256). Else it throws
    static Record Checked(string top, bool full) {
        var r = Read(top);
        foreach (var f in r.Files) {
            string path = At_(top, Short(f.Key));
            if (new FileInfo(path).Length != f.Value.Size || full && Sha(path) != f.Value.Sha) throw new FormatException(f.Key + " isn't as it was");
        }
        return r;
    }
    public static bool Right(string top) { try { Checked(top, true); return true; } catch (Exception ex) { if (!Ours(ex)) throw; return false; } }
    static List<int> Numbered(string place) {
        var found = new List<int>();
        int n;
        if (Directory.Exists(place)) foreach (string d in Directory.GetDirectories(place))
            if (int.TryParse(Path.GetFileName(d), NumberStyles.None, CultureInfo.InvariantCulture, out n)) found.Add(n);
        found.Sort();
        return found;
    }
    static string Name(int n) { return n.ToString("00", CultureInfo.InvariantCulture); }
    // [step, id, folder] of the backups in folders the player chose
    static List<string[]> Elsewhere(string dir) {
        var found = new List<string[]>();
        string path = Path.Combine(Root(dir), "elsewhere.txt");
        if (File.Exists(path)) foreach (string l in File.ReadAllLines(path)) { string[] f = l.Split(new[] { '|' }, 3); if (f.Length == 3) found.Add(f); }
        return found;
    }
    // "whole", "incomplete" (the player chose to go on with one) or null: the backup there is for this step
    public static string Found(string dir) {
        string best = null;
        var all = new List<string[]>();
        foreach (int n in Numbered(Root(dir))) all.Add(new[] { null, Path.Combine(Root(dir), Name(n)) });
        foreach (var e in Elsewhere(dir)) if (e[0] == Step.ToString()) all.Add(new[] { e[1], e[2] });
        foreach (var one in all) {
            Record r;
            try { r = Checked(one[1], false); } catch (Exception ex) { if (!Ours(ex)) throw; continue; }
            if (r.Says("step") != Step.ToString() || one[0] != null && r.Says("id") != one[0]) continue;
            if (r.Says("whole") == "yes") return "whole";
            best = "incomplete";
        }
        return best;
    }
    static bool Earlier(string dir) {
        foreach (int n in Numbered(Root(dir))) {
            try { if (Read(Path.Combine(Root(dir), Name(n))).Says("step") == Step.ToString()) return true; }
            catch (Exception ex) { if (!Ours(ex)) throw; return true; }
        }
        return Elsewhere(dir).Exists(e => e[0] == Step.ToString());
    }

    static string How() {
        var move = new List<string>(Trees);
        move.Add("user/willow_stage*"); move.AddRange(Written); move.Add("rando/test_*.txt");
        var t = new StringBuilder("How to restore this backup\n\n" +
            "Restore all of it together, never one save alone: a save, its seed, its Tracker record and its settings belong together.\n" +
            "Anything you did after this backup was made isn't in it. If backup.txt says \"whole no\", it also lists what is missing: ask for help first.\n\n" +
            "1. Close the game, its menu or launcher and the Tracker. Let your file manager show hidden files: some names below start with a dot.\n" +
            "2. Don't delete anything. Make a new folder called \"before restore\" BESIDE the game folder, never in it (what is put in its mods folder\n" +
            "   is loaded by the game). From the game folder, move each of these that is there into it, keeping the folders they are in (so\n" +
            "   user/save_rando goes to before restore/user/save_rando). A * is any letters. Move each .txt and .ini file's leftovers too: the same\n" +
            "   name with .part, .new, .back, .hosnew, .wnew or .wold after it.\n");
        foreach (string m in move) t.Append("    - " + m + "\n");
        t.Append("3. Copy these folders out of this backup into the game folder, each to the place and name on the right. Some may not be there:\n");
        foreach (var a in Areas) t.Append("   " + a[0] + "  ->  " + a[1] + "\n");
        t.Append("   o  ->  straight into the game folder\n" +
            "   For o, copy what is in it, not the folder itself. Its user, mods and rando folders join the ones that are there.\n" +
            "4. Keep \"before restore\". Start the game from its menu or launcher, as you always do.\n\n" +
            "If anything is unclear, stop, keep everything as it is, and ask for help: " + Help + "\n");
        return t.ToString();
    }

    // ---- making one ----
    static string MarkOf(string dir) { return Unfinished + "\n" + Real(dir) + "\n"; }
    static void Delete(string path) {
        At("delete " + path);
        File.SetAttributes(path, FileAttributes.Normal);
        File.Delete(path);
    }
    static void DeleteTree(string path) {
        if (!IsLink(path)) {
            foreach (string f in Directory.GetFiles(path)) Delete(f);
            foreach (string d in Directory.GetDirectories(path)) DeleteTree(d);
        }
        At("rmdir " + path);
        Directory.Delete(path, false);
    }
    // our own unfinished one of this game taken away, its mark last. Anything else there is an error, and stays
    static void Clear(string dir, string part) {
        if (!There(part)) return;
        string mark = Path.Combine(part, MarkName);
        bool ours = Directory.Exists(part) && !IsLink(part), marked = ours && File.Exists(mark) && !IsLink(mark);
        if (ours) {
            string text = marked ? File.ReadAllText(mark) : "", want = MarkOf(dir);
            ours = text == want || Directory.GetFileSystemEntries(part).Length == (marked ? 1 : 0) && want.StartsWith(text, StringComparison.Ordinal);   // (stopped as it was begun)
        }
        if (!ours) throw new Failed("There is something else in the backup's place: " + part + ". Move it, or choose another folder.");
        foreach (string f in Directory.GetFiles(part)) if (!string.Equals(f, mark, StringComparison.OrdinalIgnoreCase)) Delete(f);
        foreach (string d in Directory.GetDirectories(part)) DeleteTree(d);
        if (marked) Delete(mark);
        At("rmdir " + part);
        Directory.Delete(part, false);
    }
    static void Undo(string dir, string part) {
        try {
            Clear(dir, part);
            string up = Path.GetDirectoryName(part);
            if (Directory.Exists(up) && Directory.GetFileSystemEntries(up).Length == 0) Directory.Delete(up, false);
        } catch (Exception ex) { if (!Ours(ex) && !(ex is Failed)) throw; }
    }
    // the room the files need: each in whole blocks, a little more, and (in the game's folder) what the next Play needs
    static long Room(Seen seen, List<string> files, bool home) {
        long size = 4096L * seen.Dirs.Count + 400L * files.Count, biggest = 0;
        var seeds = new Dictionary<string, long>();
        foreach (string rel in files) {
            size += (seen.Sizes[rel] + 4095) / 4096 * 4096;
            if (!IsBig(rel)) continue;
            string[] parts = rel.Split('/');
            string key = string.Join("/", parts, 0, Math.Min(parts.Length, parts[0] == "user" ? 4 : 2));
            long had; seeds.TryGetValue(key, out had);
            seeds[key] = had + seen.Sizes[rel];
        }
        foreach (long v in seeds.Values) biggest = Math.Max(biggest, v);
        return size + size / 20 + (64L << 20) + (home ? 2 * biggest : 0);
    }
    class Unread : Exception { public Unread(string why) : base(why) { } }
    // the file copied: its SHA-256, or null when it changed meanwhile. Unread: the source can't be read
    static string CopyOne(string dir, string part, string rel, string was) {
        string source = At_(dir, rel), to = At_(part, Short(rel)), hash;
        long size;
        FileStream from;
        At("open " + rel);
        try {
            if (Stamp(source, out size) != was) return null;
            from = new FileStream(source, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete);   // (one open for writing can't be copied)
        } catch (Exception ex) { if (!Ours(ex)) throw; throw new Unread(ex.Message); }
        using (from) using (var sha = System.Security.Cryptography.SHA256.Create()) {
            Directory.CreateDirectory(Path.GetDirectoryName(to));
            using (var into = new FileStream(to, FileMode.Create, FileAccess.Write, FileShare.None)) {
                var data = new byte[1 << 20];
                while (true) {
                    int n;
                    At("read " + rel);
                    try { n = from.Read(data, 0, data.Length); } catch (Exception ex) { if (!Ours(ex)) throw; throw new Unread(ex.Message); }
                    if (n == 0) break;
                    sha.TransformBlock(data, 0, n, null, 0);
                    At("write " + rel);
                    into.Write(data, 0, n);
                }
                sha.TransformFinalBlock(new byte[0], 0, 0);
            }
            hash = Hex(sha.Hash);
        }
        At("copied " + rel);
        if (Stamp(source, out size) != was) return null;
        return hash;
    }
    // each file on the drive: many at once, as one by one takes long (on Linux, 343 files took 3 to 6 s so)
    public static void Flush(IEnumerable<string> paths) {
        try {
            System.Threading.Tasks.Parallel.ForEach(paths, new System.Threading.Tasks.ParallelOptions { MaxDegreeOfParallelism = 16 }, delegate(string path) {
                if ((File.GetAttributes(path) & FileAttributes.ReadOnly) != 0) File.SetAttributes(path, FileAttributes.Normal);
                using (var f = new FileStream(path, FileMode.Open, FileAccess.Write, FileShare.Read)) f.Flush(true);
            });
        } catch (AggregateException ex) { throw new IOException(ex.Flatten().InnerExceptions[0].Message, ex); }
    }
    static void WriteNew(string path, string text) {
        At("write " + path);
        byte[] data = Utf8.GetBytes(text);
        using (var f = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.None)) { f.Write(data, 0, data.Length); f.Flush(true); }
    }

    // a backup made in place (its backups\ or the same in a folder the player chose). partial: what can't be read, and the
    // seeds when there is no room for them, are left out and listed. said(how much of it is done, of 100)
    static void Make(string dir, string place, Action closed, bool partial, Action<int> said) {
        Action asked = delegate { try { closed(); } catch (Exception ex) { throw new Meanwhile(ex); } };
        string part = Path.Combine(place, "n");
        bool home = string.Equals(Full(place), Full(Root(dir)), StringComparison.OrdinalIgnoreCase);
        asked();
        var rows = new List<string>();
        foreach (var e in Elsewhere(dir)) rows.Add(string.Join("|", e));
        string top = null;
        try {
            foreach (string folder in new[] { place, Root(dir) })
                if (File.Exists(folder)) throw new Failed("There is a file where the backups go: " + folder + ". Move or rename it, then try again.");
            Clear(dir, part);
            Seen seen = null;
            SortedDictionary<string, string> missing = null;
            Dictionary<string, string> shas = null;
            string changed = "";
            for (int go = 0; go < 3 && changed != null; go++) {
                changed = null;
                seen = Look(dir, place);
                missing = new SortedDictionary<string, string>(seen.Problems, StringComparer.Ordinal);
                var files = new List<string>(seen.Files.Keys);
                if (missing.Count > 0 && !partial)
                    foreach (var m in missing) throw new Failed(m.Key + " can't be copied: " + m.Value + "." + (missing.Count > 1 ? " (And " + (missing.Count - 1) + " more.)" : ""));
                long free = Free(Nearest(place)), need = Room(seen, files, home);
                if (free < need && partial) {
                    foreach (string rel in files) if (IsBig(rel)) missing[rel] = "there was no room for it";
                    files.RemoveAll(IsBig);
                    need = Room(seen, files, false) - (60L << 20);
                }
                if (free < need) throw new Failed("It needs about " + ((need >> 20) + 1) + " MB, and " + place + " has " + (free >> 20) + " MB free.");
                At("mkdir " + part);
                Directory.CreateDirectory(part);
                WriteNew(Path.Combine(part, MarkName), MarkOf(dir));
                if (missing.Count == 0)   // (the empty ones too: undoing a change cut short needs them. Not those of seeds that are left out)
                    foreach (string d in seen.Dirs) Directory.CreateDirectory(At_(part, Short(d)));
                shas = new Dictionary<string, string>();
                for (int n = 0; n < files.Count && changed == null; n++) {
                    if (n % 100 == 0) { asked(); said(n * 80 / files.Count); }
                    string rel = files[n];
                    try {
                        string sha = CopyOne(dir, part, rel, seen.Files[rel]);
                        if (sha == null) changed = rel; else shas[rel] = sha;
                    } catch (Unread ex) {
                        if (!partial) throw new Failed(rel + " can't be read: " + ex.Message);
                        missing[rel] = ex.Message.Replace('\r', ' ').Replace('\n', ' ');
                        if (File.Exists(At_(part, Short(rel)))) Delete(At_(part, Short(rel)));
                    }
                }
                if (changed == null) {
                    var copies = new List<string>();
                    foreach (string rel in shas.Keys) copies.Add(At_(part, Short(rel)));
                    At("flush");
                    Flush(copies);
                    asked();
                    said(90);
                    foreach (var f in shas)   // (read again, once it is on the drive)
                        if (Sha(At_(part, Short(f.Key))) != f.Value) throw new Failed("The copy of " + f.Key + " isn't the same when it is read again. The drive may have a fault.");
                    var again = Look(dir, place);
                    if (!again.Same(seen)) {
                        changed = "a file or folder";
                        foreach (var f in seen.Files) { string v; if (!again.Files.TryGetValue(f.Key, out v) || v != f.Value) { changed = f.Key; break; } }
                    }
                }
                if (changed != null) Clear(dir, part);
            }
            if (changed != null) throw new Failed(changed + " changed while it was copied, three times. Close the game, and any program that could be using its files.");
            string id = Guid.NewGuid().ToString("N");
            var lines = new List<string> { First, "step " + Step, "id " + id, "made " + DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture),
                                           "of " + Real(dir), "whole " + (missing.Count > 0 ? "no" : "yes") };
            if (SaveSlots.Stopped(dir) != null) lines.Add("state a change of save was cut short before this");
            foreach (var l in seen.Links) lines.Add("link " + l.Key + "|" + l.Value);
            foreach (var m in missing) lines.Add("missing " + m.Key + "|" + m.Value.Replace('\r', ' ').Replace('\n', ' '));
            foreach (string d in seen.Dirs) lines.Add("dir " + d);
            var names = new List<string>(shas.Keys);
            names.Sort(StringComparer.Ordinal);
            foreach (string rel in names) lines.Add("file " + shas[rel] + " " + seen.Sizes[rel].ToString(CultureInfo.InvariantCulture) + " " + rel);
            lines.Add("end " + lines.Count);
            WriteNew(Path.Combine(part, "how to restore.txt"), How());
            WriteNew(Path.Combine(part, ListName), string.Join("\n", lines.ToArray()) + "\n");   // (last: all it names is on the drive)
            Checked(part, false);
            asked();
            var there = Numbered(place);
            top = Path.Combine(place, Name(there.Count > 0 ? there[there.Count - 1] + 1 : 1));
            if (!home) {   // (first: it counts only with the backup there, and one that isn't written down would be made again and again)
                Directory.CreateDirectory(Root(dir));
                SaveSlots.WriteWhole(Path.Combine(Root(dir), "elsewhere.txt"), new List<string>(rows) { Step + "|" + id + "|" + top }.ToArray());
            }
            At("name " + top);
            Directory.Move(part, top);
            try { Delete(Path.Combine(top, MarkName)); } catch (Exception ex) { if (!Ours(ex)) throw; }
            said(100);
        } catch (Exception ex) {
            Undo(dir, part);
            try {   // (where it was to be, taken back when it isn't there)
                if (top != null && !Directory.Exists(top) && Elsewhere(dir).Count != rows.Count)
                    SaveSlots.WriteWhole(Path.Combine(Root(dir), "elsewhere.txt"), rows.ToArray());
            } catch { }
            if (Ours(ex)) throw new Failed(ex.Message);
            throw;
        }
    }

    // Whether this version may go on to change things: there is a whole backup for its Step (made here when there is none), or
    // the player chose to go on with an incomplete one. Nothing else is changed. ask(words, whether the last choice is
    // there): "again", "folder", "without", or anything else to close; pick(): a folder, or null; run(work): runs it, and
    // gives work what tells how much is done. NotNow and Cancelled are the caller's
    public static bool Ensure(string dir, Func<string, bool, string> ask, Func<string> pick, Action<string> say, Action closed, Action<Action<Action<int>>> run) {
        if (Found(dir) != null) return true;
        bool was = Earlier(dir), atHome = false, atOther = false;
        string home = Root(dir), place = home, other = null, why = "";
        Func<string, bool, bool> made = delegate(string where, bool partial) {
            try { run(delegate(Action<int> said) { Make(dir, where, closed, partial, said); }); return true; }
            catch (Failed ex) { why = ex.Message; return false; }
            catch (Meanwhile ex) {
                var now = ex.InnerException as SaveSlots.NotNow;
                if (now != null) throw new SaveSlots.NotNow(now.Message);
                if (ex.InnerException is Cancelled) throw new Cancelled();
                throw;
            }
        };
        while (true) {
            if (made(place, false)) {
                if (was) say("The backup made before is gone or damaged, so a new one was made. It has everything as things are now, not as it was then. The old " +
                             "one was left as it is.");
                return true;
            }
            if (place == home) atHome = true; else atOther = true;
            while (true) {
                string words = "Before this version of " + Fork.Name + " first changes your saves, seeds, Tracker records or settings, it makes a backup of them. " +
                    "It couldn't, so nothing was changed:\n\n" + why + "\n\nYou can put it right and try again, or choose another folder, such as one on another drive.";
                var away = Elsewhere(dir).FindLast(e => e[0] == Step.ToString());
                if (away != null) words += "\n\nThe one made before was in:\n" + away[2] + "\nIf that drive isn't connected, connect it, then choose Try again.";
                bool last = atHome && atOther;
                if (last) words += "\n\nOr go on with an incomplete backup. It holds every save, record and setting that can be read, and lists what is missing. " +
                                   "What is missing from it can't be restored if something goes wrong.";
                string answer = ask(words, last);
                if (answer == "again") {
                    if (Found(dir) != null) return true;
                    break;
                }
                if (answer == "folder") {
                    string folder = pick();
                    if (string.IsNullOrEmpty(folder)) continue;
                    if (!Directory.Exists(folder) || Inside(folder, dir)) { why = folder + " can't be used: choose another folder, outside the game's."; continue; }
                    place = other = Path.Combine(folder, "Willow Woods backups");
                    break;
                }
                if (answer == "without" && last) {
                    if (made(home, true) || made(other, true)) return true;
                    continue;
                }
                return false;
            }
        }
    }
}

// The backup being made: how far it is, and Cancel, which changes nothing (SaveBackup.Make, on a thread of its own)
class BackupForm : Form {
    readonly ProgressBar bar = new ProgressBar { Bounds = new Rectangle(16, 92, 428, 20), Maximum = 100 };
    readonly Action<Action<int>> work;
    public volatile bool Stop;
    public Exception Error;
    bool done;
    public BackupForm(Action<Action<int>> work) {
        this.work = work;
        Text = Fork.Name; FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false; ControlBox = false;
        StartPosition = FormStartPosition.CenterParent; ClientSize = new Size(460, 166);
        BackColor = Color.FromArgb(28, 43, 22); ForeColor = Theme.Text; Font = new Font("Segoe UI", 10f);
        var cancel = new Button { Text = "Cancel", Bounds = new Rectangle(344, 124, 100, 30), FlatStyle = FlatStyle.Flat, BackColor = Theme.Card, ForeColor = Theme.Text };
        cancel.Click += (s, e) => { Stop = true; cancel.Enabled = false; cancel.Text = "Stopping..."; };
        Controls.AddRange(new Control[] { new Label { Bounds = new Rectangle(16, 14, 428, 72), Text = "Making a backup of your saves, seeds, Tracker records and settings, before this version " +
            "first changes them. It is made once for this version, and can take some minutes." }, bar, cancel });
        FormClosing += (s, e) => { if (!done) { Stop = true; e.Cancel = e.CloseReason == CloseReason.UserClosing; } };
    }
    protected override void OnShown(EventArgs e) {
        base.OnShown(e);
        var thread = new Thread(delegate() {
            try { work(Said); } catch (Exception ex) { Error = ex; }
            done = true;
            try { BeginInvoke((Action)Close); } catch (InvalidOperationException) { }
        });
        thread.IsBackground = false;   // (never cut off half way by the launcher's end)
        thread.Start();
    }
    void Said(int percent) { try { BeginInvoke((Action)delegate { bar.Value = Math.Max(0, Math.Min(100, percent)); }); } catch (InvalidOperationException) { } }
}

// The backup could not be made: what to do. The first choice is to try again; Esc and the window's cross close
class BackupAskForm : Form {
    public string Answer = "close";
    public BackupAskForm(string words, bool last) {
        Text = "The backup could not be made"; FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false;
        StartPosition = FormStartPosition.CenterParent; BackColor = Color.FromArgb(28, 43, 22); ForeColor = Theme.Text; Font = new Font("Segoe UI", 10f);
        var text = new TextBox { Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Bounds = new Rectangle(16, 14, 568, 250), Text = words.Replace("\n", "\r\n"),
                                 BackColor = Theme.Card, ForeColor = Theme.Text, TabStop = false };
        Controls.Add(text);
        int y = 276;
        var choices = new List<string[]> { new[] { "again", "Try again" }, new[] { "folder", "Put the backup in another folder..." },
                                           new[] { "page", "Open the download page (a newer version may help)" } };
        if (last) choices.Add(new[] { "without", "Go on with an incomplete backup (not recommended)" });
        choices.Add(new[] { "close", "Close" });
        foreach (var c in choices) {
            string tag = c[0];
            var b = new Button { Text = c[1], Bounds = new Rectangle(16, y, 568, 32), FlatStyle = FlatStyle.Flat, BackColor = tag == "again" ? Theme.Blue : Theme.Card, ForeColor = Color.White };
            b.Click += (s, e) => {
                if (tag == "page") {   // (in the browser: nothing is changed, and the choices stay)
                    try { Process.Start(Fork.Page); }
                    catch (Exception ex) { MessageBox.Show(this, "The page could not be opened (" + ex.Message + "). It is at:\n" + Fork.Page, Fork.Name); }
                    return;
                }
                Answer = tag; DialogResult = DialogResult.OK; Close();
            };
            Controls.Add(b);
            if (tag == "again") { AcceptButton = b; ActiveControl = b; }
            if (tag == "close") CancelButton = b;
            y += 38;
        }
        ClientSize = new Size(600, y + 8);
    }
}

// (a save that holds nothing yet is given its name before it is first played, as a new file is in the first Zelda: the
// slot is "Save N" until then)
class SaveNameForm : Form {
    public string Value;
    readonly TextBox name = new TextBox();

    readonly bool plain;   // (TextAsk: the words as typed, not cleaned as a save's name)
    public SaveNameForm(string title, string asks, string start, string go, bool plain) : this(title, asks, start, go) { this.plain = plain; }
    SaveNameForm(string title, string asks, string start, string go) {
        Text = title;
        FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(400, 150);
        BackColor = Color.FromArgb(28, 43, 22); ForeColor = Theme.Text; Font = new Font("Segoe UI", 10f);
        var top = new Label { Text = asks, AutoSize = true, Location = new Point(16, 16) };
        name.SetBounds(16, 46, 368, 26); name.MaxLength = 40; name.Text = start; name.SelectAll();
        name.BackColor = Color.FromArgb(40, 60, 32); name.ForeColor = Theme.Text; name.BorderStyle = BorderStyle.FixedSingle;
        var ok = new Button { Text = go, DialogResult = DialogResult.None };
        var cancel = new Button { Text = "Cancel", DialogResult = DialogResult.Cancel };
        foreach (var b in new[] { ok, cancel }) {
            b.FlatStyle = FlatStyle.Flat; b.BackColor = Color.FromArgb(52, 78, 41); b.ForeColor = Color.White;
            b.FlatAppearance.BorderColor = Color.FromArgb(101, 150, 80);
        }
        ok.SetBounds(158, 100, 110, 30); cancel.SetBounds(274, 100, 110, 30); ok.BackColor = Theme.Blue;
        Controls.AddRange(new Control[] { top, name, ok, cancel });
        AcceptButton = ok; CancelButton = cancel;
        ok.Click += (o, e) => { Value = plain ? name.Text.Trim() : SaveCopies.Clean(name.Text); DialogResult = DialogResult.OK; Close(); };
    }

    // A save's new name, asked and given (the Rename buttons). false: the player turned back or typed none.
    public static bool Rename(IWin32Window owner, string dir, string saveFolder, string name, ref string to) {
        string start = SaveSlots.Unnamed(name) ? "" : name;
        while (true) {
            using (var f = new SaveNameForm("Rename the save", "A new name for \"" + SaveSlots.Shown(name, false) + "\":", start, "Rename")) {
                if (f.ShowDialog(owner) != DialogResult.OK || f.Value.Length == 0) return false;
                if (f.Value == name) return false;
                string error = SaveSlots.Rename(dir, saveFolder, name, f.Value);
                if (error == null) { to = f.Value; return true; }
                MessageBox.Show(owner, error, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                start = f.Value;
            }
        }
    }

    // The save named `name` of that game, when it is empty and not named yet, is given the name the player types; with
    // none typed it keeps the one it has. false: the player turned back (nothing is played). ref name: the save's name
    // from then on.
    public static bool Ask(IWin32Window owner, string dir, string saveFolder, ref string name) {
        if (!SaveSlots.Unnamed(name) || !SaveSlots.IsEmpty(dir, saveFolder, name)) return true;
        while (true) {
            using (var f = new SaveNameForm("Name the new save", SaveSlots.Shown(name, true).Replace(":  empty", "") +
                                            " is empty. A name for the new game:", name, "Start")) {
                if (f.ShowDialog(owner) != DialogResult.OK) return false;
                if (f.Value.Length == 0) return true;   // (no name given: the slot keeps the one it has, "Save 3")
                string error = SaveSlots.Rename(dir, saveFolder, name, f.Value);
                if (error == null) { name = f.Value; return true; }
                MessageBox.Show(owner, error, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
        }
    }
}

// (SaveNameForm for any short text: the words typed, trimmed, or null when the player turned back. The Archipelago bar's
//  Set up asks the player's name with it)
// (Willow Woods co-op, asked 2026-12-05: the launcher's Co-op page. The co-op is Squadala!'s (https://github.com/daurosk/
//  oot-remake-multiplayer, GPL-3.0, by daurosk with DrHammer79 and others): its module hookshot_coop.dll beside the game reads
//  coop.ini beside it (server, name, password; no server: co-op off), its server coop\coop_server.exe, its puppet tool
//  coop\puppet_pack\build.py makes the other players' Link from this game folder's own romfs. This class holds the page's
//  choices, coop\launcher.ini, and the invite: one line "WWCOOP2 <invite code or -> <home address:port or -> <join password>
//  <seed ID or ->", made by the host's Copy invite and read by the guest's Paste invite. The invite code is the server's own
//  (coop_server --invite: this PC's internet address from a public STUN server, and the password), so the invite works from
//  anywhere: the guest's game joins by it through Squadala!'s join helper (straight in, or through both routers with an answer
//  code). The older one-network invite, "WWCOOP1 <address>:<port> <password> <seed>", is still read. Nothing of the game is in it)
static class CoopSetup {
    public const string InviteTag = "WWCOOP2", OldInviteTag = "WWCOOP1";
    // (Squadala!'s own port: a guest's join helper looks for the host on the home network at the invite's port and at this
    //  one, so players in one house find the host whatever port the router gave the invite. 27570 was the page's first one)
    public const int DefaultPort = 27510, FirstPort = 27570;
    public const string CodeLetters = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";   // (Squadala!'s server/nat_codes.hpp)
    public const string PuppetTitle = "0400486024DEC000";
    public class State {
        public string Mode = "off";        // (off, host, join)
        public string Name = "";
        public string JoinServer = "";     // (address:port, from the host's invite: the home network's)
        public string JoinCode = "";       // (the host's invite code, from the invite: over the internet. Then it is joined)
        public string JoinPassword = "";
        public string HostPassword = "";   // (made once, kept: the guests' invites stay good)
        public int Port = DefaultPort;
    }
    public static string IniFile(string dir) { return Path.Combine(dir, "coop.ini"); }
    public static string StateFile(string dir) { return Path.Combine(dir, "coop", "launcher.ini"); }
    public static string ServerExe(string dir) {
        string a = Path.Combine(dir, "coop", "coop_server.exe");
        return File.Exists(a) ? a : Path.Combine(dir, "coop_server.exe");
    }
    public static string HostWindow(string dir) { return Path.Combine(dir, "coop", "coop_host.py"); }
    public static string PuppetTool(string dir) { return Path.Combine(dir, "coop", "puppet_pack", "build.py"); }
    public static string PuppetDir(string dir) { return Path.Combine(dir, "mods", "contents", PuppetTitle, "coop-puppet"); }
    const string PuppetStampFile = "made_by_launcher.txt";

    static Dictionary<string, string> ReadKeys(string file) {
        var d = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        try {
            foreach (string raw in File.ReadAllLines(file)) {
                string line = raw.Trim();
                if (line.Length == 0 || line[0] == '#' || line[0] == ';') continue;
                int eq = line.IndexOf('=');
                if (eq <= 0) continue;
                d[line.Substring(0, eq).Trim()] = line.Substring(eq + 1).Trim();
            }
        } catch { }
        return d;
    }
    public static State Load(string dir) {
        var st = new State();
        var mine = ReadKeys(StateFile(dir));
        var ini = ReadKeys(IniFile(dir));
        string v;
        if (mine.TryGetValue("mode", out v) && (v == "off" || v == "host" || v == "join")) st.Mode = v;
        if (mine.TryGetValue("join_server", out v)) st.JoinServer = v;
        if (mine.TryGetValue("join_code", out v) && ValidCode(v)) st.JoinCode = v;
        if (mine.TryGetValue("join_password", out v)) st.JoinPassword = v;
        if (mine.TryGetValue("host_password", out v)) st.HostPassword = v;
        int port;
        if (mine.TryGetValue("port", out v) && int.TryParse(v, out port) && port > 0 && port < 65536 && port != FirstPort) st.Port = port;
        if (ini.TryGetValue("name", out v) && ValidName(v)) st.Name = v;
        if (!File.Exists(StateFile(dir))) {
            // (a folder set up by hand before the page: what its coop.ini says. A server here is a host's own, 127.0.0.1)
            string server;
            if (ini.TryGetValue("server", out server) && server.Length > 0) {
                string pw; ini.TryGetValue("password", out pw);
                if (server.StartsWith("127.0.0.1") || server.StartsWith("localhost")) { st.Mode = "host"; st.HostPassword = pw ?? ""; }
                else { st.Mode = "join"; st.JoinServer = server; st.JoinPassword = pw ?? ""; }
            }
        }
        if (st.Name.Length == 0) st.Name = DefaultName();
        // (a made password, or one of 20 letters or more: a shorter one keeps the join helper from looking for the host on
        //  the home network, whose every PC sees that look. The page's first ones had 12 letters: made again, once)
        if (st.HostPassword.Length < 20) st.HostPassword = NewPassword();
        return st;
    }
    public static void Save(string dir, State st) {
        Directory.CreateDirectory(Path.GetDirectoryName(StateFile(dir)));
        File.WriteAllText(StateFile(dir),
            "# The launcher's Co-op page (Willow Woods). coop.ini beside the game is written from it at Play.\n" +
            "mode=" + st.Mode + "\njoin_server=" + st.JoinServer + "\njoin_code=" + st.JoinCode + "\njoin_password=" + st.JoinPassword +
            "\nhost_password=" + st.HostPassword + "\nport=" + st.Port + "\n");
    }
    // (coop.ini for this Play: the page's server, name and password; every other line, the module's own, kept as it is.
    //  A guest with the host's invite code has no server line: last_invite and rejoin_once = 1 make the module join by the
    //  code once the game is up, through its join helper (the module reads no invite code in a server line). Its own
    //  last_invite, kept from a join, is taken away for Off and Host: the game loads co-op for it (host/coop_bridge.c))
    //  A guest on the same VPN as the host (Radmin VPN or Tailscale: the invite holds the host's VPN address, VpnServer) is
    //  given that address as its server line instead: the VPN carries the game when the routers let nothing through.
    public static void WriteIni(string dir, State st) { WriteIni(dir, st, VpnAddress()); }
    public static void WriteIni(string dir, State st, string ownVpn) {
        var keep = new List<string>();
        try {
            foreach (string raw in File.ReadAllLines(IniFile(dir))) {
                string k = raw.Trim(); int eq = k.IndexOf('=');
                k = eq > 0 ? k.Substring(0, eq).Trim().ToLowerInvariant() : "";
                if (k == "server" || k == "port" || k == "name" || k == "password" || k == "last_invite" || k == "rejoin_once") continue;
                keep.Add(raw);
            }
        } catch { }
        var lines = new List<string>();
        if (st.Mode == "host") { lines.Add("server = 127.0.0.1:" + st.Port); lines.Add("password = " + st.HostPassword); }
        string vpn = st.Mode == "join" ? VpnServer(st.JoinServer, ownVpn) : null;
        if (vpn != null) { lines.Add("server = " + vpn); lines.Add("password = " + st.JoinPassword); }
        else if (st.Mode == "join" && st.JoinCode.Length > 0) { lines.Add("last_invite = " + st.JoinCode); lines.Add("rejoin_once = 1"); }
        else if (st.Mode == "join") { lines.Add("server = " + HomeServer(st.JoinServer)); lines.Add("password = " + st.JoinPassword); }
        lines.Add("name = " + st.Name);
        lines.AddRange(keep);
        File.WriteAllText(IniFile(dir), string.Join("\n", lines) + "\n");
    }
    // (the module's rule, coop_settings.cpp ValidName: 1 to 16 characters, no control characters)
    public static bool ValidName(string n) {
        if (n == null) return false;
        n = n.Trim();
        if (n.Length < 1 || n.Length > 16) return false;
        foreach (char c in n) if (c < 0x20 || c == 0x7f || c == '=') return false;
        return true;
    }
    static string DefaultName() {
        string n = "";
        foreach (char c in Environment.MachineName) if (char.IsLetterOrDigit(c) || c == '-' || c == '_') n += c;
        if (n.Length == 0) n = "Player";
        return n.Length > 16 ? n.Substring(0, 16) : n;
    }
    // (20 of the code letters from the system's random source, 100 bits: Squadala!'s own made password (nat::make_password),
    //  which the invite code packs short and the join helper may look for on the home network with. 256 is 8 times 32: even)
    public static string NewPassword() {
        var b = new byte[20];
        using (var r = System.Security.Cryptography.RandomNumberGenerator.Create()) r.GetBytes(b);
        var sb = new StringBuilder();
        foreach (byte x in b) sb.Append(CodeLetters[x % CodeLetters.Length]);
        return sb.ToString();
    }
    // (an invite code as the server prints it: groups of the code letters joined by -)
    public static bool ValidCode(string c) {
        if (string.IsNullOrEmpty(c) || c.Length > 200) return false;
        int letters = 0;
        foreach (char x in c) {
            if (x == '-') continue;
            if (CodeLetters.IndexOf(x) < 0) return false;
            letters++;
        }
        return letters >= 16;
    }
    // (coop\invite.txt, written by the host's window (coop\coop_host.py) once the server has its invite code: the code, or
    //  none and why. null: no such file, the window is not up yet)
    public static string InviteFile(string dir) { return Path.Combine(Path.GetDirectoryName(ServerExe(dir)), "invite.txt"); }
    public static bool ReadInviteFile(string dir, out string code, out string why) {
        code = why = "";
        var d = ReadKeys(InviteFile(dir));
        if (!d.ContainsKey("code")) return false;
        code = ValidCode(d["code"]) ? d["code"] : "";
        string w; d.TryGetValue("why", out w); why = w ?? "";
        return true;
    }
    // (this PC's address on the home network: an IPv4 address of a card that is up and has a gateway; a private one first)
    public static string LanAddress() {
        string any = null;
        try {
            foreach (var nic in System.Net.NetworkInformation.NetworkInterface.GetAllNetworkInterfaces()) {
                if (nic.OperationalStatus != System.Net.NetworkInformation.OperationalStatus.Up) continue;
                if (nic.NetworkInterfaceType == System.Net.NetworkInformation.NetworkInterfaceType.Loopback ||
                    nic.NetworkInterfaceType == System.Net.NetworkInformation.NetworkInterfaceType.Tunnel) continue;
                var ip = nic.GetIPProperties();
                bool gateway = false;
                foreach (var g in ip.GatewayAddresses)
                    if (g.Address.AddressFamily == System.Net.Sockets.AddressFamily.InterNetwork && !g.Address.Equals(IPAddress.Any)) gateway = true;
                foreach (var u in ip.UnicastAddresses) {
                    if (u.Address.AddressFamily != System.Net.Sockets.AddressFamily.InterNetwork || IPAddress.IsLoopback(u.Address)) continue;
                    byte[] a = u.Address.GetAddressBytes();
                    if (a[0] == 169 && a[1] == 254) continue;   // (no address given: none)
                    bool priv = a[0] == 10 || (a[0] == 192 && a[1] == 168) || (a[0] == 172 && a[1] >= 16 && a[1] <= 31);
                    if (gateway && priv) return u.Address.ToString();
                    if (any == null) any = u.Address.ToString();
                }
            }
        } catch { }
        return any;
    }
    // (the free VPN an address belongs to, by its range: Radmin VPN gives 26.x.x.x, Tailscale 100.64.0.0/10; else null)
    public static string VpnName(string address) {
        IPAddress ip;
        if (string.IsNullOrEmpty(address) || !IPAddress.TryParse(address, out ip) || ip.AddressFamily != System.Net.Sockets.AddressFamily.InterNetwork) return null;
        byte[] a = ip.GetAddressBytes();
        if (a[0] == 26) return "Radmin VPN";
        if (a[0] == 100 && (a[1] & 0xC0) == 64) return "Tailscale";
        return null;
    }
    // (this PC's address on Radmin VPN or Tailscale, when one of them is on: a card that is up, named for it, with an address
    //  in its range (the name too: a provider's shared address (CGNAT) is in Tailscale's range as well); else null)
    public static string VpnAddress() {
        try {
            foreach (var nic in System.Net.NetworkInformation.NetworkInterface.GetAllNetworkInterfaces()) {
                if (nic.OperationalStatus != System.Net.NetworkInformation.OperationalStatus.Up) continue;
                string what = (nic.Name + " " + nic.Description).ToLowerInvariant();
                foreach (var u in nic.GetIPProperties().UnicastAddresses) {
                    string vpn = VpnName(u.Address.ToString());
                    if (vpn == null) continue;
                    if (what.Contains(vpn == "Radmin VPN" ? "radmin" : "tailscale")) return u.Address.ToString();
                }
            }
        } catch { }
        return null;
    }
    // (the invite's addresses: "home:port", "vpn:port" or "home:port,vpn:port". The host's VPN one when this PC is on the same
    //  VPN (ownVpn, its address there), else null; and the first one, the home network's, for a guest with no invite code)
    public static string VpnServer(string servers, string ownVpn) {
        string mine = VpnName(ownVpn);
        if (mine == null || string.IsNullOrEmpty(servers)) return null;
        foreach (string s in servers.Split(',')) {
            int colon = s.LastIndexOf(':');
            if (colon > 0 && VpnName(s.Substring(0, colon)) == mine) return s;
        }
        return null;
    }
    public static string HomeServer(string servers) {
        if (string.IsNullOrEmpty(servers)) return "";
        foreach (string s in servers.Split(',')) { int colon = s.LastIndexOf(':'); if (colon > 0 && VpnName(s.Substring(0, colon)) == null) return s; }
        return servers.Split(',')[0];
    }
    // (code: the server's invite code, or empty when it has none; address: this PC's on the home network, or null; vpn: its
    //  address on Radmin VPN or Tailscale, or null)
    public static string MakeInvite(string code, string address, int port, string password, string seedId) {
        return MakeInvite(code, address, port, password, seedId, null);
    }
    public static string MakeInvite(string code, string address, int port, string password, string seedId, string vpn) {
        var at = new List<string>();
        if (address != null) at.Add(address + ":" + port);
        if (vpn != null && vpn != address) at.Add(vpn + ":" + port);
        return InviteTag + " " + (string.IsNullOrEmpty(code) ? "-" : code) + " " + (at.Count == 0 ? "-" : string.Join(",", at)) + " " +
               password + " " + (string.IsNullOrEmpty(seedId) ? "-" : seedId);
    }
    // (null and the parts, or what is wrong. The invite may sit anywhere in what was pasted, such as a whole chat message.
    //  server: the home network's address:port, or empty; code: the invite code, or empty. One of them is there)
    public static string ReadInvite(string text, out string server, out string code, out string password, out string seedId) {
        server = code = password = seedId = null;
        if (string.IsNullOrEmpty(text)) return "there is no text in the clipboard";
        string[] w = text.Split(new[] { ' ', '\t', '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
        int at = Array.IndexOf(w, InviteTag), old = Array.IndexOf(w, OldInviteTag);
        if (at < 0 && old < 0) return "it has no co-op invite in it (an invite starts with " + InviteTag + ")";
        if (at >= 0) {
            if (at + 4 >= w.Length) return "the invite is cut short: copy all of it";
            code = w[at + 1] == "-" ? "" : w[at + 1]; server = w[at + 2] == "-" ? "" : w[at + 2];
            password = w[at + 3]; seedId = w[at + 4] == "-" ? "" : w[at + 4];
            if (code.Length > 0 && !ValidCode(code)) return "its invite code is not one: copy all of it";
            if (code.Length == 0 && server.Length == 0) return "it has no address in it";
        } else {
            if (old + 3 >= w.Length) return "the invite is cut short: copy all of it";
            code = ""; server = w[old + 1]; password = w[old + 2]; seedId = w[old + 3] == "-" ? "" : w[old + 3];
        }
        if (server.Length > 0) {
            foreach (string one in server.Split(',')) {   // (the home network's, then the host's VPN address: VpnServer)
                int colon = one.LastIndexOf(':'), port;
                if (colon <= 0 || !int.TryParse(one.Substring(colon + 1), out port) || port < 1 || port > 65535) return "its address has no port";
                foreach (char c in one.Substring(0, colon))
                    if (!(char.IsLetterOrDigit(c) || c == '.' || c == '-' || c == '_')) return "its address is not one";
            }
        }
        return null;
    }
    // (the puppet pack: none, made (by this launcher with this tool, or by hand), or made with another copy of the tool)
    public enum Puppet { None, Ready, Old }
    public static Puppet PuppetState(string dir) {
        if (!File.Exists(Path.Combine(PuppetDir(dir), "coop_puppet.json"))) return Puppet.None;
        string stamp = Path.Combine(PuppetDir(dir), PuppetStampFile);
        if (!File.Exists(stamp)) return Puppet.Ready;   // (made by hand before the page: kept)
        try { return File.ReadAllText(stamp).Trim() == ToolStamp(dir) ? Puppet.Ready : Puppet.Old; } catch { return Puppet.Old; }
    }
    public static void StampPuppet(string dir) {
        try { File.WriteAllText(Path.Combine(PuppetDir(dir), PuppetStampFile), ToolStamp(dir) + "\n"); } catch { }
    }
    // (FNV-1a over the puppet tool's files, names and bytes, in order: changes when a newer tool is put in the game folder)
    public static string ToolStamp(string dir) {
        string root = Path.GetDirectoryName(PuppetTool(dir));
        if (!Directory.Exists(root)) return "none";
        var files = new List<string>(Directory.GetFiles(root, "*", SearchOption.AllDirectories));
        files.RemoveAll(f => f.EndsWith(".pyc", StringComparison.OrdinalIgnoreCase) || f.Contains("__pycache__"));
        files.Sort(StringComparer.Ordinal);
        uint h = 0x811c9dc5u;
        unchecked {
            foreach (string f in files) {
                foreach (char c in f.Substring(root.Length).Replace('\\', '/')) h = (h ^ c) * 0x01000193u;
                foreach (byte b in File.ReadAllBytes(f)) h = (h ^ b) * 0x01000193u;
            }
        }
        return h.ToString("x8");
    }
}

static class TextAsk {
    public static string Ask(IWin32Window owner, string title, string asks, string start, string go) {
        using (var f = new SaveNameForm(title, asks, start, go, true)) {
            if (f.ShowDialog(owner) != DialogResult.OK) return null;
            return f.Value;
        }
    }
}

// (SaveNameForm, the other use: a save's new name, asked by the Rename buttons. false: none given, nothing renamed)
static class SaveRename {
    public static bool Ask(IWin32Window owner, string dir, string saveFolder, string name, out string to) {
        to = name;
        return SaveNameForm.Rename(owner, dir, saveFolder, name, ref to);
    }
}

// (the window of the Save button: the saves of one game, to choose the one played, make a new one, rename or delete)
class SaveSlotsForm : Form {
    readonly string dir, saveFolder;
    readonly TextBox name = new TextBox();
    readonly ListBox list = new ListBox();
    readonly Button play = new Button(), add = new Button(), rename = new Button(), delete = new Button(), close = new Button();
    readonly Button copy = new Button();
    readonly HashSet<string> empty = new HashSet<string>();   // (the saves that hold nothing)
    string current;

    public SaveSlotsForm(string dir, string saveFolder) {
        this.dir = dir; this.saveFolder = saveFolder;
        Text = "Saves: " + SaveCopies.Names[Math.Max(0, Array.IndexOf(SaveCopies.Folders, saveFolder))];
        FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(520, 430);
        BackColor = Color.FromArgb(28, 43, 22); ForeColor = Theme.Text; Font = new Font("Segoe UI", 10f);
        var top = new Label { Text = "The save the game plays. Each keeps its own progress:", AutoSize = true, Location = new Point(16, 14) };
        list.SetBounds(16, 40, 488, 212); list.IntegralHeight = false;
        list.BackColor = Color.FromArgb(40, 60, 32); list.ForeColor = Theme.Text; list.BorderStyle = BorderStyle.FixedSingle;
        list.DrawMode = DrawMode.OwnerDrawFixed; list.ItemHeight = 22;
        list.DrawItem += (o, e) => SaveCopiesForm.DrawCopy(list, e, current, 0, "   (playing)", n => SaveSlots.Shown(n, empty.Contains(n)),
                                                           n => saveFolder == "save_rando" && !empty.Contains(n) ? SaveSlots.SeedTag(dir, n) : "");
        Style(play, "Use this save", 16, 264, 150);   // (it makes the save the one the game plays; the game is started from the main window) Style(delete, "Delete", 176, 264, 100); Style(copy, "Copy", 284, 264, 100);
        Style(close, "Close", 394, 264, 110);
        var mid = new Label { Text = "A name (or none), for a new save or a copy of the chosen one:", AutoSize = true, Location = new Point(16, 312) };
        name.SetBounds(16, 338, 248, 26); name.MaxLength = 80;
        name.BackColor = Color.FromArgb(40, 60, 32); name.ForeColor = Theme.Text; name.BorderStyle = BorderStyle.FixedSingle;
        Style(add, "New save", 274, 336, 110); Style(rename, "Rename", 394, 336, 110);
        var foot = new Label { Text = "A new save starts a new game. Save copies keeps snapshots of the save being played. Close the game first.",
                               AutoSize = false, ForeColor = Theme.Dim, Location = new Point(16, 384), Size = new Size(488, 38), Font = new Font("Segoe UI", 8.5f) };
        Controls.AddRange(new Control[] { top, list, play, delete, copy, close, mid, name, add, rename, foot });
        copy.Click += (o, e) => OnCopy();
        CancelButton = close;
        play.Click += (o, e) => OnSelect();
        add.Click += (o, e) => OnNew();
        rename.Click += (o, e) => OnRename();
        delete.Click += (o, e) => OnDelete();
        close.Click += (o, e) => Close();
        list.SelectedIndexChanged += (o, e) => Buttons();
        list.DoubleClick += (o, e) => OnSelect();
        Fill(null);
    }

    static void Style(Button b, string text, int x, int y, int w) {
        b.Text = text; b.SetBounds(x, y, w, 30); b.FlatStyle = FlatStyle.Flat;
        b.BackColor = Color.FromArgb(52, 78, 41); b.ForeColor = Color.White; b.FlatAppearance.BorderColor = Color.FromArgb(101, 150, 80);
    }

    void Buttons() {
        string n = list.SelectedIndex >= 0 ? (string)list.SelectedItem : null;
        play.Enabled = n != null && n != current;
        delete.Enabled = n != null && (n != current || list.Items.Count > 1);   // (the one played too: another is chosen first, OnDelete)
        rename.Enabled = n != null;
        copy.Enabled = n != null && !empty.Contains(n);
    }

    void Fill(string select) {
        list.Items.Clear(); empty.Clear();
        foreach (string n in SaveSlots.Names(dir, saveFolder, out current)) {
            list.Items.Add(n);
            if (SaveSlots.IsEmpty(dir, saveFolder, n)) empty.Add(n);
        }
        list.SelectedItem = select ?? current;
        Buttons();
    }

    void Say(string text, MessageBoxIcon icon) { MessageBox.Show(this, text, "Saves", MessageBoxButtons.OK, icon); }
    bool Running() {
        if (!LauncherForm.GameRunning()) return false;
        Say("Close the game first: it is using its saves.", MessageBoxIcon.Information);
        return true;
    }

    void OnSelect() {
        if (list.SelectedIndex < 0 || (string)list.SelectedItem == current || Running()) return;
        string n = (string)list.SelectedItem;
        if (!SaveNameForm.Ask(this, dir, saveFolder, ref n)) return;   // (an empty slot is named before it is played)
        string note;
        string error = SaveSlots.SelectSaying(dir, saveFolder, n, out note);
        if (error != null) Say(error, MessageBoxIcon.Warning);
        else if (note != null) Say(note, MessageBoxIcon.Information);
        Fill(n);
    }

    void OnNew() {
        string n = SaveCopies.Clean(name.Text);
        if (n.Length == 0) n = SaveSlots.NewName(dir, saveFolder);   // (no name: one more slot, named when first played)
        string error = SaveSlots.Add(dir, saveFolder, n);
        if (error != null) { Say(error, MessageBoxIcon.Warning); return; }
        name.Text = "";
        Fill(n);
    }

    void OnCopy() {
        if (list.SelectedIndex < 0) return;
        string from = (string)list.SelectedItem, to = SaveCopies.Clean(name.Text);
        if (to.Length == 0) to = SaveSlots.CopyName(dir, saveFolder, from);   // (no name: "<the save> copy")
        string error = SaveSlots.Copy(dir, saveFolder, from, to);
        if (error != null) { Say(error, MessageBoxIcon.Warning); return; }
        name.Text = "";
        Fill(to);
    }

    void OnRename() {
        if (list.SelectedIndex < 0) return;
        string from = (string)list.SelectedItem, to;
        if (from != current && Running()) return;
        if (!SaveRename.Ask(this, dir, saveFolder, from, out to)) return;   // (the new name is asked in a window of its own)
        Fill(to);
    }

    void OnDelete() {
        if (list.SelectedIndex < 0) return;
        string n = (string)list.SelectedItem;
        // (the save being played can be deleted too, asked for 2026-11-17: another is made the one played first, the first
        //  other save with progress in the list, else the first empty one: a new game when it is played)
        string next = null;
        if (n == current) {
            if (Running()) return;
            foreach (string o in list.Items) if (o != n && !empty.Contains(o)) { next = o; break; }
            if (next == null) foreach (string o in list.Items) if (o != n) { next = o; break; }
            if (next == null) { Say("This is the only save: make a new one first.", MessageBoxIcon.Information); return; }
        }
        string ask = "Delete the save \"" + n + "\" and all its progress" + (saveFolder == "save_rando" ? ", and the seed kept for it" : "") + "? It cannot be brought back." +
                     (next != null ? "\n\nIt is the save being played: \"" + SaveSlots.Shown(next, empty.Contains(next)).Trim() + "\" becomes the one played." : "");
        if (MessageBox.Show(this, ask, "Saves", MessageBoxButtons.OKCancel, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) != DialogResult.OK) return;
        if (next != null) {
            string moved = SaveSlots.Select(dir, saveFolder, next);
            if (moved != null) { Say(moved, MessageBoxIcon.Warning); Fill(n); return; }   // (nothing deleted: the saves as they were)
        }
        string error = SaveSlots.Delete(dir, saveFolder, n);
        if (error != null) Say(error, MessageBoxIcon.Warning);
        Fill(next);
    }
}

// (a question with its answers on the buttons themselves: 0 the first, 1 the second, -1 turned back)
class AskForm : Form {
    public int Answer = -1;
    public AskForm(string title, string text, string first, string second) {
        Text = title;
        FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        BackColor = Color.FromArgb(28, 43, 22); ForeColor = Theme.Text; Font = new Font("Segoe UI", 10f);
        // (as high as its words need, with room to spare)
        int more = Math.Max(0, TextRenderer.MeasureText(text, Font, new Size(430, 0), TextFormatFlags.WordBreak).Height + 20 - 96);
        ClientSize = new Size(470, 170 + more);
        var says = new Label { Text = text, AutoSize = false, Location = new Point(16, 14), Size = new Size(438, 96 + more) };
        var a = new Button { Text = first }; var b = new Button { Text = second }; var c = new Button { Text = "Cancel", DialogResult = DialogResult.Cancel };
        foreach (var x in new[] { a, b, c }) {
            x.FlatStyle = FlatStyle.Flat; x.BackColor = Color.FromArgb(52, 78, 41); x.ForeColor = Color.White;
            x.FlatAppearance.BorderColor = Color.FromArgb(101, 150, 80);
        }
        a.SetBounds(16, 122 + more, 170, 32); b.SetBounds(194, 122 + more, 160, 32); c.SetBounds(362, 122 + more, 92, 32); a.BackColor = Theme.Blue;
        Controls.AddRange(new Control[] { says, a, b, c });
        AcceptButton = a; CancelButton = c;
        a.Click += (o, e) => { Answer = 0; DialogResult = DialogResult.OK; Close(); };
        b.Click += (o, e) => { Answer = 1; DialogResult = DialogResult.OK; Close(); };
    }
}

// (Willow Woods: asked at Play when the save chosen was last played on another seed: what changed, and the two ways,
// said plainly. The owner, 2026-11-20: Windows' own Yes/No box was unclear and did not look like the launcher's)
class SeedDiffForm : Form {
    public int Answer = -1;   // (0 its own seed, 1 the settings now)
    public SeedDiffForm(string save, List<string> changes) {
        Text = "This save was played on another seed";
        FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        BackColor = Color.FromArgb(28, 43, 22); ForeColor = Theme.Text; Font = new Font("Segoe UI", 10f);
        int y = 16;
        var head = new Label { Text = "\"" + save + "\" was last played with other randomizer settings", AutoSize = false,
                               Location = new Point(18, y), Size = new Size(500, 26), Font = new Font("Segoe UI", 11.5f, FontStyle.Bold) };
        y += 32;
        var why = new Label { Text = "These changes move items, so its chests and rewards would not hold what they held when you played it:",
                              AutoSize = false, Location = new Point(18, y), Size = new Size(500, 40), ForeColor = Theme.Dim };
        y += 44;
        if (changes.Count == 0) changes = new List<string> { "(its settings could not be read)" };
        var list = new Label { Text = "•  " + string.Join("\n•  ", changes.ToArray()), AutoSize = false, Location = new Point(18, y),
                               Size = new Size(500, 22 * changes.Count + 12), BackColor = Color.FromArgb(40, 60, 32), Padding = new Padding(8, 6, 8, 6),
                               ForeColor = Theme.Text };
        y += list.Height + 16;
        var keep = new Button { Text = "Play on its own seed" }; var use = new Button { Text = "Play with the new settings" };
        var cancel = new Button { Text = "Cancel", DialogResult = DialogResult.Cancel };
        foreach (var x in new[] { keep, use, cancel }) {
            x.FlatStyle = FlatStyle.Flat; x.BackColor = Color.FromArgb(52, 78, 41); x.ForeColor = Color.White;
            x.FlatAppearance.BorderColor = Color.FromArgb(101, 150, 80);
        }
        keep.BackColor = Theme.Blue;
        keep.SetBounds(18, y, 190, 34); use.SetBounds(216, y, 210, 34); cancel.SetBounds(434, y, 84, 34);
        y += 44;
        var keepSays = new Label { Text = "Play on its own seed (recommended): the save plays exactly as before. The Randomizer page goes back to that save's settings.",
                                   AutoSize = false, Location = new Point(18, y), Size = new Size(500, 40), ForeColor = Theme.Dim };
        y += 42;
        var useSays = new Label { Text = "Play with the new settings: the save keeps its progress, but items move, and places you already checked may now hold something else.",
                                  AutoSize = false, Location = new Point(18, y), Size = new Size(500, 40), ForeColor = Theme.Dim };
        y += 48;
        ClientSize = new Size(536, y);
        Controls.AddRange(new Control[] { head, why, list, keep, use, cancel, keepSays, useSays });
        AcceptButton = keep; CancelButton = cancel;
        keep.Click += (o, e) => { Answer = 0; DialogResult = DialogResult.OK; Close(); };
        use.Click += (o, e) => { Answer = 1; DialogResult = DialogResult.OK; Close(); };
    }
}

// (the window of the New seed button: the randomizer's settings chosen for one save, and a new seed made of them. The
// seed's files are made when the save is played, as every seed's are)
// (Willow Woods, asked 2026-11-21) Starting items: what a new game starts with, chosen in New seed's window and kept as
// the options file's line rando_start_items=<codes> (tools/rando/rando_seed.py START_ITEMS: the same codes; the game's
// side gives them, host/hos_main.c oot_start_items)
class StartItemsForm : Form {
    internal static readonly string[][] Items = {
        new[] { "KS", "Kokiri Sword" }, new[] { "DS", "Deku Shield" }, new[] { "DK", "Deku Sticks" }, new[] { "DN", "Deku Nuts" },
        new[] { "HY", "Hylian Shield" }, new[] { "SL", "Fairy Slingshot" },
        new[] { "BM", "Boomerang" }, new[] { "BB", "Bomb Bag" }, new[] { "BW", "Fairy Bow" }, new[] { "HS", "Hookshot" },
        new[] { "LS", "Longshot" }, new[] { "HM", "Megaton Hammer" }, new[] { "LT", "Lens of Truth" }, new[] { "IB", "Iron Boots" },
        new[] { "HB", "Hover Boots" }, new[] { "GB", "Goron's Bracelet" }, new[] { "SS", "Silver Scale" }, new[] { "FO", "Fairy Ocarina" },
        new[] { "AW", "Adult's Wallet" }, new[] { "DF", "Din's Fire" },
        new[] { "ZL", "Zelda's Lullaby" }, new[] { "EP", "Epona's Song" }, new[] { "SR", "Saria's Song" }, new[] { "SU", "Sun's Song" },
        new[] { "ST", "Song of Time" }, new[] { "SO", "Song of Storms" }, new[] { "MI", "Minuet of Forest" }, new[] { "BF", "Bolero of Fire" },
        new[] { "SE", "Serenade of Water" }, new[] { "NC", "Nocturne of Shadow" }, new[] { "RQ", "Requiem of Spirit" }, new[] { "PR", "Prelude of Light" } };
    public string Codes;
    readonly CheckedListBox list = new CheckedListBox();
    // (the words a value says on New seed's button: "none", or the items' names)
    internal static string Words(string codes) {
        var names = new List<string>();
        foreach (string c in (codes ?? "").Split(','))
            foreach (var it in Items) if (it[0] == c.Trim()) names.Add(it[1]);
        return names.Count == 0 ? "none" : string.Join(", ", names);
    }
    public StartItemsForm(string codes) {
        Text = "Starting items";
        FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent; ClientSize = new Size(420, 560);
        BackColor = Color.FromArgb(28, 43, 22); ForeColor = Theme.Text; Font = new Font("Segoe UI", 10f);
        var about = new Label { Text = "A new game starts with the items ticked. They are taken out of the shuffle (a song stays in it), and the seed's logic counts them as held.",
                                AutoSize = false, Location = new Point(14, 10), Size = new Size(392, 44) };
        list.SetBounds(14, 58, 392, 446); list.CheckOnClick = true; list.BackColor = Color.FromArgb(40, 60, 32); list.ForeColor = Theme.Text;
        list.BorderStyle = BorderStyle.None;
        var want = new HashSet<string>((codes ?? "").Split(','));
        foreach (var it in Items) list.Items.Add(it[1], want.Contains(it[0]));
        var ok = new Button { Text = "OK", DialogResult = DialogResult.OK };
        var none = new Button { Text = "None" };
        var cancel = new Button { Text = "Cancel", DialogResult = DialogResult.Cancel };
        foreach (var b in new[] { ok, none, cancel }) {
            b.FlatStyle = FlatStyle.Flat; b.BackColor = Color.FromArgb(52, 78, 41); b.ForeColor = Color.White;
            b.FlatAppearance.BorderColor = Color.FromArgb(101, 150, 80);
        }
        none.SetBounds(14, 516, 90, 30); ok.SetBounds(206, 516, 96, 30); cancel.SetBounds(310, 516, 96, 30); ok.BackColor = Theme.Blue;
        none.Click += (o, e) => { for (int i = 0; i < list.Items.Count; i++) list.SetItemChecked(i, false); };
        ok.Click += (o, e) => {
            var picked = new List<string>();
            for (int i = 0; i < Items.Length; i++) if (list.GetItemChecked(i)) picked.Add(Items[i][0]);
            Codes = string.Join(",", picked);
        };
        Controls.AddRange(new Control[] { about, list, none, ok, cancel });
        AcceptButton = ok; CancelButton = cancel;
    }
    // (the options file's line, "" none)
    internal static string FromOptions(string dir) {
        try {
            foreach (string l in File.ReadAllLines(Path.Combine(dir, "hookshot_options.ini")))
                if (l.StartsWith("rando_start_items=")) return l.Substring(18).Trim();
        } catch { }
        return "";
    }
}

class RandoSeedForm : Form {
    readonly string dir, save;
    string startItems = "";   // (Starting items: StartItemsForm's codes)
    readonly List<ComboBox> boxes = new List<ComboBox>();
    readonly List<object[]> rows = new List<object[]>();
    readonly ComboBox preset = new ComboBox();
    bool presetting;

    // (the sections the settings are shown in, by key; a key not named here goes to the last, "Other")
    // (Willow Woods: the Randomizer page's sections, by kind, pairs named "+id" (RandoLayout.Duo))
    internal static readonly string[][] Sections = RandoLayout.KeySections();
    // (the presets: each a setting's choice by its place in the row's choices, clamped to the choices available. A key
    // not named keeps its first choice, Off)
    internal static readonly string[] PresetNames = { "Last used", "Beginner", "Standard", "Everything shuffled" };
    internal static readonly Dictionary<string, int>[] Presets = {
        null,
        new Dictionary<string, int> { { "rando_chests", 3 }, { "rando_quests", 1 }, { "rando_shops", 3 }, { "rando_major", 1 },
            { "rando_progressive", 1 }, { "rando_open_deku", 1 }, { "rando_open_forest", 1 }, { "rando_open_door", 1 },
            { "rando_ganon_bridge", 2 }, { "rando_skip_intro", 1 }, { "rando_skip_cutscenes", 1 }, { "rando_start_rupees", 1 },
            { "rando_ammo_pickups", 2 }, { "rando_rupee_fill", 1 }, { "rando_skulltulas_day", 1 } },
        new Dictionary<string, int> { { "rando_chests", 3 }, { "rando_skulltulas", 3 }, { "rando_heart_pieces", 1 }, { "rando_quests", 1 },
            { "rando_light_arrows", 1 }, { "rando_songs", 1 }, { "rando_shops", 1 }, { "rando_scrubs", 1 },
            { "rando_major", 1 }, { "rando_sword_shield", 1 }, { "rando_progressive", 1 }, { "rando_open_forest", 1 },
            { "rando_open_door", 1 }, { "rando_skip_intro", 1 }, { "rando_skip_cutscenes", 1 }, { "rando_ammo_pickups", 1 },
            { "rando_skulltulas_day", 1 } },
        new Dictionary<string, int> { { "rando_chests", 3 }, { "rando_skulltulas", 3 }, { "rando_heart_pieces", 1 }, { "rando_quests", 1 },
            { "rando_light_arrows", 1 }, { "rando_songs", 2 }, { "rando_shops", 2 }, { "rando_shop_shelves", 1 }, { "rando_scrubs", 1 },
            { "rando_dungeon_rewards", 2 }, { "rando_keys", 2 }, { "rando_major", 1 }, { "rando_sword_shield", 1 },
            { "rando_progressive", 1 }, { "rando_open_forest", 1 }, { "rando_open_door", 1 }, { "rando_skip_intro", 1 },
            { "rando_skip_cutscenes", 1 }, { "rando_ammo_pickups", 1 }, { "rando_skulltulas_day", 1 } },
    };
    // (the settings of the last seed made, for a save that has none of its own yet: the window opens with the last
    // settings used)
    internal static string LastFile(string dir) { return Path.Combine(dir, "rando_last_settings.txt"); }

    public RandoSeedForm(string dir, string save, string shown, Dictionary<string, int> initial = null, bool startOver = false) {
        this.dir = dir; this.save = save;
        Text = "New seed: " + shown;
        FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(600, 660);
        BackColor = Color.FromArgb(28, 43, 22); ForeColor = Theme.Text; Font = new Font("Segoe UI", 10f);
        var top = new Label { Text = "The randomizer's settings for this save. A new seed is made of them.", AutoSize = true, Location = new Point(16, 14) };
        var pl = new Label { Text = "Preset:", AutoSize = true, Location = new Point(16, 46) };
        preset.DropDownStyle = ComboBoxStyle.DropDownList; preset.FlatStyle = FlatStyle.Flat; preset.SetBounds(80, 42, 240, 26);
        preset.BackColor = Color.FromArgb(40, 60, 32); preset.ForeColor = Theme.Text;
        foreach (string p in PresetNames) preset.Items.Add(p);
        var panel = new Panel { Location = new Point(16, 78), Size = new Size(568, 528), AutoScroll = true, BackColor = Color.FromArgb(34, 50, 27) };
        var small = new Font("Segoe UI", 8.5f);
        // (what the save has now: its own seed's settings; for a save with none, the last seed's made, else the ones set)
        var has = new Dictionary<string, int>();
        List<string> start = SaveSlots.SeedOf(dir, save);
        if (!SaveSlots.HasSeed(dir, save))
            try { if (File.Exists(LastFile(dir))) start = new List<string>(File.ReadAllLines(LastFile(dir))); } catch { }
        foreach (string line in start) {
            int eq = line.IndexOf('='), v;
            if (eq > 0 && int.TryParse(line.Substring(eq + 1).Trim(), out v)) has[line.Substring(0, eq).Trim()] = v;
            if (line.StartsWith("rando_start_items=")) startItems = line.Substring(18).Trim();
        }
        if (initial != null) startItems = StartItemsForm.FromOptions(dir);   // (the page's: the options file's)
        var startBtn = new Button { Text = "Starting items: " + StartItemsForm.Words(startItems), FlatStyle = FlatStyle.Flat, TextAlign = ContentAlignment.MiddleLeft,
                                    BackColor = Color.FromArgb(52, 78, 41), ForeColor = Color.White, AutoEllipsis = true };
        startBtn.FlatAppearance.BorderColor = Color.FromArgb(101, 150, 80);
        startBtn.SetBounds(332, 40, 252, 30);
        startBtn.Click += (o, e) => {
            using (var f = new StartItemsForm(startItems))
                if (f.ShowDialog(this) == DialogResult.OK) { startItems = f.Codes; startBtn.Text = "Starting items: " + StartItemsForm.Words(startItems); }
        };
        Controls.Add(startBtn);
        if (initial != null) {   // (Willow Woods: from the Randomizer page's New seed: the page's settings, to confirm)
            has = new Dictionary<string, int>(initial);
            top.Text = "The settings from the Randomizer page. Change any here, then press Create seed.";
            preset.Items[0] = "The Randomizer page's";
        }
        // (the rows by section, in the sections' order (RandoLayout: by kind), then any other. Each row a card: its tested
        //  dot, its name, its picker, its words; a pair (RandoDuo) two pickers side by side, each with its caption)
        var byKey = new Dictionary<string, object[]>();
        for (int i = 1; i < LauncherForm.RandoRows.Length; i++) byKey[(string)LauncherForm.RandoRows[i][0]] = LauncherForm.RandoRows[i];
        var placed = new HashSet<string>();
        var order = new List<KeyValuePair<string, List<string>>>();
        foreach (string[] s in Sections) {
            var list = new List<string>();
            for (int k = 1; k < s.Length; k++) {
                var duo = RandoLayout.Duo(s[k]);
                if (duo != null) { list.Add(s[k]); placed.Add(duo.A.Key); placed.Add(duo.B.Key); }
                else if (byKey.ContainsKey(s[k])) { list.Add(s[k]); placed.Add(s[k]); }
            }
            order.Add(new KeyValuePair<string, List<string>>(s[0], list));
        }
        var rest = new List<string>();
        for (int i = 1; i < LauncherForm.RandoRows.Length; i++) {
            string k = (string)LauncherForm.RandoRows[i][0];
            if (!placed.Contains(k) && !LauncherForm.RandoHidden.Contains(k)) rest.Add(k);
        }
        order.Add(new KeyValuePair<string, List<string>>("Other", rest));
        Color cardBg = Color.FromArgb(42, 61, 34), boxBg = Color.FromArgb(30, 45, 24);
        Func<string, ComboBox> makeBox = key => {
            var row = byKey[key];
            var values = (int[])row[3];
            var box = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, FlatStyle = FlatStyle.Flat, BackColor = boxBg, ForeColor = Theme.Text };
            // (the choices not available yet are left out; with only Off left the row says so and cannot be changed)
            var names = (string[])row[2];
            int choices = LauncherForm.RandoChoices(key, names.Length);
            if (choices <= 1) { box.Items.Add(Selector.NotYet); box.Enabled = false; }
            else for (int k = 0; k < choices; k++) box.Items.Add(names[k]);
            // (not set: the first choice, or the 0 one when the list starts below it: Frame rate cap's 30 is -1, its default 60)
            int at = has.ContainsKey(key) ? Array.IndexOf(values, has[key]) : values[0] < 0 ? Math.Max(0, Array.IndexOf(values, 0)) : 0;
            box.SelectedIndex = Math.Max(0, Math.Min(box.Items.Count - 1, at));
            box.SelectedIndexChanged += (o, e) => { if (!presetting) preset.SelectedIndex = 0; };
            boxes.Add(box); rows.Add(row);
            return box;
        };
        var caps = new Font("Segoe UI", 9f, FontStyle.Bold);
        int y = 10, cardW = 532, textW = cardW - 28;
        foreach (var section in order) {
            if (section.Value.Count == 0) continue;
            var head = new Label { Text = section.Key.ToUpperInvariant(), AutoSize = true, Location = new Point(10, y), ForeColor = Theme.Cyan,
                                   Font = new Font("Segoe UI", 10.5f, FontStyle.Bold) };
            var rule = new Panel { Location = new Point(10, y + 24), Size = new Size(cardW, 1), BackColor = Color.FromArgb(80, 120, 62) };
            panel.Controls.Add(head); panel.Controls.Add(rule);
            y += 34;
            foreach (string entry in section.Value) {
                var duo = RandoLayout.Duo(entry);
                var card = new Panel { Location = new Point(10, y), BackColor = cardBg };
                string name, words; Color dot;
                if (duo != null) {
                    name = duo.Label; words = duo.Help;
                    Color sa = RandoLayout.Status(duo.A.Key), sb = RandoLayout.Status(duo.B.Key);
                    dot = sa == RandoLayout.Experimental || sb == RandoLayout.Experimental ? RandoLayout.Experimental :
                          sa == RandoLayout.ShouldWork || sb == RandoLayout.ShouldWork ? RandoLayout.ShouldWork : RandoLayout.Tested;
                } else {
                    var row = byKey[entry];
                    name = (string)row[1]; words = row.Length > 4 ? row[4] as string : null; dot = RandoLayout.Status(entry);
                }
                card.Controls.Add(new Label { Text = "\u25CF", AutoSize = true, Location = new Point(8, 9), ForeColor = dot, Font = new Font("Segoe UI", 9f) });
                card.Controls.Add(new Label { Text = name, AutoSize = false, Location = new Point(24, 8), Size = new Size(200, 22), ForeColor = Theme.Text,
                                              Font = new Font("Segoe UI", 10f, FontStyle.Bold) });
                int ch = 8;
                if (duo != null) {   // (two pickers, each under its caption)
                    var a = makeBox(duo.A.Key); var b = makeBox(duo.B.Key);
                    card.Controls.Add(new Label { Text = duo.A.Caption, AutoSize = true, Location = new Point(232, 2), ForeColor = Theme.Dim, Font = caps });
                    card.Controls.Add(new Label { Text = duo.B.Caption, AutoSize = true, Location = new Point(384, 2), ForeColor = Theme.Dim, Font = caps });
                    a.SetBounds(232, 20, 144, 26); b.SetBounds(384, 20, 144, 26);
                    Action dim = () => { b.Enabled = b.Items.Count > 1 && duo.BOn(((int[])byKey[duo.A.Key][3])[Math.Max(0, a.SelectedIndex)]); };
                    a.SelectedIndexChanged += (o, e) => dim();
                    dim();
                    card.Controls.Add(a); card.Controls.Add(b);
                    ch = 52;
                } else {
                    var box = makeBox(entry);
                    box.SetBounds(232, 6, 296, 26);
                    card.Controls.Add(box);
                    ch = 38;
                }
                if (!string.IsNullOrEmpty(words)) {   // (a short line under each setting: what it does, not only a tooltip)
                    Size need = TextRenderer.MeasureText(words, small, new Size(textW, 0), TextFormatFlags.WordBreak);
                    card.Controls.Add(new Label { Text = words, AutoSize = false, Location = new Point(14, ch), Size = new Size(textW, need.Height + 2),
                                                  ForeColor = Theme.Dim, Font = small });
                    ch += need.Height + 8;
                }
                card.Size = new Size(cardW, ch + 2);
                panel.Controls.Add(card);
                y += ch + 10;
            }
            y += 8;
        }
        preset.SelectedIndex = 0;
        preset.SelectedIndexChanged += (o, e) => ApplyPreset(preset.SelectedIndex);
        var ok = new Button { Text = "Create and start" };   // (Willow Woods: the game starts with the new seed after it)
        var cancel = new Button { Text = "Cancel", DialogResult = DialogResult.Cancel };
        foreach (var b in new[] { ok, cancel }) {
            b.FlatStyle = FlatStyle.Flat; b.BackColor = Color.FromArgb(52, 78, 41); b.ForeColor = Color.White;
            b.FlatAppearance.BorderColor = Color.FromArgb(101, 150, 80);
        }
        ok.SetBounds(318, 616, 150, 30); cancel.SetBounds(474, 616, 110, 30); ok.BackColor = Theme.Blue;
        var foot = new Label { Text = "A preset sets every row; change any row after.", AutoSize = false, ForeColor = Theme.Dim,
                               Location = new Point(16, 620), Size = new Size(310, 24), Font = small };
        Controls.AddRange(new Control[] { top, pl, preset, panel, foot, ok, cancel });
        AcceptButton = ok; CancelButton = cancel;
        ok.Click += (o, e) => {
            var lines = new List<string>();
            for (int i = 0; i < rows.Count; i++) lines.Add((string)rows[i][0] + "=" + ((int[])rows[i][3])[boxes[i].SelectedIndex]);
            if (startItems.Length > 0) lines.Add("rando_start_items=" + startItems);   // (Starting items: the seed's too)
            if (UpdateState.Unfinished(dir)) {
                MessageBox.Show(this, UpdateState.Says, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning); return;
            }
            try { File.WriteAllLines(LastFile(dir), lines.ToArray()); } catch { }   // (before the seed's number: settings only)
            lines.Add("rando_seed=" + LauncherForm.NewSeed());
            string error = SaveSlots.SetNewSeed(dir, save, lines, startOver);
            if (error != null) { MessageBox.Show(this, error, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
            DialogResult = DialogResult.OK; Close();
        };
    }

    // A preset chosen: each row to its choice (clamped to what the row offers); Last used leaves the rows as they are.
    void ApplyPreset(int p) {
        if (p <= 0 || p >= Presets.Length) return;
        presetting = true;
        for (int i = 0; i < rows.Count; i++) {
            int want;
            if (!Presets[p].TryGetValue((string)rows[i][0], out want)) want = 0;
            if (boxes[i].Enabled) boxes[i].SelectedIndex = Math.Max(0, Math.Min(boxes[i].Items.Count - 1, want));
        }
        presetting = false;
    }
}

// (the window of the second button of the left panel: the game to play and its save, chosen, then played. Continue
// plays the last ones without asking)
class PlayChoiceForm : Form {
    public static readonly string[] Modes = { "Vanilla", "Randomizer", "Master Quest" };   // (Willow Woods: "Vanilla", the game as it is)
    public int Mode;       // (0 the normal game, 1 the randomizer, 2 Master Quest)
    public string Save;    // (the save chosen, of that game)
    readonly string dir;
    readonly Button[] modes = new Button[3];
    readonly ListBox list = new ListBox();
    readonly TextBox name = new TextBox();
    readonly Button add = new Button(), play = new Button(), cancel = new Button(), copy = new Button(), rename = new Button();
    readonly Button delete = new Button(), seed = new Button(), up = new Button(), down = new Button(), use = new Button();
    readonly HashSet<string> empty = new HashSet<string>();   // (the saves that hold nothing)
    string current;
    // (Willow Woods: opened by the Randomizer page's New seed: the randomizer's saves only, and the save chosen gets the
    //  new seed, its settings first confirmed in RandoSeedForm, filled with the page's (seedSettings))
    readonly bool forSeed;
    readonly Dictionary<string, int> seedSettings;

    public PlayChoiceForm(string dir, int mode, Dictionary<string, int> seedSettings = null) {
        this.dir = dir; Mode = LauncherForm.MasterQuestOn ? mode : Math.Min(mode, 1);
        this.seedSettings = seedSettings; forSeed = seedSettings != null;
        if (forSeed) Mode = 1;
        Text = forSeed ? "New seed: choose its save" : "Choose the game and the save";
        FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(520, 492);
        BackColor = Color.FromArgb(28, 43, 22); ForeColor = Theme.Text; Font = new Font("Segoe UI", 10f);
        var top = new Label { Text = "The game:", AutoSize = true, Location = new Point(16, 14) };
        Controls.Add(top);
        // (the randomizer first, the normal game second: what Willow Woods is for, first. The owner's tidy-up, 2026-12-03)
        int[] place = { 1, 0, 2 };
        for (int i = 0; i < 3; i++) {
            int at = i;
            modes[i] = new Button();
            Style(modes[i], i == 0 ? "Normal game" : Modes[i], 16 + place[i] * 166, 40, 156); modes[i].Height = 36;
            modes[i].Click += (o, e) => { Mode = at; Fill(null); };
            modes[i].Visible = i < 2 || LauncherForm.MasterQuestOn;
            Controls.Add(modes[i]);
        }
        var mid = new Label { Text = "Its save. Each keeps its own progress:", AutoSize = true, Location = new Point(16, 92) };
        if (forSeed) {
            top.Text = "Which save gets the new seed?";
            top.Font = new Font("Segoe UI", 11f, FontStyle.Bold);
            foreach (var m in modes) m.Visible = false;
            var how = new Label { Text = "Pick an empty slot, or a save to start over (its progress is lost: Copy save keeps it with its seed),\nor make a new save below. Then the seed's settings are shown to confirm.",
                                  AutoSize = false, Size = new Size(490, 44), Location = new Point(16, 40), ForeColor = Theme.Dim };
            Controls.Add(how);
            mid.Text = "The randomizer's saves:";
        }
        list.SetBounds(16, 118, 450, 230); list.IntegralHeight = false;
        list.BackColor = Color.FromArgb(40, 60, 32); list.ForeColor = Theme.Text; list.BorderStyle = BorderStyle.FixedSingle;
        list.DrawMode = DrawMode.OwnerDrawFixed; list.ItemHeight = 22;
        list.DrawItem += (o, e) => SaveCopiesForm.DrawCopy(list, e, current, 0, "   (last played)", n => SaveSlots.Shown(n, empty.Contains(n)),
                                                           n => Mode == 1 ? SaveSlots.SeedTag(dir, n) : "");
        var low = new Label { Text = "A name (or none), for one more save or a copy of the chosen one:", AutoSize = true, Location = new Point(16, 360) };
        name.SetBounds(16, 386, 136, 26); name.MaxLength = 80;
        name.BackColor = Color.FromArgb(40, 60, 32); name.ForeColor = Theme.Text; name.BorderStyle = BorderStyle.FixedSingle;
        Style(add, "New save", 160, 384, 90); Style(copy, "Copy save", 256, 384, 90); Style(rename, "Rename", 352, 384, 76);
        // (Delete with the other changes to a save, away from New seed... and Play: it sat beside New seed..., easy to press by
        //  mistake. The owner's tidy-up, 2026-12-03)
        Style(delete, "Delete", 434, 384, 70); delete.FlatAppearance.BorderColor = Color.FromArgb(190, 96, 76);
        Style(play, "Play", 354, 444, 76); Style(cancel, "Cancel", 436, 444, 68);
        Style(seed, "New seed...", 16, 444, 112);
        // (the chosen save made the one the game plays, without starting it: asked for 2026-11-18, as the main window's
        //  save list has it)
        Style(use, "Use this save", 134, 444, 124);  // (the randomizer's saves: the settings chosen and a seed made, RandoSeedForm)
        var tips = new ToolTip();
        tips.SetToolTip(use, "The chosen save becomes the one Continue plays, without starting the game.");
        tips.SetToolTip(seed, "A new randomizer seed for the chosen save.");
        tips.SetToolTip(delete, "Deletes the chosen save (you are asked first).");
        Style(up, "\u25B2", 472, 118, 32); Style(down, "\u25BC", 472, 152, 32);   // (the chosen save moved up or down in the list)
        play.BackColor = Theme.Blue;
        if (forSeed) { play.Text = "Next"; use.Visible = false; }
        Controls.AddRange(new Control[] { mid, list, low, name, add, copy, rename, play, cancel, delete, seed, up, down, use });
        delete.Click += (o, e) => OnDelete();
        use.Click += (o, e) => OnUse();
        seed.Click += (o, e) => OnSeed();
        up.Click += (o, e) => OnMove(-1);
        down.Click += (o, e) => OnMove(1);
        copy.Click += (o, e) => OnCopy();
        rename.Click += (o, e) => OnRename();
        list.SelectedIndexChanged += (o, e) => {
            string n = list.SelectedIndex >= 0 ? (string)list.SelectedItem : null;
            copy.Enabled = n != null && !empty.Contains(n);
            // (not a slot that is empty and without a name already; the save in the game too, asked for 2026-11-18: another
            //  takes its place, OnDelete)
            delete.Enabled = n != null && !(empty.Contains(n) && SaveSlots.Unnamed(n) && SaveSlots.SlotOf(dir, SaveCopies.Folders[Mode], n) > 0);
            use.Enabled = n != null && n != current;
        };
        AcceptButton = play; CancelButton = cancel;
        add.Click += (o, e) => OnNew();
        play.Click += (o, e) => OnPlay();
        list.DoubleClick += (o, e) => OnPlay();
        cancel.Click += (o, e) => { DialogResult = DialogResult.Cancel; Close(); };
        Fill(null);
    }

    static void Style(Button b, string text, int x, int y, int w) {
        b.Text = text; b.SetBounds(x, y, w, 30); b.FlatStyle = FlatStyle.Flat;
        b.BackColor = Color.FromArgb(52, 78, 41); b.ForeColor = Color.White; b.FlatAppearance.BorderColor = Color.FromArgb(101, 150, 80);
    }

    void Fill(string select) {
        for (int i = 0; i < 3; i++) {
            bool on = i == Mode;
            modes[i].BackColor = on ? (i == 2 ? Color.FromArgb(150, 110, 46) : Theme.Blue) : Color.FromArgb(52, 78, 41);
            modes[i].FlatAppearance.BorderColor = on ? Color.White : Color.FromArgb(101, 150, 80);
        }
        seed.Visible = Mode == 1 && !forSeed;
        list.Items.Clear(); empty.Clear();
        foreach (string n in SaveSlots.Names(dir, SaveCopies.Folders[Mode], out current)) {
            list.Items.Add(n);
            if (SaveSlots.IsEmpty(dir, SaveCopies.Folders[Mode], n)) empty.Add(n);
        }
        list.SelectedItem = select ?? current;
    }

    void OnNew() {
        string n = SaveCopies.Clean(name.Text);
        if (n.Length == 0) n = SaveSlots.NewName(dir, SaveCopies.Folders[Mode]);   // (no name: one more slot, named when first played)
        string error = SaveSlots.Add(dir, SaveCopies.Folders[Mode], n);
        if (error != null) { MessageBox.Show(this, error, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
        name.Text = "";
        Fill(n);
    }

    void OnCopy() {
        if (list.SelectedIndex < 0) return;
        string to = SaveCopies.Clean(name.Text);
        if (to.Length == 0) to = SaveSlots.CopyName(dir, SaveCopies.Folders[Mode], (string)list.SelectedItem);   // (no name: "<the save> copy")
        string error = SaveSlots.Copy(dir, SaveCopies.Folders[Mode], (string)list.SelectedItem, to);
        if (error != null) { MessageBox.Show(this, error, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
        name.Text = "";
        Fill(to);
    }

    void OnRename() {
        if (list.SelectedIndex < 0) return;
        string from = (string)list.SelectedItem, to;
        if (from != current && LauncherForm.GameRunning()) {
            MessageBox.Show(this, "Close the game first: it is using its saves.", "Saves", MessageBoxButtons.OK, MessageBoxIcon.Information); return;
        }
        if (!SaveRename.Ask(this, dir, SaveCopies.Folders[Mode], from, out to)) return;   // (the new name is asked in a window of its own)
        Fill(to);
    }

    void OnMove(int by) {
        if (list.SelectedIndex < 0) return;
        string n = (string)list.SelectedItem;
        string error = SaveSlots.Move(dir, SaveCopies.Folders[Mode], n, by);
        if (error != null) MessageBox.Show(this, error, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        Fill(n);
    }

    void OnSeed() {
        if (list.SelectedIndex < 0 || Mode != 1) return;
        string n = (string)list.SelectedItem;
        bool startOver = false;
        if (LauncherForm.GameRunning()) {
            MessageBox.Show(this, "Close the game first.", "Saves", MessageBoxButtons.OK, MessageBoxIcon.Information); return;
        }
        // (a save with progress: its chests would not be the ones it was played with. A new save for the new seed is offered,
        //  and is the answer under Enter)
        if (!empty.Contains(n)) {
            int answer;
            using (var ask = new AskForm("New seed", "\"" + n + "\" has progress. On a new seed its chests will not be the ones it was played with.\n\n" +
                                         "Make the new seed for a new save, and leave this one as it is? \"Use this save\" starts it over on the new seed " +
                                         "(its progress is lost). To keep its progress with the seed kept for it, choose Cancel, then Copy save. Save copies don't keep the seed.", "Create a new save", "Use this save")) {
                ask.ShowDialog(this);
                answer = ask.Answer;
            }
            if (answer < 0) return;
            startOver = answer == 1;   // (the owner's ask 2026-11-21: this save's old progress goes, once the seed is made)
            if (answer == 0) {
                string made = SaveSlots.Free(dir, SaveCopies.Folders[Mode]);
                if (made == null) { MessageBox.Show(this, "A new save could not be made.", "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
                Fill(made);
                n = made;
            }
        }
        using (var f = new RandoSeedForm(dir, n, SaveSlots.Shown(n, empty.Contains(n)).Replace(":  empty", ""), null, startOver))
            if (f.ShowDialog(this) != DialogResult.OK) { Fill(n); return; }
        Save = n;   // (Create and start: the window closes as Play does, and the launcher plays this save)
        DialogResult = DialogResult.OK; Close();
    }

    void OnDelete() {
        if (list.SelectedIndex < 0) return;
        string n = (string)list.SelectedItem, folder = SaveCopies.Folders[Mode];
        if (LauncherForm.GameRunning()) {
            MessageBox.Show(this, "Close the game first: it is using its saves.", "Saves", MessageBoxButtons.OK, MessageBoxIcon.Information); return;
        }
        // (the save being played can be deleted too, asked for 2026-11-18: another is made the one played first, the first
        //  other save with progress in the list, else the first empty one; nothing is deleted if that fails)
        string next = null;
        if (n == current) {
            foreach (string o in list.Items) if (o != n && !empty.Contains(o)) { next = o; break; }
            if (next == null) foreach (string o in list.Items) if (o != n) { next = o; break; }
            if (next == null) {
                MessageBox.Show(this, "This is the only save: make a new one first.", "Saves", MessageBoxButtons.OK, MessageBoxIcon.Information); return;
            }
        }
        int slot = SaveSlots.SlotOf(dir, folder, n);
        if (MessageBox.Show(this, "Delete the save \"" + n + "\" and all its progress" + (folder == "save_rando" ? ", and the seed kept for it" : "") + "? It cannot be brought back." +
                            (slot > 0 ? "\n\nSlot " + slot + " is empty again after it." : "") +
                            (next != null ? "\n\nIt is the save being played: \"" + SaveSlots.Shown(next, empty.Contains(next)).Trim() + "\" becomes the one played." : ""),
                            "Saves", MessageBoxButtons.OKCancel, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) != DialogResult.OK) return;
        if (next != null) {
            string moved = SaveSlots.Select(dir, folder, next);
            if (moved != null) { MessageBox.Show(this, moved, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning); Fill(n); return; }
        }
        string error = SaveSlots.Delete(dir, folder, n);
        if (error != null) MessageBox.Show(this, error, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        Fill(next);
    }

    // (Willow Woods) the save chosen for the new seed: started over when it has progress (a copy kept first, after asking),
    // named when it is an empty slot, the seed's settings confirmed (the page's), and made the save played next
    void OnSeedSave() {
        if (list.SelectedIndex < 0) return;
        string n = (string)list.SelectedItem, folder = SaveCopies.Folders[1];
        if (LauncherForm.GameRunning()) {
            MessageBox.Show(this, "Close the game first.", "Saves", MessageBoxButtons.OK, MessageBoxIcon.Information); return;
        }
        bool startOver = !empty.Contains(n);
        if (startOver) {
            int answer;
            using (var ask = new AskForm("New seed", "\"" + n + "\" has progress.\n\nStart it over on the new seed? Once you confirm the new seed, its progress is lost " +
                                         "and a whole seed kept for it is set aside. To keep its progress with that seed, choose Cancel, then Copy save. Save copies don't keep the seed.", "Pick another save", "Start it over")) {
                ask.ShowDialog(this);
                answer = ask.Answer;
            }
            if (answer != 1) return;
        } else if (!SaveNameForm.Ask(this, dir, folder, ref n)) return;   // (an empty slot is named first)
        using (var f = new RandoSeedForm(dir, n, n, seedSettings, startOver)) if (f.ShowDialog(this) != DialogResult.OK) { Fill(n); return; }
        string chosen = SaveSlots.Select(dir, folder, n);
        if (chosen != null) { MessageBox.Show(this, chosen, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning); Fill(n); return; }
        Save = n;
        DialogResult = DialogResult.OK; Close();
    }

    void OnUse() {
        if (list.SelectedIndex < 0 || (string)list.SelectedItem == current) return;
        string n = (string)list.SelectedItem, folder = SaveCopies.Folders[Mode];
        if (LauncherForm.GameRunning()) {
            MessageBox.Show(this, "Close the game first: it is using its saves.", "Saves", MessageBoxButtons.OK, MessageBoxIcon.Information); return;
        }
        if (!SaveNameForm.Ask(this, dir, folder, ref n)) return;   // (an empty slot is named before it is played)
        string note;
        string error = SaveSlots.SelectSaying(dir, folder, n, out note);
        if (error != null) MessageBox.Show(this, error, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        else if (note != null) MessageBox.Show(this, note, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Information);
        Fill(n);
    }

    void OnPlay() {
        if (forSeed) { OnSeedSave(); return; }
        if (list.SelectedIndex < 0) return;
        Save = (string)list.SelectedItem;
        if (!SaveNameForm.Ask(this, dir, SaveCopies.Folders[Mode], ref Save)) return;   // (an empty slot is named before it is played)
        DialogResult = DialogResult.OK; Close();
    }
}

// ---- kept copies of the saves ----
// The game has one save of the player's own and five it makes itself (slot_00, and slot_01 to slot_05), and its load menu
// lists no more. A kept copy is the whole save folder under a name, in <game folder>\user\save_copies\<save folder>\<name>:
// the normal game's saves (save), the randomizer's (save_rando) and Master Quest's (save_mq) have their own, and the
// window's list at its top chooses whose are shown. Restoring one puts it in the save folder's place, after keeping
// what was there as a copy of its own, so that nothing is lost. tests/test_save_copies.py
public static class SaveCopies {
    public const string Folder = "save_copies";
    // (the three games' save folders, host/oot_rando.c hos_save_folder, and what the window calls them)
    public static readonly string[] Folders = { "save", "save_rando", "save_mq" };
    public static readonly string[] Names = { "The normal game", "The randomizer", "Master Quest" };
    public const string BeforeRestore = "Before restore ";

    public static string Root(string dir, string saveFolder) { return Path.Combine(dir, "user", Folder, saveFolder); }

    // Whether a restore keeps the saves that were there as a "Before restore" copy first: the window's tick box, kept in
    // <game folder>\user\save_copies\keep_before_restore.txt ("0" off; no file, or anything else: on, so that nothing is
    // lost by one who never looked at the box).
    static string KeepFile(string dir) { return Path.Combine(dir, "user", Folder, "keep_before_restore.txt"); }
    public static bool KeepBefore(string dir) {
        try { return File.ReadAllText(KeepFile(dir)).Trim() != "0"; } catch { return true; }
    }
    public static void SetKeepBefore(string dir, bool on) {
        try {
            Directory.CreateDirectory(Path.Combine(dir, "user", Folder));
            File.WriteAllText(KeepFile(dir), on ? "1" : "0");
        } catch { }
    }

    // The current copy of a save folder: the one the saves in the game were last restored from, kept as or updated to
    // (<game folder>\user\save_copies\<save folder>_current.txt holds its name). The saves go on from there as the game
    // is played, so it names where they came from, not what they hold now. null: none, or it was deleted.
    static string CurrentFile(string dir, string saveFolder) { return Path.Combine(dir, "user", Folder, saveFolder + "_current.txt"); }
    public static string Current(string dir, string saveFolder) {
        try {
            string n = File.ReadAllText(CurrentFile(dir, saveFolder)).Trim();
            return n.Length > 0 && n == Clean(n) && Directory.Exists(Path.Combine(Root(dir, saveFolder), n)) ? n : null;
        } catch { return null; }
    }
    public static void SetCurrent(string dir, string saveFolder, string name) {
        try {
            Directory.CreateDirectory(Path.Combine(dir, "user", Folder));
            File.WriteAllText(CurrentFile(dir, saveFolder), name ?? "");
        } catch { }
    }

    // (a name that can be a folder's: no path, no character Windows refuses, no dot or space at its end)
    public static string Clean(string name) {
        var sb = new StringBuilder();
        foreach (char c in name ?? "")
            if (Array.IndexOf(Path.GetInvalidFileNameChars(), c) < 0 && c >= ' ') sb.Append(c);
        string n = sb.ToString().Trim().TrimEnd('.', ' ');
        return n.Length > 80 ? n.Substring(0, 80).TrimEnd('.', ' ') : n;
    }

    // (the copies, the newest first)
    public static List<string> List(string dir, string saveFolder) {
        var found = new List<string>();
        string root = Root(dir, saveFolder);
        if (!Directory.Exists(root)) return found;
        var dirs = new List<DirectoryInfo>(new DirectoryInfo(root).GetDirectories());
        dirs.Sort((a, b) => b.CreationTimeUtc.CompareTo(a.CreationTimeUtc));
        foreach (var d in dirs) found.Add(d.Name);
        return found;
    }

    public static void CopyTree(string from, string to) {
        Directory.CreateDirectory(to);
        foreach (string f in Directory.GetFiles(from)) File.Copy(f, Path.Combine(to, Path.GetFileName(f)), true);
        foreach (string d in Directory.GetDirectories(from)) CopyTree(d, Path.Combine(to, Path.GetFileName(d)));
    }

    static bool HasFiles(string path) {
        return Directory.Exists(path) && Directory.GetFiles(path, "*", SearchOption.AllDirectories).Length > 0;
    }

    // Keeps the save folder as a copy named `name`. Returns null, or what went wrong. A copy of that name is not replaced.
    public static string Keep(string dir, string saveFolder, string name) {
        if (UpdateState.Unfinished(dir)) return UpdateState.Says;
        if (SaveSlots.Stopped(dir) != null) return SaveSlots.Stopped(dir);
        string clean = Clean(name);
        if (clean.Length == 0) return "Give the copy a name.";
        string from = Path.Combine(dir, "user", saveFolder), to = Path.Combine(Root(dir, saveFolder), clean);
        if (!HasFiles(from)) return "There are no saves to copy yet.";
        if (Directory.Exists(to)) return "There is already a copy named \"" + clean + "\".";
        string part = to + ".part";
        try {
            if (Directory.Exists(part)) Directory.Delete(part, true);
            CopyTree(from, part);
            Directory.Move(part, to);   // (whole, or not there)
            return null;
        } catch (Exception ex) {
            try { if (Directory.Exists(part)) Directory.Delete(part, true); } catch { }
            return ex.Message;
        }
    }

    // Makes the copy named `name` the saves as they are now, in place of what it held. Returns null, or what went wrong
    // (then the copy is as it was): the new one is made whole beside it before the old one goes.
    public static string Update(string dir, string saveFolder, string name) {
        if (UpdateState.Unfinished(dir)) return UpdateState.Says;
        if (SaveSlots.Stopped(dir) != null) return SaveSlots.Stopped(dir);
        string from = Path.Combine(dir, "user", saveFolder), to = Path.Combine(Root(dir, saveFolder), name);
        if (name != Clean(name) || name.Length == 0 || !Directory.Exists(to)) return "That copy is not there any more.";
        if (!HasFiles(from)) return "There are no saves to copy yet.";
        string part = to + ".part", old = to + ".old";
        try {
            SaveSlots.CheckClosed(dir);
            if (Directory.Exists(part)) Directory.Delete(part, true);
            if (Directory.Exists(old)) Directory.Delete(old, true);
            CopyTree(from, part);
            SaveSlots.CheckClosed(dir);
            Directory.Move(to, old);
            try { Directory.Move(part, to); }
            catch { Directory.Move(old, to); throw; }   // (as it was)
            Directory.Delete(old, true);
            return null;
        } catch (Exception ex) {
            try { if (Directory.Exists(part)) Directory.Delete(part, true); } catch { }
            return ex.Message;
        }
    }

    // Puts the copy named `name` in the save folder's place. With keepFirst, what was there is kept first, as "Before
    // restore <date and time>", unless it is empty; without, it is replaced. Returns null, or what went wrong (then the
    // saves are as they were).
    public static string Restore(string dir, string saveFolder, string name, DateTime now, bool keepFirst = true) {
        if (UpdateState.Unfinished(dir)) return UpdateState.Says;
        if (SaveSlots.Stopped(dir) != null) return SaveSlots.Stopped(dir);
        string from = Path.Combine(Root(dir, saveFolder), name), to = Path.Combine(dir, "user", saveFolder);
        if (name != Clean(name) || !HasFiles(from)) return "That copy is not there any more.";
        try { SaveSlots.CheckClosed(dir); } catch (Exception ex) { return ex.Message; }
        if (keepFirst && HasFiles(to)) {
            string stem = BeforeRestore + now.ToString("yyyy-MM-dd HH.mm.ss"), kept = stem;
            for (int i = 2; Directory.Exists(Path.Combine(Root(dir, saveFolder), kept)); i++) kept = stem + " (" + i + ")";
            string error = Keep(dir, saveFolder, kept);
            if (error != null) return "The saves you have now could not be kept first, so nothing was changed:\n" + error;
        }
        string old = to + ".old";
        try {
            SaveSlots.CheckClosed(dir);
            if (Directory.Exists(old)) Directory.Delete(old, true);
            SaveSlots.CheckClosed(dir);
            if (Directory.Exists(to)) Directory.Move(to, old);
            try { CopyTree(from, to); }
            catch {
                try { if (Directory.Exists(to)) Directory.Delete(to, true); } catch { }
                if (Directory.Exists(old)) Directory.Move(old, to);   // (as they were)
                throw;
            }
            if (Directory.Exists(old)) Directory.Delete(old, true);
            return null;
        } catch (Exception ex) { return ex.Message; }
    }

    public static string Delete(string dir, string saveFolder, string name) {
        if (UpdateState.Unfinished(dir)) return UpdateState.Says;
        if (SaveSlots.Stopped(dir) != null) return SaveSlots.Stopped(dir);
        string path = Path.Combine(Root(dir, saveFolder), name);
        if (name != Clean(name) || name.Length == 0 || !Directory.Exists(path)) return "That copy is not there any more.";
        try { Directory.Delete(path, true); return null; } catch (Exception ex) { return ex.Message; }
    }
}

// (the window of the Save copies button: a name to keep the saves under, and the copies kept, to restore or delete)
class SaveCopiesForm : Form {
    readonly string dir;
    string saveFolder;   // (whose saves the window shows: the list at its top)
    readonly ComboBox which = new ComboBox();
    readonly TextBox name = new TextBox();
    readonly ListBox list = new ListBox();
    readonly Button keep = new Button(), restore = new Button(), update = new Button(), delete = new Button(), close = new Button();
    readonly CheckBox keepFirst = new CheckBox();
    readonly Label now = new Label();
    string current;   // (the current copy of the folder shown: SaveCopies.Current)
    public static readonly Color Gold = Color.FromArgb(232, 190, 96);

    // (a list of copies drawn with the current one in gold and named so)
    public static void DrawCopy(ListBox list, DrawItemEventArgs e, string current, int from = 0, string mark = "   (current)",
                                Func<string, string> shown = null, Func<string, string> tag = null) {
        if (e.Index < 0) return;
        string n = (string)list.Items[e.Index];
        string text = shown != null ? shown(n) : n;   // (what is said for it: an empty slot's, dim)
        bool chosen = (e.State & DrawItemState.Selected) != 0, cur = e.Index >= from && n == current;
        using (var b = new SolidBrush(chosen ? Theme.Blue : list.BackColor)) e.Graphics.FillRectangle(b, e.Bounds);
        TextRenderer.DrawText(e.Graphics, cur ? text + mark : text, list.Font, e.Bounds, chosen ? Color.White : cur ? Gold : text != n ? Theme.Dim : Theme.Text,
                              TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis);
        string seed = tag != null ? tag(n) : "";   // (a randomizer's save: its seed's few words, at the right)
        if (seed.Length > 0)
            TextRenderer.DrawText(e.Graphics, seed, list.Font, new Rectangle(e.Bounds.X, e.Bounds.Y, e.Bounds.Width - 6, e.Bounds.Height),
                                  chosen ? Color.White : Theme.Cyan, TextFormatFlags.Right | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix);
    }

    public SaveCopiesForm(string dir, string saveFolder) {
        this.dir = dir; this.saveFolder = saveFolder;
        Text = "Save copies";
        FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(520, 498);
        BackColor = Color.FromArgb(28, 43, 22); ForeColor = Theme.Text; Font = new Font("Segoe UI", 10f);
        // (whose saves: the game the launcher is set to play is chosen first, and any of the three can be)
        var whose = new Label { Text = "Saves of:", AutoSize = true, Location = new Point(16, 17) };
        which.SetBounds(90, 13, 294, 26); which.DropDownStyle = ComboBoxStyle.DropDownList; which.FlatStyle = FlatStyle.Flat;
        which.BackColor = Color.FromArgb(40, 60, 32); which.ForeColor = Theme.Text;
        which.Items.AddRange(SaveCopies.Names);
        which.SelectedIndex = Math.Max(0, Array.IndexOf(SaveCopies.Folders, saveFolder));
        which.SelectedIndexChanged += (o, e) => { this.saveFolder = SaveCopies.Folders[which.SelectedIndex]; Fill(null); };
        var top = new Label { Text = "Keep the saves you have now under a name:", AutoSize = true, Location = new Point(16, 54) };
        name.SetBounds(16, 80, 368, 26); name.MaxLength = 80;
        name.BackColor = Color.FromArgb(40, 60, 32); name.ForeColor = Theme.Text; name.BorderStyle = BorderStyle.FixedSingle;
        Style(keep, "Keep a copy", 394, 78, 110);
        var mid = new Label { Text = "Kept copies, the newest first:", AutoSize = true, Location = new Point(16, 124) };
        list.SetBounds(16, 150, 488, 232); list.IntegralHeight = false;
        list.DrawMode = DrawMode.OwnerDrawFixed; list.ItemHeight = 20;
        list.DrawItem += (o, e) => DrawCopy(list, e, current);
        now.SetBounds(232, 124, 272, 20); now.TextAlign = ContentAlignment.TopRight; now.AutoEllipsis = true; now.ForeColor = Gold;
        keepFirst.Text = "Before a restore, keep the saves I have now as a \"Before restore\" copy";
        keepFirst.SetBounds(16, 434, 488, 24); keepFirst.ForeColor = Theme.Text; keepFirst.FlatStyle = FlatStyle.Flat;
        keepFirst.Checked = SaveCopies.KeepBefore(dir);
        keepFirst.CheckedChanged += (o, e) => SaveCopies.SetKeepBefore(dir, keepFirst.Checked);
        list.BackColor = Color.FromArgb(40, 60, 32); list.ForeColor = Theme.Text; list.BorderStyle = BorderStyle.FixedSingle;
        Style(restore, "Restore", 16, 394, 110); Style(update, "Update", 136, 394, 110); Style(delete, "Delete", 256, 394, 110);
        Style(close, "Close", 394, 394, 110);
        var foot = new Label { Text = "Update: the copy becomes the saves you have now. Close the game before a restore.",
                               AutoSize = false, ForeColor = Theme.Dim, Location = new Point(16, 466), Size = new Size(488, 24), Font = new Font("Segoe UI", 8.5f) };
        Controls.AddRange(new Control[] { whose, which, top, name, keep, mid, now, list, restore, update, delete, close, keepFirst, foot });
        AcceptButton = keep; CancelButton = close;
        keep.Click += (o, e) => OnKeep();
        restore.Click += (o, e) => OnRestore();
        update.Click += (o, e) => OnUpdate();
        delete.Click += (o, e) => OnDelete();
        close.Click += (o, e) => Close();
        list.SelectedIndexChanged += (o, e) => Buttons();
        list.DoubleClick += (o, e) => OnRestore();
        Fill(null);
    }

    static void Style(Button b, string text, int x, int y, int w) {
        b.Text = text; b.SetBounds(x, y, w, 30); b.FlatStyle = FlatStyle.Flat;
        b.BackColor = Color.FromArgb(52, 78, 41); b.ForeColor = Color.White; b.FlatAppearance.BorderColor = Color.FromArgb(101, 150, 80);
    }

    void Buttons() { restore.Enabled = update.Enabled = delete.Enabled = list.SelectedIndex >= 0; }

    void Fill(string select) {
        list.Items.Clear();
        current = SaveCopies.Current(dir, saveFolder);
        now.Text = current != null ? "Current: " + current : "Current: none chosen yet";
        foreach (string n in SaveCopies.List(dir, saveFolder)) list.Items.Add(n);
        if (select != null) list.SelectedItem = select;
        Buttons();
    }

    void Say(string text, MessageBoxIcon icon) { MessageBox.Show(this, text, "Save copies", MessageBoxButtons.OK, icon); }

    void OnKeep() {
        string n = SaveCopies.Clean(name.Text);
        string error = SaveCopies.Keep(dir, saveFolder, n);
        if (error != null) { Say(error, MessageBoxIcon.Warning); return; }
        name.Text = "";
        SaveCopies.SetCurrent(dir, saveFolder, n);
        Fill(n);
    }

    void OnRestore() {
        if (list.SelectedIndex < 0) return;
        string n = (string)list.SelectedItem;
        if (LauncherForm.GameRunning()) { Say("Close the game first: it would write its own saves over the restored ones.", MessageBoxIcon.Information); return; }
        bool first = keepFirst.Checked;
        if (MessageBox.Show(this, "Restore \"" + n + "\"?\n\n" + (first ? "The saves you have now are kept as a copy first."
                                : "The saves you have now are replaced and NOT kept: the box below is off."), "Save copies",
                            MessageBoxButtons.OKCancel, first ? MessageBoxIcon.Question : MessageBoxIcon.Warning,
                            first ? MessageBoxDefaultButton.Button1 : MessageBoxDefaultButton.Button2) != DialogResult.OK) return;
        string error = SaveCopies.Restore(dir, saveFolder, n, DateTime.Now, first);
        if (error != null) { Say(error, MessageBoxIcon.Warning); Fill(n); return; }
        SaveCopies.SetCurrent(dir, saveFolder, n);
        Fill(n);
        Say("\"" + n + "\" is restored. It is in the game's load menu at the next start.", MessageBoxIcon.Information);
    }

    void OnUpdate() {
        if (list.SelectedIndex < 0) return;
        string n = (string)list.SelectedItem;
        if (MessageBox.Show(this, "Update \"" + n + "\" to the saves you have now?\n\nWhat the copy held is replaced.", "Save copies",
                            MessageBoxButtons.OKCancel, MessageBoxIcon.Question) != DialogResult.OK) return;
        string error = SaveCopies.Update(dir, saveFolder, n);
        if (error != null) Say(error, MessageBoxIcon.Warning);
        else SaveCopies.SetCurrent(dir, saveFolder, n);
        Fill(n);
    }

    void OnDelete() {
        if (list.SelectedIndex < 0) return;
        string n = (string)list.SelectedItem;
        if (MessageBox.Show(this, "Delete the copy \"" + n + "\"? It cannot be brought back.\n\nThe saves in the game are not touched.", "Save copies",
                            MessageBoxButtons.OKCancel, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) != DialogResult.OK) return;
        string error = SaveCopies.Delete(dir, saveFolder, n);
        if (error != null) Say(error, MessageBoxIcon.Warning);
        Fill(null);
    }
}

// (Mako) AMD's FSR files, from AMD's own repository (FidelityFX SDK v2.4.0, Kits/FidelityFX/signedbin): name, what it is, size
static class Fsr {
    public const string Base = "https://raw.githubusercontent.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/v2.4.0/Kits/FidelityFX/signedbin/";
    public const string Page = "https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK";
    public static readonly string[][] Files = {
        new[] { "amd_fidelityfx_loader_vk.dll", "AMD FSR loader", "39184" },
        new[] { "amd_fidelityfx_upscaler_vk.dll", "AMD FSR 4 upscaling", "36135696" },
        new[] { "amd_fidelityfx_framegeneration_vk.dll", "AMD FSR frame generation (RX 9000)", "36806928" },
    };
    static string gpu;
    /// the display adapter's name, a Radeon first (the registry's display class: no WMI)
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct DisplayDevice {
        public int cb;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string DeviceName;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 128)] public string DeviceString;
        public int StateFlags;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 128)] public string DeviceID;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 128)] public string DeviceKey;
    }
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern bool EnumDisplayDevices(string device, uint i, ref DisplayDevice d, uint flags);
    public static string Gpu() {
        if (gpu != null) return gpu;
        gpu = "";
        // (Mako 4.1) the adapter driving the main screen first: the registry's display class keeps the cards taken out of
        // the PC too, and a player who changed an RX 7800 XT for an RX 7900 XTX was still shown (and reported) as the 7800 XT
        try {
            for (uint i = 0; i < 16; i++) {
                var d = new DisplayDevice { cb = Marshal.SizeOf(typeof(DisplayDevice)) };
                if (!EnumDisplayDevices(null, i, ref d, 0)) break;
                if ((d.StateFlags & 4) != 0 && !string.IsNullOrEmpty(d.DeviceString)) { gpu = d.DeviceString.Trim(); return gpu; }   // (4: the primary device)
            }
        } catch { }
        try {
            using (var cls = Microsoft.Win32.Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}")) {
                if (cls != null)
                    foreach (string k in cls.GetSubKeyNames()) {
                        if (k.Length != 4) continue;
                        try {
                            using (var a = cls.OpenSubKey(k)) {
                                string d = a == null ? null : a.GetValue("DriverDesc") as string;
                                if (string.IsNullOrEmpty(d)) continue;
                                if (gpu.Length == 0 || (d.Contains("Radeon") && !gpu.Contains("Radeon"))) gpu = d;
                            }
                        } catch { }
                    }
            }
        } catch { }
        return gpu;
    }
    /// 2: Radeon RX 9000 (FSR 4 + frame generation), 1: Radeon RX 6000 / 7000 (FSR 4), 0: other
    public static int Tier(string name) {
        if (name.IndexOf("Radeon", StringComparison.OrdinalIgnoreCase) < 0) return 0;
        var m = Regex.Match(name, @"RX\s*(\d)\d{3}", RegexOptions.IgnoreCase);
        if (!m.Success) return 0;
        int series = m.Groups[1].Value[0] - '0';
        return series >= 9 ? 2 : series >= 6 ? 1 : 0;
    }

    [DllImport("wintrust.dll", CharSet = CharSet.Unicode)]
    static extern int WinVerifyTrust(IntPtr hwnd, [MarshalAs(UnmanagedType.LPStruct)] Guid action, ref WinTrustData data);
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct WinTrustFileInfo { public uint Size; public string Path; public IntPtr File; public IntPtr Subject; }
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct WinTrustData {
        public uint Size; public IntPtr Policy; public IntPtr SipData; public uint UiChoice; public uint RevocationChecks; public uint UnionChoice;
        public IntPtr FileInfo; public uint StateAction; public IntPtr StateData; public string UrlReference; public uint ProvFlags; public uint UiContext;
        public IntPtr SignatureSettings;
    }
    /// a valid Authenticode signature whose signer is AMD
    public static bool SignedByAmd(string path) {
        try {
            var cert = System.Security.Cryptography.X509Certificates.X509Certificate.CreateFromSignedFile(path);
            if (cert.Subject.IndexOf("Advanced Micro Devices", StringComparison.OrdinalIgnoreCase) < 0) return false;
        } catch { return false; }
        var fi = new WinTrustFileInfo { Size = (uint)Marshal.SizeOf(typeof(WinTrustFileInfo)), Path = path };
        IntPtr pfi = Marshal.AllocHGlobal(Marshal.SizeOf(typeof(WinTrustFileInfo)));
        try {
            Marshal.StructureToPtr(fi, pfi, false);
            var d = new WinTrustData { Size = (uint)Marshal.SizeOf(typeof(WinTrustData)), UiChoice = 2, RevocationChecks = 0, UnionChoice = 1,
                                       FileInfo = pfi, StateAction = 0, ProvFlags = 0x80 };
            var action = new Guid("00AAC56B-CD44-11d0-8CC2-00C04FC295EE");   // (WINTRUST_ACTION_GENERIC_VERIFY_V2)
            return WinVerifyTrust(new IntPtr(-1), action, ref d) == 0;
        } finally { Marshal.DestroyStructure(pfi, typeof(WinTrustFileInfo)); Marshal.FreeHGlobal(pfi); }
    }
}

// (Mako) The Recommended tab: what this PC has (graphics card and its memory, processor, memory, screen), read once, and the
// settings that suit it, with the reason for each
class PcInfo {
    public string Gpu = "", Cpu = "", Driver = "", DriverDate = "";
    public int Tier, Threads, ScreenW, ScreenH, Hz;
    public long VramMB, RamMB;
    public bool Amd, Nvidia, Intel, Integrated;

    [StructLayout(LayoutKind.Sequential)]
    struct MemStatus { public uint Length, Load; public ulong Total, Avail, TotalPage, AvailPage, TotalVirt, AvailVirt, AvailExt; }
    [DllImport("kernel32.dll")] static extern bool GlobalMemoryStatusEx(ref MemStatus m);
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct DevMode {
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string DeviceName;
        public short SpecVersion, DriverVersion, Size, DriverExtra; public int Fields;
        public int PositionX, PositionY, DisplayOrientation, DisplayFixedOutput;
        public short Color, Duplex, YResolution, TTOption, Collate;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string FormName;
        public short LogPixels; public int BitsPerPel, PelsWidth, PelsHeight, DisplayFlags, DisplayFrequency;
        public int ICMMethod, ICMIntent, MediaType, DitherType, Reserved1, Reserved2, PanningWidth, PanningHeight;
    }
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern bool EnumDisplaySettings(string dev, int mode, ref DevMode dm);

    public static PcInfo Read() {
        var p = new PcInfo();
        p.Gpu = Fsr.Gpu();
        p.Tier = Fsr.Tier(p.Gpu);
        string n = p.Gpu.ToLowerInvariant();
        p.Amd = n.Contains("radeon") || n.Contains("amd");
        p.Nvidia = n.Contains("nvidia") || n.Contains("geforce") || n.Contains("rtx") || n.Contains("gtx");
        p.Intel = n.Contains("intel");
        try {   // (the adapter's memory: the display class key the name came from)
            using (var cls = Microsoft.Win32.Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"))
                if (cls != null)
                    foreach (string k in cls.GetSubKeyNames()) {
                        if (k.Length != 4) continue;
                        try {
                            using (var a = cls.OpenSubKey(k)) {
                                if (a == null || (a.GetValue("DriverDesc") as string) != p.Gpu) continue;
                                p.Driver = (a.GetValue("DriverVersion") as string) ?? p.Driver;   // (Mako 4.1.1: for the report's summary)
                                p.DriverDate = (a.GetValue("DriverDate") as string) ?? p.DriverDate;
                                object q = a.GetValue("HardwareInformation.qwMemorySize"), m = a.GetValue("HardwareInformation.MemorySize");
                                long bytes = 0;
                                if (q is long) bytes = (long)q;
                                else if (m is int) bytes = (uint)(int)m;
                                else if (m is byte[] && ((byte[])m).Length >= 4) bytes = BitConverter.ToUInt32((byte[])m, 0);
                                if (bytes > 0) p.VramMB = Math.Max(p.VramMB, bytes >> 20);
                            }
                        } catch { }
                    }
        } catch { }
        // (built into the processor: Intel's (not Arc), or a Radeon without an RX name and little memory of its own)
        p.Integrated = (p.Intel && !n.Contains("arc")) || (p.Amd && !Regex.IsMatch(p.Gpu, @"RX\s*\d", RegexOptions.IgnoreCase) && p.VramMB > 0 && p.VramMB <= 2048);
        try {
            var ms = new MemStatus { Length = (uint)Marshal.SizeOf(typeof(MemStatus)) };
            if (GlobalMemoryStatusEx(ref ms)) p.RamMB = (long)(ms.Total >> 20);
        } catch { }
        p.Threads = Environment.ProcessorCount;
        try {
            using (var c = Microsoft.Win32.Registry.LocalMachine.OpenSubKey(@"HARDWARE\DESCRIPTION\System\CentralProcessor\0"))
                if (c != null) p.Cpu = ((c.GetValue("ProcessorNameString") as string) ?? "").Trim();
        } catch { }
        try {
            var dm = new DevMode { DeviceName = "", FormName = "" };
            dm.Size = (short)Marshal.SizeOf(typeof(DevMode));
            if (EnumDisplaySettings(null, -1, ref dm)) { p.ScreenW = dm.PelsWidth; p.ScreenH = dm.PelsHeight; p.Hz = dm.DisplayFrequency; }
        } catch { }
        if (p.ScreenW <= 0) { var b = Screen.PrimaryScreen.Bounds; p.ScreenW = b.Width; p.ScreenH = b.Height; }
        if (p.Hz <= 1) p.Hz = 60;
        return p;
    }

    public int VramGB { get { return (int)Math.Round(VramMB / 1024.0); } }
    public int RamGB { get { return (int)Math.Round(RamMB / 1024.0); } }
}

// (Mako 4.1.1) Send logs: summary.txt, the first file of the report. The PC (driver and Windows versions too), the launcher's settings
// and the game's, and what each log says in a few lines: crashes and lost graphics devices, the frame rate over the session, the
// slowest frames, video and system memory at their highest, the last lines. Read in seconds instead of a megabyte of log; every
// part guarded: a summary that cannot be made is left out and the logs still go
static class ReportSummary {
    static readonly System.Globalization.CultureInfo Ci = System.Globalization.CultureInfo.InvariantCulture;

    public static string Build(string dir, PcInfo pc, string ver, string problem, List<string> logs) {
        var sb = new StringBuilder();
        Action<string> L = t => sb.Append(t).Append("\r\n");
        L("MAKO REPORT SUMMARY  (" + DateTime.Now.ToString("yyyy-MM-dd HH:mm", Ci) + ")");
        L("");
        L("== The player's words");
        L(problem);
        L("");
        L("== PC");
        L("Willow Woods        " + ver + (Fork.Label.Length > 0 ? "  (launcher " + Fork.Label + ")" : ""));
        L("Windows     " + WindowsVersion());
        L("GPU         " + (pc.Gpu.Length > 0 ? pc.Gpu : "?") + (pc.VramMB > 0 ? "  " + pc.VramMB + " MB" : "") + (pc.Integrated ? "  (integrated)" : ""));
        L("Driver      " + (pc.Driver.Length > 0 ? pc.Driver : "?") + (pc.DriverDate.Length > 0 ? "  (" + pc.DriverDate + ")" : ""));
        L("CPU         " + (pc.Cpu.Length > 0 ? pc.Cpu : "?") + "  " + pc.Threads + " threads");
        L("RAM         " + pc.RamMB + " MB");
        L("Screen      " + pc.ScreenW + "x" + pc.ScreenH + " " + pc.Hz + " Hz");
        try {
            var d = new DriveInfo(Path.GetPathRoot(Path.GetFullPath(dir)));
            L("Disk        " + (d.AvailableFreeSpace >> 30) + " GB free of " + (d.TotalSize >> 30) + " GB (" + d.DriveFormat + ")");
        } catch { }
        L("");
        try { Section(sb, "== Game settings (hookshot_options.ini)", Path.Combine(dir, "hookshot_options.ini"), false); } catch { }
        try { Section(sb, "== Switches in use (hookshot_env.txt, comments left out)", Path.Combine(dir, "hookshot_env.txt"), true); } catch { }
        foreach (var n in logs) {
            try { LogFacts(sb, Path.Combine(dir, n), n); } catch (Exception ex) { L("== " + n + ": not read (" + ex.Message + ")"); L(""); }
        }
        return sb.ToString();
    }

    static string WindowsVersion() {
        try {
            using (var k = Microsoft.Win32.Registry.LocalMachine.OpenSubKey(@"SOFTWARE\Microsoft\Windows NT\CurrentVersion"))
                if (k != null) {
                    string name = (k.GetValue("ProductName") as string) ?? "Windows";
                    string disp = (k.GetValue("DisplayVersion") as string) ?? "";
                    string build = (k.GetValue("CurrentBuildNumber") as string) ?? "";
                    object ubr = k.GetValue("UBR");
                    // (Windows 11 still says "Windows 10" in ProductName: the build number tells)
                    int b;
                    if (int.TryParse(build, out b) && b >= 22000) name = name.Replace("Windows 10", "Windows 11");
                    return name + (disp.Length > 0 ? " " + disp : "") + " (build " + build + (ubr is int ? "." + (int)ubr : "") + ")";
                }
        } catch { }
        return Environment.OSVersion.VersionString;
    }

    static string ReadShared(string path) {
        using (var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
        using (var r = new StreamReader(fs, Encoding.UTF8)) return r.ReadToEnd();
    }

    static void Section(StringBuilder sb, string title, string path, bool activeOnly) {
        if (!File.Exists(path)) return;
        sb.Append(title).Append("\r\n");
        int n = 0;
        foreach (var raw in ReadShared(path).Split('\n')) {
            string l = raw.TrimEnd('\r');
            if (l.Trim().Length == 0) continue;
            if (activeOnly && l.TrimStart().StartsWith("#")) continue;
            if (l.StartsWith("pad_") || l.StartsWith("key_")) continue;   // (the controls' bindings: noise in a report)
            sb.Append("  ").Append(l).Append("\r\n");
            if (++n >= 120) { sb.Append("  ...\r\n"); break; }
        }
        if (n == 0) sb.Append("  (none)\r\n");
        sb.Append("\r\n");
    }

    static readonly Regex ReFps = new Regex(@"frames presented \(([0-9.]+) fps");
    static readonly Regex ReStatus = new Regex(@"status: \d+ frames, the slowest ([0-9.]+) ms; VRAM ([0-9.]+) of ([0-9.]+) GB");
    static readonly Regex ReWs = new Regex(@"memory: working set (\d+) MB \(peak (\d+)\)");
    static readonly Regex ReStut = new Regex(@"stutters: (\d+) frames over 40 ms \((\d+) over 100 ms\)");

    static void LogFacts(StringBuilder sb, string path, string name) {
        if (!File.Exists(path)) return;
        var lines = ReadShared(path).Split('\n');
        var fps = new List<double>();
        var problems = new List<string>();
        var seen = new HashSet<string>();
        double slowest = 0, vramHi = 0, vramOf = 0, wsPeak = 0;
        int stut40 = 0, stut100 = 0, over100 = 0, over250 = 0, slowSubmits = 0, slowUploads = 0, devLost = 0, crashes = 0, statusN = 0;
        string gpuLine = "", swapLine = "", fsrLine = "";
        foreach (var raw in lines) {
            string l = raw.TrimEnd('\r');
            Match m = ReFps.Match(l);
            if (m.Success) { fps.Add(double.Parse(m.Groups[1].Value, Ci)); continue; }
            m = ReStatus.Match(l);
            if (m.Success) {
                statusN++;
                double ms = double.Parse(m.Groups[1].Value, Ci), v = double.Parse(m.Groups[2].Value, Ci), of = double.Parse(m.Groups[3].Value, Ci);
                slowest = Math.Max(slowest, ms);
                if (ms > 100) over100++;
                if (ms > 250) over250++;
                if (v > vramHi) { vramHi = v; vramOf = of; }
                continue;
            }
            m = ReStut.Match(l);
            if (m.Success) { stut40 += int.Parse(m.Groups[1].Value, Ci); stut100 += int.Parse(m.Groups[2].Value, Ci); continue; }
            m = ReWs.Match(l);
            if (m.Success) { wsPeak = Math.Max(wsPeak, double.Parse(m.Groups[2].Value, Ci)); continue; }
            if (l.Contains("slow submit:")) slowSubmits++;
            if (l.Contains("slow upload")) slowUploads++;
            if (gpuLine.Length == 0 && l.Contains("vk: ") && l.Contains("Vulkan 1.")) gpuLine = l.Trim();
            if (swapLine.Length == 0 && l.Contains("vk: swapchain")) swapLine = l.Trim();
            if (fsrLine.Length == 0 && l.Contains("AMD FSR 4:") && !l.Contains("frames drawn")) fsrLine = l.Trim();
            bool bad = l.Contains("CRASH:") || l.Contains("device lost") || l.Contains("DEVICE_LOST") || l.Contains("OUT_OF_DEVICE_MEMORY") ||
                       l.Contains("OUT_OF_HOST_MEMORY") || l.Contains("out of memory") || l.Contains("FATAL") || l.Contains("fatal error");
            if (l.Contains("CRASH:")) crashes++;
            if (l.Contains("vk: device lost")) devLost++;
            if (bad) {
                string key = Regex.Replace(l, @"0x[0-9a-fA-F]+|\d+", "#");
                if (seen.Add(key) && problems.Count < 25) problems.Add(l.Trim());
            }
        }
        // (its last lines: what the game did just before it ended; the virtual cores' counts left out)
        var last = new List<string>();
        for (int i = lines.Length - 1; i >= 0 && last.Count < 15; i--) {
            string l = lines[i].TrimEnd('\r');
            if (l.Trim().Length == 0 || l.Contains("vcores:")) continue;
            last.Insert(0, "  " + (l.Length > 220 ? l.Substring(0, 220) + "..." : l));
        }
        sb.Append("== ").Append(name).Append("  (").Append(lines.Length).Append(" lines)\r\n");
        if (gpuLine.Length > 0) sb.Append("  ").Append(gpuLine).Append("\r\n");
        if (swapLine.Length > 0) sb.Append("  ").Append(swapLine).Append("\r\n");
        if (fsrLine.Length > 0) sb.Append("  ").Append(fsrLine).Append("\r\n");
        sb.Append("  Crashes: ").Append(crashes).Append(" · graphics device lost: ").Append(devLost > 0 ? "YES" : "no").Append("\r\n");
        if (fps.Count > 0) {
            var sorted = new List<double>(fps);
            sorted.Sort();
            double avg = 0;
            foreach (var f in fps) avg += f;
            avg /= fps.Count;
            int u50 = 0, u40 = 0, u30 = 0;
            foreach (var f in fps) { if (f < 50) u50++; if (f < 40) u40++; if (f < 30) u30++; }
            sb.Append("  Frame rate over ").Append(fps.Count * 5 / 60).Append(" min ").Append(fps.Count * 5 % 60).Append(" s (5 s windows): average ")
              .Append(avg.ToString("0.0", Ci)).Append(", lowest ").Append(sorted[0].ToString("0.0", Ci)).Append(", median ")
              .Append(sorted[sorted.Count / 2].ToString("0.0", Ci)).Append("; windows under 50: ").Append(u50).Append(", under 40: ").Append(u40)
              .Append(", under 30: ").Append(u30).Append("\r\n");
        }
        if (statusN > 0)
            sb.Append("  Slowest frame ").Append(slowest.ToString("0", Ci)).Append(" ms; 10 s windows with a frame over 100 ms: ").Append(over100)
              .Append(", over 250 ms: ").Append(over250).Append("\r\n  Video memory at its highest: ").Append(vramHi.ToString("0.0", Ci)).Append(" of ")
              .Append(vramOf.ToString("0.0", Ci)).Append(" GB").Append(vramOf > 0 && vramHi >= vramOf * 0.95 ? "  (FULL)" : "").Append("\r\n");
        if (wsPeak > 0) sb.Append("  Game's RAM at its highest: ").Append(wsPeak.ToString("0", Ci)).Append(" MB\r\n");
        if (statusN > 0) sb.Append("  Stutters: ").Append(stut40).Append(" frames over 40 ms, ").Append(stut100).Append(" over 100 ms (Mako 4.1.1 and later)\r\n");
        sb.Append("  Slow submits: ").Append(slowSubmits).Append(" · slow texture uploads: ").Append(slowUploads).Append("\r\n");
        if (problems.Count > 0) {
            sb.Append("  Problems (the first of each kind):\r\n");
            foreach (var p in problems) sb.Append("    ").Append(p.Length > 260 ? p.Substring(0, 260) + "..." : p).Append("\r\n");
        }
        sb.Append("  Last lines:\r\n").Append(string.Join("\r\n", last.ToArray())).Append("\r\n\r\n");
    }
}

// (Mako 4.0) Test my PC: what one run of the game measured, read from its own log lines (host/nn_vi.c "frames presented" and
// "present intervals", gpu/vk "status: 600 frames ... VRAM x of y GB")
class Bench {
    public double Fps, LowFps, SlowPct, Slowest, VramUsed, VramTotal;
    public int Samples, Crashes;
    public bool DeviceLost, Exited, HadSave;
    public string Error;

    public static Bench Read(List<string> lines, int from) {
        var b = new Bench();
        double sum = 0; long all = 0, slow = 0;
        b.LowFps = double.MaxValue;
        var ci = System.Globalization.CultureInfo.InvariantCulture;
        for (int i = Math.Max(0, from); i < lines.Count; i++) {
            string l = lines[i];
            var m = Regex.Match(l, @"frames presented \(([\d.]+) fps");
            if (m.Success) { double f = double.Parse(m.Groups[1].Value, ci); sum += f; b.Samples++; b.LowFps = Math.Min(b.LowFps, f); continue; }
            m = Regex.Match(l, @"present intervals: <15\.5 ms (\d+), 15\.5-17\.8 (\d+), 17\.8-22 (\d+), 22-30 (\d+), 30-40 (\d+), over 40 (\d+)");
            if (m.Success) {
                for (int k = 1; k <= 6; k++) all += long.Parse(m.Groups[k].Value);
                slow += long.Parse(m.Groups[5].Value) + long.Parse(m.Groups[6].Value);
                continue;
            }
            m = Regex.Match(l, @"status: \d+ frames, the slowest ([\d.]+) ms; VRAM ([\d.]+) of ([\d.]+) GB");
            if (m.Success) {
                b.Slowest = Math.Max(b.Slowest, double.Parse(m.Groups[1].Value, ci));
                b.VramUsed = Math.Max(b.VramUsed, double.Parse(m.Groups[2].Value, ci));
                b.VramTotal = double.Parse(m.Groups[3].Value, ci);
                continue;
            }
            if (l.Contains("CRASH")) b.Crashes++;
            if (l.IndexOf("device lost", StringComparison.OrdinalIgnoreCase) >= 0) b.DeviceLost = true;
        }
        if (b.Samples > 0) b.Fps = sum / b.Samples; else b.LowFps = 0;
        b.SlowPct = all > 0 ? 100.0 * slow / all : 0;
        if (b.Samples < 6) b.Error = "the game showed too few frames to measure";
        return b;
    }
}

// (one line of the Recommended tab: a setting, the value for this PC, why; apply: the options.ini key and value the Apply button
// writes, null for advice only)
class RecRow {
    public string What, Value, Why, Key; public int Set; public bool Good = true;
    public string Env; public bool EnvOn;   // (a Fixes switch Apply sets: only after Test my PC)
    public RecRow(string what, string value, string why) { What = what; Value = value; Why = why; }
}

static class Fork {
    public const string Name = "Willow Woods";
    // (the update check compares the first number of the tags: the first Mako release must be numbered above amd-fix-2.1, or the
    // 2.x launchers players have would think it older and never offer it)
    public const string Base = "v0.1.2";       // (host/hos_update.c HOOKSHOT_FORK_BASE: the exe this launcher ships with)
    public const string Version = "v0.1.14";    // (HOOKSHOT_FORK_VERSION)
    public const int Api = 30;                  // (gpu/vk/vk_api.h MKWVK_API_VERSION)
    // (every release, newest first: GitHub's releases/latest leaves out pre-releases, and Willow Woods' are pre-releases.
    //  CheckUpdate reads the first)
    public const string Api_Url = "https://api.github.com/repos/zoider10-cmd/WillowWoods/releases?per_page=5";
    public const string TagPage = "https://github.com/zoider10-cmd/WillowWoods/releases/tag/";
    public const string Page = "https://github.com/zoider10-cmd/WillowWoods/releases";   // (releases/latest: 404 with pre-releases only)
    public const string Home = "https://github.com/zoider10-cmd/WillowWoods";
    public const string GameExe = "hookshot.exe";
    public const string Label = "";                  // (a test build's own name, e.g. "v4.1 TEST": shown instead of the version)
    public static string Me(string installed) { return Label.Length > 0 ? Label : Shown(installed); }
    public static string Shown(string v) { var m = Regex.Match(v ?? "", @"\d+(\.\d+)*"); return m.Success ? "v" + m.Value : v; }
}

// (Willow Woods) an update of the game folder that was cut short. nx2/make_game.py leaves Mark in a folder until its update is
// whole, and the game doesn't start there (host/update_mark.h). This launcher is the last file swapped in, so it can be the new
// one in such a folder: it looks for Mark, never only at versions. tests/test_launcher_finish.py
public static class UpdateState {
    public const string Mark = ".willow-update";
    // (what changes a save or a seed says this, before it begins, never in the middle: a save moved without its seed would be worse)
    public const string Says = "An update of this game didn't finish, so nothing was changed. Choose \"Finish update\" in the launcher first.";

    // (anything by that name, as the game looks for it)
    public static bool Unfinished(string dir) {
        try { File.GetAttributes(Path.Combine(dir, Mark)); return true; } catch { return false; }
    }

    // the first of these builders that is there and whose tools are that version (it downloads nothing), or null
    public static string Ready(string version, params string[] builders) {
        if (string.IsNullOrEmpty(version)) return null;
        foreach (string exe in builders) {
            try {
                if (string.IsNullOrEmpty(exe) || !File.Exists(exe)) continue;
                string tools = Path.Combine(Path.GetDirectoryName(exe), "tools", "version.txt");   // (builder Runner.cs Version)
                if (File.Exists(tools) && File.ReadAllText(tools).Trim() == version) return exe;
            } catch { }
        }
        return null;
    }

    // the builders that were downloaded to root, whole: one that is being unpacked, or was stopped in it, is in a .part folder
    public static string[] Fetched(string root) {
        var all = new List<string>();
        try {
            foreach (string d in Directory.GetDirectories(root)) {
                if (d.EndsWith(".part", StringComparison.OrdinalIgnoreCase)) continue;
                all.Add(Path.Combine(d, "HookshotBuilder", "HookshotBuilder.exe"));
            }
        } catch { }
        return all.ToArray();
    }

    // the newest version of these builders that are there, of those not older than have; "" when there is none
    public static string ReadyVersion(string have, params string[] builders) {
        string best = "";
        foreach (string exe in builders) {
            try {
                if (string.IsNullOrEmpty(exe) || !File.Exists(exe)) continue;
                string tools = Path.Combine(Path.GetDirectoryName(exe), "tools", "version.txt");
                string v = File.Exists(tools) ? File.ReadAllText(tools).Trim() : "";
                if (v.Contains("-") && !have.Contains("-")) continue;   // (a test's, such as v0.1.999-test: never for a release)
                if (v.Length > 0 && !Lower(v, have) && (best.Length == 0 || Lower(best, v))) best = v;
            } catch { }
        }
        return best;
    }

    // the version that finishes it: the newest release, when it was found, can (it has a builder to download, or one of it is
    // ready) and isn't older than this launcher; else a ready builder's (ReadyVersion); else "": it can't be finished now
    public static string Target(bool online, string newest, bool can, string have, string ready) {
        if (online && can && !string.IsNullOrEmpty(newest) && !Lower(newest, have)) return newest;
        return ready ?? "";
    }

    static bool Lower(string a, string b) {
        var x = Regex.Match(a, @"\d+(\.\d+)*"); var y = Regex.Match(b, @"\d+(\.\d+)*");
        if (!x.Success || !y.Success) return false;
        string[] m = x.Value.Split('.'), n = y.Value.Split('.');
        for (int i = 0; i < Math.Max(m.Length, n.Length); i++) {
            int u = i < m.Length ? int.Parse(m[i]) : 0, v = i < n.Length ? int.Parse(n[i]) : 0;
            if (u != v) return u < v;
        }
        return false;
    }
}

// (Willow Woods) the Randomizer page's layout (asked 2026-11-21): sections by what a setting does, each row with a dot for
// how far it has been tested (green tested in play, yellow should work, red not made yet), and related settings side by
// side in one row (RandoDuo: two settings, each its own picker). The settings themselves, their order and values stay
// RandoRows' (a seed's ID). As a setting is tested in play it moves to Tested here.
class RandoHalf { public string Key, Caption; }
class RandoDuo {
    public string Id, Label, Help; public RandoHalf A, B;
    public int[] BWhen;   // (the first's values that make the second mean something; null: any but 0)
    public bool BOn(int a) { return BWhen == null ? a != 0 : Array.IndexOf(BWhen, a) >= 0; }
}
class RandoSection { public string Title, Sub; public Color Accent; public string[] Rows; }
static class RandoLayout {
    public static readonly Color Tested = Color.FromArgb(124, 210, 104), ShouldWork = Color.FromArgb(232, 190, 96),
                                 Experimental = Color.FromArgb(240, 112, 86), SectionColor = Color.FromArgb(172, 214, 98);
    // (how far each is tested: Tested unless named here)
    static readonly string[] ShouldWorkKeys = { "rando_ganon_bridge", "rando_bridge_medallions", "rando_hints", "rando_water_gate", "rando_magic", "rando_ageless_items", "rando_ageless_tunics",
        "rando_chest_size", "rando_master_sword", "rando_infinite_ammo", "rando_epona_song", "rando_ocarinas", "rando_any_fish", "rando_skull_kid_fast", "rando_fairy_prices", "rando_archery_wins", "rando_maps", "rando_boss_keys", "rando_pots", "rando_gerudo_card" };   // (tested by the owner: rando_low_health 2026-12-03; rando_skip_tower, rando_fast_push, rando_fast_crawl, the Gerudo guards and the house's hints 2026-12-04)
    // (the stress test, 2026-12-04: with Chests Off the seed tool shuffles nothing at all, and the rows of what is shuffled
    //  said so here and there. These rows are dimmed and say "Needs Chests" while Chests is Off: every row of what is shuffled,
    //  the goal and the experimental shuffles, which the seed tool makes only with a placement)
    public static readonly HashSet<string> NeedsChests = new HashSet<string> {
        "rando_heart_pieces", "rando_scrubs", "rando_pots", "rando_skulltulas", "rando_skulltulas_day", "rando_quests", "rando_light_arrows",
        "rando_songs", "rando_ocarinas", "rando_shops", "rando_shop_shelves", "rando_fairy_prices", "rando_major", "rando_sword_shield",
        "rando_master_sword", "rando_gerudo_card", "rando_magic", "rando_keys", "rando_keyrings", "rando_boss_keys", "rando_maps",
        "rando_dungeon_rewards", "rando_triforce_hunt", "rando_triforce_need", "rando_entrances", "rando_entrances_mix", "rando_boss_shuffle",
        "rando_no_logic" };
    public const string NeedsChestsWords = "Needs Chests";
    public static readonly string[] NotYetKeys = { "rando_keys", "rando_dungeon_rewards", "rando_keyrings", "rando_entrances", "rando_entrances_mix", "rando_boss_shuffle", "rando_jabu_adult", "rando_no_logic", "rando_triforce_hunt", "rando_triforce_need" };
    public static Color Status(string key) {
        if (Array.IndexOf(NotYetKeys, key) >= 0) return Experimental;
        return Array.IndexOf(ShouldWorkKeys, key) >= 0 ? ShouldWork : Tested;
    }
    public static readonly RandoDuo[] Duos = {
        new RandoDuo { Id = "skulltulas", Label = "Gold Skulltulas", A = new RandoHalf { Key = "rando_skulltulas", Caption = "Shuffled" },
            B = new RandoHalf { Key = "rando_skulltulas_day", Caption = "Out by day too" }, BWhen = new[] { 0, 1, 2, 3 },
            Help = "Shuffled: which Gold Skulltulas take part as chests do (their token can be anywhere; the Skulltula house's rewards ask for their tokens). Out by day too: the 30 that only come out at night are there by day as well (moves no item)." },
        new RandoDuo { Id = "quests", Label = "Quest rewards", A = new RandoHalf { Key = "rando_quests", Caption = "Shuffled" },
            B = new RandoHalf { Key = "rando_light_arrows", Caption = "Light Arrows too" },
            Help = "What some characters give takes part with the chests: Darunia, mini-games (the frogs of Zora's River among them), side quests, the Gold Skulltula family and the three Great Fairies of the spells. Light Arrows too: the Light Arrows Zelda gives can be anywhere as well." },
        new RandoDuo { Id = "songs", Label = "Songs", A = new RandoHalf { Key = "rando_songs", Caption = "Shuffled" },
            B = new RandoHalf { Key = "rando_ocarinas", Caption = "Ocarinas too" },
            Help = "Song spots: the twelve songs among the twelve lessons. Anywhere: the songs are items like any other (some stay in lessons, which hold few other items). Ocarinas too: Saria's Fairy Ocarina and Zelda's Ocarina of Time are in the shuffle; every check that needs a song then needs the Fairy Ocarina." },
        new RandoDuo { Id = "shops", Label = "Shops", A = new RandoHalf { Key = "rando_shops", Caption = "Prices" },
            B = new RandoHalf { Key = "rando_shop_shelves", Caption = "Every shelf" },
            Help = "Shop shelves sell shuffled items, once each. Prices: Low prices are gentler, Any price is rolled from 10 to 750 rupees, Affordable keeps every price within the wallet you can have by then; a price asks for a wallet that holds it. Every shelf: all the shelves of the six shops take part (supplies then come from grass, pots and enemies); without it four shelves of each shop do." },
        new RandoDuo { Id = "forest", Label = "Kokiri Forest", A = new RandoHalf { Key = "rando_open_deku", Caption = "Deku Tree open" },
            B = new RandoHalf { Key = "rando_open_forest", Caption = "Exit open" }, BWhen = new[] { 0, 1 },
            Help = "From a new game's start. Deku Tree open: Mido lets Link by without a sword and a shield. Exit open: Link can leave the forest before the Deku Tree is done." },
        new RandoDuo { Id = "bridge", Label = "Ganon's Castle bridge", A = new RandoHalf { Key = "rando_ganon_bridge", Caption = "Bridge" },
            B = new RandoHalf { Key = "rando_bridge_medallions", Caption = "Medallions" }, BWhen = new[] { 2 },
            Help = "Bridge: Open is there from the start; Medallions asks for medallions (how many: Medallions, 6 to 3). Moves no item; the logic still asks for every progression item for the castle." },
        new RandoDuo { Id = "ageless", Label = "Either age's", A = new RandoHalf { Key = "rando_ageless", Caption = "Swords" },
            B = new RandoHalf { Key = "rando_ageless_items", Caption = "Items" }, BWhen = new[] { 0, 1 },
            Help = "Swords: young Link can hold the adult's swords and the adult the Kokiri Sword. Items: young Link can use the Bow, Hammer, Hookshot, Longshot and boots, the adult the Slingshot, Boomerang and Deku Sticks (some cutscenes look stretched)." },
        new RandoDuo { Id = "skips", Label = "Skip scenes", A = new RandoHalf { Key = "rando_skip_intro", Caption = "The opening" },
            B = new RandoHalf { Key = "rando_skip_cutscenes", Caption = "Cutscenes" }, BWhen = new[] { 0, 1 },
            Help = "The opening: a new game starts in Link's house, without the narration and Navi's flight. Cutscenes: passed over as they start; scenes made of talk keep only what they do, and song lessons go straight to the song. Chests, item scenes, the Great Fairies and the Royal Family's Tomb still play. Moves no item." },
        new RandoDuo { Id = "triforce", Label = "Triforce Hunt", A = new RandoHalf { Key = "rando_triforce_hunt", Caption = "Pieces" },
            B = new RandoHalf { Key = "rando_triforce_need", Caption = "Required" }, BWhen = new[] { 1, 2, 3, 4, 5 },
            Help = "Pieces: that many Triforce Pieces are added to the shuffle, and the seed is won by finding them: the ending plays when you pick up the last one required. Ganon is not needed. Required: how many win the seed, all of them or fewer. Pieces can be in chests, characters' gifts, Pieces of Heart, pots and on Gold Skulltulas; not yet on shop shelves or with Deku Scrubs." },
        new RandoDuo { Id = "rupees", Label = "Rupees", A = new RandoHalf { Key = "rando_start_rupees", Caption = "Start with" },
            B = new RandoHalf { Key = "rando_rupee_fill", Caption = "Pick-ups fill the wallet" }, BWhen = new[] { 0, 1 },
            Help = "Start with 200: a new game starts with 200 rupees. Pick-ups fill the wallet: a rupee lying in the world or dropped by grass, pots and enemies fills the wallet to what it holds (not chests, shops or prizes). Moves no item." },
    };
    // (an entry "-Words" is a smaller heading inside its section, over the rows after it: the long sections in groups. Asked
    //  2026-12-03: the owner's tidy-up, points 2, 8, 9)
    public static readonly RandoSection[] Sections = {
        new RandoSection { Title = "WHAT'S SHUFFLED", Sub = "where items can be", Accent = SectionColor,
            Rows = new[] { "rando_on", "-Where items hide", "rando_chests", "rando_heart_pieces", "rando_scrubs", "rando_pots", "+skulltulas", "+quests", "+songs",
                           "+shops", "rando_fairy_prices",
                           "-Which items take part", "rando_major", "rando_sword_shield", "rando_master_sword", "rando_gerudo_card", "rando_magic",
                           "-Dungeon items", "rando_keys", "rando_keyrings", "rando_boss_keys", "rando_maps", "rando_dungeon_rewards" } },
        new RandoSection { Title = "OPEN WORLD", Sub = "what's open from a new game's start", Accent = SectionColor,
            Rows = new[] { "+forest", "rando_open_door", "rando_letter", "+bridge", "rando_water_gate" } },
        new RandoSection { Title = "ITEMS", Sub = "how items work", Accent = SectionColor,
            Rows = new[] { "rando_progressive", "+ageless", "rando_ageless_tunics" } },
        // (Triforce Hunt, asked 2026-12-03: share/design-triforce-hunt.md)
        new RandoSection { Title = "GOAL", Sub = "how the seed is won", Accent = SectionColor,
            Rows = new[] { "+triforce" } },
        new RandoSection { Title = "QUALITY OF LIFE", Sub = "moves no item: can be changed for a seed being played", Accent = SectionColor,
            Rows = new[] { "-Faster", "+skips", "rando_fast_push", "rando_fast_crawl", "rando_skull_kid_fast", "rando_skip_tower", "rando_any_fish", "rando_archery_wins",
                           "-Help", "rando_hints", "rando_house_hints", "rando_chest_size",
                           "-Easier", "+rupees", "rando_ammo_pickups", "rando_infinite_ammo", "rando_epona_song", "rando_free_scarecrow", "rando_castle_guards",
                           "rando_gerudo_guards", "rando_soil_bottle", "rando_low_health" } },
        new RandoSection { Title = "EXPERIMENTAL", Sub = "not finished: a seed may break or not be beatable", Accent = Experimental,
            Rows = new[] { "rando_entrances", "rando_entrances_mix", "rando_boss_shuffle", "rando_jabu_adult", "rando_no_logic" } },
    };
    public static RandoDuo Duo(string entry) {
        if (!entry.StartsWith("+")) return null;
        foreach (var d in Duos) if (d.Id == entry.Substring(1)) return d;
        throw new ArgumentException("no paired row " + entry);
    }
    // (the sections for the New seed window: { title, entry, entry, ... }, an entry a setting's key or "+" and a pair's id)
    public static string[][] KeySections() {
        var all = new List<string[]>();
        foreach (var s in Sections) {
            var keys = new List<string> { s.Title.Substring(0, 1) + s.Title.Substring(1).ToLowerInvariant() };
            foreach (string e in s.Rows) if (e != "rando_on" && !e.StartsWith("-")) keys.Add(e);   // (the window has no groups)
            all.Add(keys.ToArray());
        }
        return all.ToArray();
    }
}

// (Willow Woods) a row of two settings side by side (RandoDuo): each half its own picker, its arrows and its list. The
// settings' own selectors stay hidden and do the work; the second half is dimmed while the first makes it mean nothing.
class DuoSelector : Selector {
    public Selector SA, SB; public RandoDuo D;
    const float LabelW = 200;
    RectangleF HalfR(int k) {
        float w = (R.Width - LabelW - 16) / 2;
        return new RectangleF(R.X + LabelW + k * (w + 8), R.Y + 6, w, R.Height - 12);
    }
    static RectangleF ArrowL(RectangleF h) { return new RectangleF(h.Right - 60, h.Y + 6, 26, h.Height - 12); }
    static RectangleF ArrowR(RectangleF h) { return new RectangleF(h.Right - 30, h.Y + 6, 26, h.Height - 12); }
    bool BOn { get { return D.BOn(SA.Value); } }
    public override void Down(PointF p, LauncherForm ui) {
        for (int k = 0; k < 2; k++) {
            var h = HalfR(k); var s = k == 0 ? SA : SB;
            if (!h.Contains(p)) continue;
            if (k == 1 && !BOn) return;
            if (s.Last == 0 || s.Dimmed) return;
            if (ArrowL(h).Contains(p)) { s.Set(s.Index - 1, true); return; }
            if (ArrowR(h).Contains(p)) { s.Set(s.Index + 1, true); return; }
            s.R = h;   // (the list opens under this half)
            ui.ShowList(s);
            return;
        }
    }
    public override string Help { get { return (SA.Dimmed ? RandoLayout.NeedsChestsWords + ": it does nothing while Chests is Off. " : "") + HelpText; } }
    public override void Paint(Graphics g, LauncherForm ui) {
        float hov = Hover;
        using (var path = Theme.Round(R, 12)) {
            using (var br = new SolidBrush(Theme.Mix(Theme.Card, Theme.CardHi, hov))) g.FillPath(br, path);
            using (var pen = new Pen(Theme.Mix(Theme.Line, Theme.A(Theme.Blue, 200), hov), 1f)) g.DrawPath(pen, path);
        }
        if (Status != Color.Empty) using (var b = new SolidBrush(Status)) g.FillEllipse(b, R.X + 14, R.Y + R.Height / 2 - 4, 8, 8);
        Theme.Text_(g, Label.ToUpperInvariant(), Theme.Label, Theme.Text, new RectangleF(R.X + 30, R.Y, LabelW - 34, R.Height),
                    StringAlignment.Near, StringAlignment.Center);
        for (int k = 0; k < 2; k++) {
            var h = HalfR(k); var s = k == 0 ? SA : SB; var half = k == 0 ? D.A : D.B;
            bool on = (k == 0 || BOn) && !s.Dimmed;
            bool over = ui.MouseIn(h) && on;
            using (var path = Theme.Round(h, 9)) {
                using (var br = new SolidBrush(Theme.A(over ? Theme.CardHi : Theme.Bg1, on ? 255 : 120))) g.FillPath(br, path);
                using (var pen = new Pen(Theme.A(over ? Theme.Blue : Theme.Line, on ? 255 : 90), 1f)) g.DrawPath(pen, path);
            }
            Theme.Text_(g, half.Caption, Theme.Small, on ? Theme.Dim : Theme.Faint, new RectangleF(h.X + 10, h.Y + 3, h.Width - 70, 16),
                        StringAlignment.Near, StringAlignment.Near);
            string v = s.Dimmed ? RandoLayout.NeedsChestsWords : s.Last == 0 ? NotYet : s.Index >= 0 ? s.Items[s.Index] : "";
            Theme.Text_(g, v, Theme.Value, on && s.Last > 0 ? Theme.Text : Theme.Faint, new RectangleF(h.X + 10, h.Y + 17, h.Width - 70, 22),
                        StringAlignment.Near, StringAlignment.Near);
            if (on && s.Last > 0) {
                Arrow2(g, ArrowL(h), true, s.Index > 0, ui.MouseIn(ArrowL(h)));
                Arrow2(g, ArrowR(h), false, s.Index < s.Last, ui.MouseIn(ArrowR(h)));
            }
        }
    }
    static void Arrow2(Graphics g, RectangleF r, bool left, bool on, bool over) {
        if (over && on) using (var p = Theme.Round(r, 7)) using (var b = new SolidBrush(Theme.A(Theme.Blue, 60))) g.FillPath(b, p);
        float cx = r.X + r.Width / 2, cy = r.Y + r.Height / 2, s = 4f;
        using (var pen = new Pen(on ? (over ? Color.White : Theme.Dim) : Theme.A(Theme.Faint, 120), 2f) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round })
            if (left) g.DrawLines(pen, new[] { new PointF(cx + s * 0.5f, cy - s), new PointF(cx - s * 0.5f, cy), new PointF(cx + s * 0.5f, cy + s) });
            else g.DrawLines(pen, new[] { new PointF(cx - s * 0.5f, cy - s), new PointF(cx + s * 0.5f, cy), new PointF(cx - s * 0.5f, cy + s) });
    }
}

// (Willow Woods) the seed's ID on the Randomizer page: big, and a click copies it
class SeedIdBtn : Widget {
    public Func<string> Id; public Action Click;
    float copied = -10;
    public override void Down(PointF p, LauncherForm ui) { if (Click != null) { Click(); copied = ui.Time; } }
    public override void Paint(Graphics g, LauncherForm ui) {
        float h = Hover;
        string id = Id();
        using (var path = Theme.Round(R, 10)) {
            using (var br = new SolidBrush(Theme.Mix(Theme.Card, Theme.CardHi, h))) g.FillPath(br, path);
            using (var pen = new Pen(Theme.Mix(Theme.Line, Theme.Blue, h), 1f)) g.DrawPath(pen, path);
        }
        // (the copy mark: two sheets)
        float ix = R.Right - 30, iy = R.Y + R.Height / 2 - 8;
        using (var pen = new Pen(Theme.Mix(Theme.Dim, Theme.Cyan, h), 1.5f)) {
            g.DrawRectangle(pen, ix + 4, iy, 10, 12);
            g.DrawRectangle(pen, ix, iy + 4, 10, 12);
        }
        bool justCopied = ui.Time - copied < 1.6f;
        string text = justCopied ? "Copied: share it to play the same seed" : id ?? "No seed yet";
        bool wide = !justCopied && g.MeasureString(text, Theme.Strong).Width > R.Width - 48;   // (the longest IDs: the smaller font)
        Theme.Text_(g, text, justCopied || wide ? Theme.Body : Theme.Strong, justCopied ? Theme.Cyan : id == null ? Theme.Faint : Color.White,
                    new RectangleF(R.X + 12, R.Y, R.Width - 48, R.Height), StringAlignment.Near, StringAlignment.Center);
    }
    public override bool Animating { get { return true; } }
    public override string Help { get { return "Click to copy the seed's ID. It holds the seed and every setting: a friend who pastes it plays the same seed."; } }
}

// (Willow Woods) the Archipelago bar on the Randomizer page: what this folder plays; its buttons are Btns over it (LauncherForm.OnApChoose)
class ApBar : Widget {
    public Func<string> Status;
    public override void Paint(Graphics g, LauncherForm ui) {
        string now = Status();
        using (var path = Theme.Round(R, 10)) {
            using (var br = new SolidBrush(now != null ? Theme.A(Theme.Blue, 34) : Theme.Card)) g.FillPath(br, path);
            using (var pen = new Pen(now != null ? Theme.A(Theme.Cyan, 140) : Theme.Line, 1f)) g.DrawPath(pen, path);
        }
        Theme.Text_(g, "ARCHIPELAGO", Theme.Label, Theme.Dim, new RectangleF(R.X + 14, R.Y, 110, R.Height), StringAlignment.Near, StringAlignment.Center);
        Theme.Text_(g, now ?? "Not playing one", Theme.Small,
                    now != null ? Color.White : Theme.Faint, new RectangleF(R.X + 124, R.Y, R.Width - 124 - 340, R.Height), StringAlignment.Near, StringAlignment.Center);
    }
    public override string Help { get { return "Archipelago: a game shared with other players, each in their own game. Set up makes your files for Archipelago from your game and settings; Choose game file takes the .apww.json the room made for you, and Play builds your seed from it."; } }
}

// (Willow Woods) the first start's guide: three steps
class WelcomeForm : Form {
    public WelcomeForm() {
        Text = "Welcome to " + Fork.Name;
        FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false; MinimizeBox = false; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(520, 360);
        BackColor = Theme.Bg1; ForeColor = Theme.Text; Font = new Font("Segoe UI", 10f);
        var title = new Label { Text = "Welcome to " + Fork.Name, AutoSize = true, Location = new Point(24, 20),
                                Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = Theme.Cyan };
        string[] steps = {
            "1.  Randomizer tab: pick a preset (Beginner is a good start) or set each setting. They are sorted by how tested they are: the ones under \"Does not work yet\" are not made yet: leave them off.",
            "2.  Cosmetics tab, if you like: colours for the tunics, the hearts, the shields and more.",
            "3.  Press Continue. A new seed makes the first start take a few minutes: let it finish.",
            "Tip: click the seed's ID to copy it. A friend who pastes it plays the very same seed.",
        };
        int y = 70;
        var controls = new List<Control> { title };
        foreach (string s in steps) {
            int need = TextRenderer.MeasureText(s, Font, new Size(472, 0), TextFormatFlags.WordBreak).Height;
            var l = new Label { Text = s, AutoSize = false, Location = new Point(24, y), Size = new Size(472, need + 4),
                                ForeColor = s.StartsWith("Tip") ? Theme.Dim : Theme.Text };
            controls.Add(l);
            y += l.Height + 10;
        }
        var go = new Button { Text = "Set up a randomizer", DialogResult = DialogResult.OK };
        var later = new Button { Text = "Later", DialogResult = DialogResult.Cancel };
        foreach (var b in new[] { go, later }) {
            b.FlatStyle = FlatStyle.Flat; b.BackColor = Theme.Card; b.ForeColor = Color.White; b.FlatAppearance.BorderColor = Theme.Line;
        }
        go.BackColor = Theme.Blue;
        go.SetBounds(276, y + 10, 150, 32); later.SetBounds(432, y + 10, 70, 32);
        ClientSize = new Size(520, y + 58);
        controls.Add(go); controls.Add(later);
        Controls.AddRange(controls.ToArray());
        AcceptButton = go; CancelButton = later;
    }
}

// (Willow Woods) a heading over a group of rows in a scrolling list: its name in its colour, a few words after, a line
class Heading : Widget {
    public string Text, Sub; public Color Accent;
    public bool DotKey;   // (the Randomizer page's first: what the rows' dots say, at its right end. Asked 2026-12-03: they had no key)
    public override bool Hit(PointF p) { return false; }
    public override void Paint(Graphics g, LauncherForm ui) {
        using (var b = new SolidBrush(Accent)) g.FillEllipse(b, R.X + 2, R.Y + R.Height / 2 - 5, 8, 8);
        var size = g.MeasureString(Text, Theme.Caps);
        using (var b = new SolidBrush(Accent)) g.DrawString(Text, Theme.Caps, b, R.X + 16, R.Y + R.Height / 2 - size.Height / 2 - 1);
        float right = R.Right;
        if (DotKey) {
            var key = new[] { new KeyValuePair<Color, string>(RandoLayout.Tested, "tested"), new KeyValuePair<Color, string>(RandoLayout.ShouldWork, "should work"),
                              new KeyValuePair<Color, string>(RandoLayout.Experimental, "experimental") };
            for (int i = key.Length - 1; i >= 0; i--) {
                float w = g.MeasureString(key[i].Value, Theme.Small).Width;
                right -= w;
                Theme.Text_(g, key[i].Value, Theme.Small, Theme.Dim, new RectangleF(right, R.Y, w + 4, R.Height), StringAlignment.Near, StringAlignment.Center);
                using (var b = new SolidBrush(key[i].Key)) g.FillEllipse(b, right - 12, R.Y + R.Height / 2 - 4, 8, 8);
                right -= 26;
            }
        }
        Theme.Text_(g, Sub, Theme.Small, Theme.Dim, new RectangleF(R.X + 26 + size.Width, R.Y, right - R.X - size.Width - 26, R.Height),
                    StringAlignment.Near, StringAlignment.Center);
        using (var pen = new Pen(Theme.A(Accent, 70))) g.DrawLine(pen, R.X, R.Bottom - 1, R.Right, R.Bottom - 1);
    }
}

// (Willow Woods) a group's name inside a section ("-Words" in RandoLayout.Sections): smaller, no line
class SubHeading : Widget {
    public string Text;
    public override bool Hit(PointF p) { return false; }
    public override void Paint(Graphics g, LauncherForm ui) {
        Theme.Text_(g, Text, Theme.Label, Theme.A(Theme.Text, 190), new RectangleF(R.X + 4, R.Y, R.Width - 4, R.Height), StringAlignment.Near, StringAlignment.Center);
    }
}

static class Theme {
    // (Willow Woods: the forest's colours, dark moss and bark, leaf greens for the accents. The names stay Mako's)
    public static readonly Color Bg0 = Color.FromArgb(7, 10, 6);
    public static readonly Color Bg1 = Color.FromArgb(13, 19, 11);
    public static readonly Color Card = Color.FromArgb(19, 27, 16);
    public static readonly Color CardHi = Color.FromArgb(28, 40, 23);
    public static readonly Color Line = Color.FromArgb(46, 62, 38);
    public static readonly Color Text = Color.FromArgb(238, 244, 228);
    public static readonly Color Dim = Color.FromArgb(152, 168, 134);
    public static readonly Color Faint = Color.FromArgb(94, 108, 82);
    public static readonly Color Blue = Color.FromArgb(84, 156, 62);
    public static readonly Color Cyan = Color.FromArgb(172, 214, 98);
    public static readonly Color Green = Color.FromArgb(112, 214, 112);
    public static readonly Color Amber = Color.FromArgb(255, 181, 71);
    public static readonly Color Red = Color.FromArgb(255, 90, 106);

    public static Color Mix(Color a, Color b, float t) {
        t = Math.Max(0, Math.Min(1, t));
        return Color.FromArgb((int)(a.A + (b.A - a.A) * t), (int)(a.R + (b.R - a.R) * t), (int)(a.G + (b.G - a.G) * t), (int)(a.B + (b.B - a.B) * t));
    }
    public static Color A(Color c, int a) { return Color.FromArgb(Math.Max(0, Math.Min(255, a)), c); }
    public static GraphicsPath Round(RectangleF r, float rad) {
        var p = new GraphicsPath();
        float d = Math.Min(rad * 2, Math.Min(r.Width, r.Height));
        if (d <= 0.5f) { p.AddRectangle(r); return p; }
        p.AddArc(r.X, r.Y, d, d, 180, 90);
        p.AddArc(r.Right - d, r.Y, d, d, 270, 90);
        p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
        p.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
        p.CloseFigure();
        return p;
    }
    static HashSet<string> installed;
    public static Font Pick(float size, FontStyle style, params string[] names) {
        if (installed == null) {
            installed = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            using (var fonts = new InstalledFontCollection()) foreach (var f in fonts.Families) installed.Add(f.Name);
        }
        foreach (var n in names) if (installed.Contains(n)) return new Font(n, size, style, GraphicsUnit.Pixel);
        return new Font("Segoe UI", size, style, GraphicsUnit.Pixel);
    }
    public static readonly Font Small = Pick(12f, FontStyle.Regular, "Segoe UI");
    public static readonly Font Body = Pick(13.5f, FontStyle.Regular, "Segoe UI");
    public static readonly Font Label = Pick(11.5f, FontStyle.Bold, "Segoe UI Semibold", "Segoe UI");
    public static readonly Font Value = Pick(15f, FontStyle.Regular, "Segoe UI Semibold", "Segoe UI");
    public static readonly Font Strong = Pick(15f, FontStyle.Regular, "Segoe UI Semibold", "Segoe UI");
    public static readonly Font Tab = Pick(15f, FontStyle.Regular, "Segoe UI Semibold", "Segoe UI");
    public static readonly Font Mark = Pick(52f, FontStyle.Bold, "Bahnschrift", "Segoe UI Black", "Segoe UI");
    public static readonly Font MarkSmall = Pick(44f, FontStyle.Bold, "Bahnschrift", "Segoe UI Black", "Segoe UI");   // (Willow Woods: the longer name, to fit the left panel)
    public static readonly Font Play = Pick(24f, FontStyle.Bold, "Bahnschrift", "Segoe UI Black", "Segoe UI");
    public static readonly Font Caps = Pick(11f, FontStyle.Regular, "Bahnschrift", "Segoe UI");

    public static void Text_(Graphics g, string s, Font f, Color c, RectangleF r, StringAlignment h, StringAlignment v) {
        using (var b = new SolidBrush(c))
        using (var fmt = new StringFormat { Alignment = h, LineAlignment = v, Trimming = StringTrimming.EllipsisCharacter })
            g.DrawString(s, f, b, r, fmt);
    }
    // (letter-spaced capitals, centred on cx)
    public static void Spaced(Graphics g, string s, Font f, Brush b, float cx, float y, float spacing) {
        var fmt = StringFormat.GenericTypographic;
        float total = 0;
        var w = new float[s.Length];
        for (int i = 0; i < s.Length; i++) { w[i] = s[i] == ' ' ? f.Size * 0.32f : g.MeasureString(s[i].ToString(), f, 1000, fmt).Width; total += w[i]; }   // (a space measures 0 typographically)
        total += spacing * (s.Length - 1);
        float x = cx - total / 2;
        for (int i = 0; i < s.Length; i++) { g.DrawString(s[i].ToString(), f, b, x, y, fmt); x += w[i] + spacing; }
    }
}

// ---- the widgets: rectangles the window paints and hit-tests itself ----
abstract class Widget {
    public RectangleF R;
    public int Page = -1;        // (-1: always shown; else the tab it belongs to)
    public int HideOn = -1, HideOn2 = -1;   // (an always-shown widget left out on these pages)
    public float Hover;          // (0..1, eased toward the mouse)
    public bool Enabled = true;
    public bool Scrolls;         // (a row of a list that scrolls: shown and pressed only inside the list's view. The Randomizer page's settings)
    public float HomeY;          // (its R.Y with the list at its top)
    public virtual string Help { get { return null; } }
    public virtual bool Hit(PointF p) { return Enabled && R.Contains(p); }
    public abstract void Paint(Graphics g, LauncherForm ui);
    public virtual void Down(PointF p, LauncherForm ui) { }
    public virtual bool Animating { get { return false; } }
    public virtual void Tick() { }
    public virtual void Press(PointF p, LauncherForm ui) { }     // (Mako 4.1: the button went down on it)
    public virtual void DragTo(PointF p, LauncherForm ui) { }    // (moved with the button down)
    public virtual void Release(LauncherForm ui) { }             // (the button let go, wherever)
}

class Btn : Widget {
    public enum Kind { Ghost, Primary, Play, Link }
    public string Text; public Kind Style; public Action Click; public Font Font = Theme.Strong;
    public bool Gold;   // (Mako: the Master Quest Play button)
    public Func<string> Sub;   // (Willow Woods: a line under a Play button's word, when there is one)
    public Image Logo;  // (Mako: the left panel's Master Quest button: its logo on a dark button)
    public override void Down(PointF p, LauncherForm ui) { if (Click != null) Click(); }
    public override void Paint(Graphics g, LauncherForm ui) {
        float h = Hover;
        if (Style == Kind.Link) {
            Theme.Text_(g, Text, Theme.Small, Theme.Mix(Theme.Dim, Theme.Cyan, h), R, StringAlignment.Near, StringAlignment.Center);
            return;
        }
        if (Style == Kind.Play) { PaintPlay(g, ui); return; }
        using (var path = Theme.Round(R, 10)) {
            if (Style == Kind.Primary && Enabled) {
                using (var br = new LinearGradientBrush(R, Theme.Mix(Theme.Blue, Theme.Cyan, h * 0.5f), Theme.Mix(Color.FromArgb(100, 176, 68), Theme.Blue, h),
                                                        LinearGradientMode.ForwardDiagonal)) g.FillPath(br, path);
                using (var pen = new Pen(Theme.A(Color.White, 40 + (int)(50 * h)), 1f)) g.DrawPath(pen, path);
            } else {
                using (var br = new SolidBrush(Theme.Mix(Theme.Card, Theme.CardHi, h))) g.FillPath(br, path);
                using (var pen = new Pen(Theme.Mix(Theme.Line, Theme.Blue, h), 1f)) g.DrawPath(pen, path);
            }
        }
        Color fg = !Enabled ? Theme.Faint : Style == Kind.Primary ? Color.White : Theme.Mix(Theme.Text, Color.White, h);
        Theme.Text_(g, Text, Font, fg, R, StringAlignment.Center, StringAlignment.Center);
    }
    void PaintPlay(Graphics g, LauncherForm ui) {
        float t = ui.Time, h = Hover;
        if (Gold) { PaintGold(g); return; }
        float pulse = 0.5f + 0.5f * (float)Math.Sin(t * 2.2);
        // (the glow under it, breathing)
        for (int i = 8; i >= 1; i--) {
            var gr = RectangleF.Inflate(R, i * 2.2f, i * 2.2f);
            using (var p = Theme.Round(gr, 16 + i * 2))
            using (var b = new SolidBrush(Theme.A(Gold ? Theme.Amber : Theme.Blue, (int)((5 + 6 * pulse + 8 * h) * (Enabled ? 1 : 0.2f))))) g.FillPath(b, p);
        }
        using (var path = Theme.Round(R, 16)) {
            // (Willow Woods: a deep forest green, lighter under the mouse: white words on the bright green were hard to read)
            Color top0 = Gold ? Color.FromArgb(232, 168, 52) : Color.FromArgb(62, 118, 44), top1 = Gold ? Color.FromArgb(255, 214, 120) : Color.FromArgb(82, 146, 58);
            Color bot0 = Gold ? Color.FromArgb(150, 92, 18) : Color.FromArgb(30, 70, 24), bot1 = Gold ? Theme.Amber : Color.FromArgb(44, 94, 34);
            using (var br = new LinearGradientBrush(R, Theme.Mix(top0, top1, h * 0.4f), Theme.Mix(bot0, bot1, h),
                                                    LinearGradientMode.Vertical)) g.FillPath(br, path);
            // (a shine sweeping across now and then)
            float sweep = (t % 4.5f) / 1.3f;
            if (sweep < 1) {
                float x = R.X - 120 + (R.Width + 240) * sweep;
                var band = new RectangleF(x, R.Y, 120, R.Height);
                var state = g.Save();
                g.SetClip(path);
                using (var br = new LinearGradientBrush(new RectangleF(x - 1, R.Y, 122, R.Height), Color.FromArgb(0, 255, 255, 255), Color.FromArgb(0, 255, 255, 255), 0f)) {
                    var blend = new ColorBlend(3);
                    blend.Colors = new[] { Color.FromArgb(0, 255, 255, 255), Color.FromArgb(70, 255, 255, 255), Color.FromArgb(0, 255, 255, 255) };
                    blend.Positions = new[] { 0f, 0.5f, 1f };
                    br.InterpolationColors = blend;
                    g.FillRectangle(br, band);
                }
                g.Restore(state);
            }
            using (var top = new LinearGradientBrush(new RectangleF(R.X, R.Y, R.Width, R.Height / 2 + 1), Color.FromArgb(22, 255, 255, 255), Color.FromArgb(0, 255, 255, 255), LinearGradientMode.Vertical)) {
                var state = g.Save(); g.SetClip(path); g.FillRectangle(top, R.X, R.Y, R.Width, R.Height / 2); g.Restore(state);
            }
            using (var pen = new Pen(Color.FromArgb(90, 255, 255, 255), 1.2f)) g.DrawPath(pen, path);
        }
        string sub = Sub != null ? Sub() : null;
        using (var b = new SolidBrush(Color.FromArgb(Enabled ? 110 : 40, 0, 0, 0)))   // (a soft shadow under the words)
            Theme.Spaced(g, Text, Theme.Play, b, R.X + R.Width / 2 + 1, R.Y + R.Height / 2 - Theme.Play.Size * 0.62f - (sub != null ? 8 : 0) + 2, 6);
        using (var b = new SolidBrush(Enabled ? Color.White : Theme.A(Color.White, 120)))
            Theme.Spaced(g, Text, Theme.Play, b, R.X + R.Width / 2, R.Y + R.Height / 2 - Theme.Play.Size * 0.62f - (sub != null ? 8 : 0), 6);
        if (sub != null)
            Theme.Text_(g, sub, Theme.Small, Color.FromArgb(255, 232, 196, 110), new RectangleF(R.X, R.Bottom - 22, R.Width, 18),
                        StringAlignment.Center, StringAlignment.Center);
    }
    public override bool Animating { get { return Style == Kind.Play && !Gold; } }
    // (Mako: the Master Quest Play button, plain: a deep gold, lighter under the mouse)
    void PaintGold(Graphics g) {
        float h = Hover;
        if (Logo != null) {
            using (var path = Theme.Round(R, 14)) {
                using (var br = new LinearGradientBrush(R, Theme.Mix(Color.FromArgb(26, 22, 18), Color.FromArgb(40, 33, 24), h), Color.FromArgb(14, 12, 10),
                                                        LinearGradientMode.Vertical)) g.FillPath(br, path);
                using (var pen = new Pen(Theme.Mix(Color.FromArgb(150, 118, 62), Color.FromArgb(226, 184, 106), h), 1.2f)) g.DrawPath(pen, path);
            }
            float lh = R.Height - 8, lw = lh * Logo.Width / Logo.Height;
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            g.DrawImage(Logo, R.X + 14, R.Y + 4, lw, lh);
            using (var b = new SolidBrush(Theme.Mix(Color.FromArgb(226, 184, 106), Color.FromArgb(255, 222, 160), h)))
                Theme.Spaced(g, Text, Theme.Pick(15f, FontStyle.Bold, "Bahnschrift", "Segoe UI Semibold", "Segoe UI"), b,
                             R.X + 14 + lw + (R.Width - 14 - lw) / 2, R.Y + R.Height / 2 - 9.5f, 4);
            return;
        }
        using (var path = Theme.Round(R, 14)) {
            using (var br = new LinearGradientBrush(R, Theme.Mix(Color.FromArgb(196, 146, 62), Color.FromArgb(214, 166, 80), h),
                                                    Theme.Mix(Color.FromArgb(150, 104, 36), Color.FromArgb(170, 122, 48), h), LinearGradientMode.Vertical)) g.FillPath(br, path);
            using (var pen = new Pen(Color.FromArgb(70 + (int)(60 * h), 255, 236, 190), 1f)) g.DrawPath(pen, path);
        }
        using (var b = new SolidBrush(Color.White))
            Theme.Spaced(g, Text, Theme.Pick(20f, FontStyle.Bold, "Bahnschrift", "Segoe UI Black", "Segoe UI"), b, R.X + R.Width / 2, R.Y + R.Height / 2 - 12.5f, 5);
    }
}

// (a setting: its name above, the choice below, arrows on the right; a click on the choice opens the list)
class Selector : Widget {
    public string Key, Label, HelpText; public string[] Items; public int[] Values; public int Index;
    public Action<Selector> Changed;
    public Color[] Swatches;   // (Willow Woods: a colour beside each choice's name, Color.Empty for none)
    // (how many of its choices can be picked, from the first; 0: all of them. The randomizer's settings that are not
    // made yet, LauncherForm.RandoNotYet: with one choice left the row says so and does nothing)
    public int Limit;
    public Color Status = Color.Empty;   // (Willow Woods: the randomizer's rows, how far tested: RandoLayout.Status)
    public Func<bool> Off;   // (Willow Woods: true while another setting makes this one mean nothing: dimmed, not changed. RandoLayout.NeedsChests)
    public bool Dimmed { get { return Off != null && Off(); } }
    public int Last { get { return (Limit > 0 ? Math.Min(Limit, Items.Length) : Items.Length) - 1; } }
    public const string NotYet = "Not available yet";
    float flash;
    public override string Help { get { return (Dimmed ? RandoLayout.NeedsChestsWords + ": it does nothing while Chests is Off. " : "") + (Limit > 0 ? HelpText + (Last == 0 ? " Not available yet." : " " + Items[Last + 1] + " is not available yet.") : HelpText); } }
    RectangleF Left { get { return new RectangleF(R.Right - 72, R.Y + 14, 30, R.Height - 28); } }
    RectangleF Right { get { return new RectangleF(R.Right - 38, R.Y + 14, 30, R.Height - 28); } }
    public void Set(int i, bool notify) {
        i = Math.Max(0, Math.Min(Last, i));
        if (i == Index) return;
        Index = i; flash = 1;
        if (notify && Changed != null) Changed(this);
    }
    public int Value { get { return Values[Math.Max(0, Index)]; } }
    public override void Down(PointF p, LauncherForm ui) {
        if (Last == 0) return;   // (not available yet: nothing to choose)
        if (Dimmed) return;      // (needs another setting: nothing to choose now)
        if (Left.Contains(p)) { Set(Index - 1, true); return; }
        if (Right.Contains(p)) { Set(Index + 1, true); return; }
        ui.ShowList(this);
    }
    public override bool Animating { get { return flash > 0; } }
    public override void Tick() { flash = Math.Max(0, flash - 0.08f); }
    public override void Paint(Graphics g, LauncherForm ui) {
        float h = Hover;
        using (var path = Theme.Round(R, 12)) {
            using (var br = new SolidBrush(Theme.Mix(Theme.Card, Theme.CardHi, h))) g.FillPath(br, path);
            using (var pen = new Pen(Theme.Mix(Theme.Line, Theme.A(Theme.Blue, 200), Math.Max(h, flash)), 1f)) g.DrawPath(pen, path);
        }
        // (a thin accent on the left edge, lit on hover)
        using (var b = new SolidBrush(Theme.A(Theme.Cyan, (int)(40 + 180 * Math.Max(h, flash)))))
            using (var p = Theme.Round(new RectangleF(R.X + 1, R.Y + 14, 3, R.Height - 28), 1.5f)) g.FillPath(b, p);
        float lx = R.X + 16;
        if (Status != Color.Empty) { using (var b = new SolidBrush(Status)) g.FillEllipse(b, lx, R.Y + 13, 8, 8); lx += 13; }
        Theme.Text_(g, Label.ToUpperInvariant(), Theme.Label, Theme.Dim, new RectangleF(lx, R.Y + 9, R.Width - 90 - (lx - R.X - 16), 18), StringAlignment.Near, StringAlignment.Near);
        bool dim = Dimmed;
        Theme.Text_(g, dim ? RandoLayout.NeedsChestsWords : Last == 0 ? NotYet : Index >= 0 ? Items[Index] : "", Theme.Value, Last == 0 || dim ? Theme.Faint : Theme.Mix(Theme.Text, Color.White, flash),
                    new RectangleF(R.X + 16, R.Y + 27, R.Width - 92, 24), StringAlignment.Near, StringAlignment.Near);
        if (Swatches != null && Index >= 0 && Index < Swatches.Length && Swatches[Index] != Color.Empty) {
            float tw = g.MeasureString(Items[Index], Theme.Value).Width;
            var sw = new RectangleF(R.X + 16 + tw + 4, R.Y + 31, 14, 14);
            using (var b = new SolidBrush(Swatches[Index])) g.FillEllipse(b, sw);
            using (var pen = new Pen(Theme.A(Color.White, 90))) g.DrawEllipse(pen, sw);
        }
        Arrow(g, Left, true, Index > 0 && !dim, ui.MouseIn(Left));
        Arrow(g, Right, false, Index < Last && !dim, ui.MouseIn(Right));
    }
    static void Arrow(Graphics g, RectangleF r, bool left, bool on, bool over) {
        if (over && on) using (var p = Theme.Round(r, 8)) using (var b = new SolidBrush(Theme.A(Theme.Blue, 60))) g.FillPath(b, p);
        float cx = r.X + r.Width / 2, cy = r.Y + r.Height / 2, s = 4.5f;
        using (var pen = new Pen(on ? (over ? Color.White : Theme.Dim) : Theme.A(Theme.Faint, 120), 2f) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round })
            if (left) g.DrawLines(pen, new[] { new PointF(cx + s * 0.5f, cy - s), new PointF(cx - s * 0.5f, cy), new PointF(cx + s * 0.5f, cy + s) });
            else g.DrawLines(pen, new[] { new PointF(cx - s * 0.5f, cy - s), new PointF(cx + s * 0.5f, cy), new PointF(cx - s * 0.5f, cy + s) });
    }
}

// (Willow Woods co-op: a card of the Co-op page, its title and lines; lit while its part is the one chosen. A widget, so
//  the buttons on it paint over it)
class CoopCard : Widget {
    public string Title; public Func<string[]> Lines; public Func<bool> Lit;
    public override bool Hit(PointF p) { return false; }
    public override void Paint(Graphics g, LauncherForm ui) {
        bool lit = Lit != null && Lit();
        using (var p = Theme.Round(R, 12)) {
            using (var b = new SolidBrush(Theme.Card)) g.FillPath(b, p);
            using (var pen = new Pen(lit ? Theme.A(Theme.Blue, 200) : Theme.Line)) g.DrawPath(pen, p);
        }
        Theme.Text_(g, Title.ToUpperInvariant(), Theme.Label, lit ? Theme.Cyan : Theme.Dim, new RectangleF(R.X + 16, R.Y + 9, R.Width - 32, 18), StringAlignment.Near, StringAlignment.Near);
        string[] lines = Lines();
        for (int i = 0; i < lines.Length; i++)
            Theme.Text_(g, lines[i], i == 0 ? Theme.Value : Theme.Small, i == 0 ? Theme.Text : Theme.Dim,
                        i == 0 ? new RectangleF(R.X + 16, R.Y + 28, R.Width - 32, 24) : new RectangleF(R.X + 16, R.Y + 36 + i * 20, R.Width - 210, 20),
                        StringAlignment.Near, StringAlignment.Near);
    }
}

// (an on/off switch with its explanation)
class Toggle : Widget {
    public string Key, Label, HelpText; public bool On; public Action<Toggle> Changed;
    float knob;   // (0..1, follows On)
    public override string Help { get { return null; } }   // (its text is on it already)
    public override void Down(PointF p, LauncherForm ui) { On = !On; if (Changed != null) Changed(this); }
    public void Snap() { knob = On ? 1 : 0; }
    public override bool Animating { get { return Math.Abs(knob - (On ? 1 : 0)) > 0.01f; } }
    public override void Tick() { knob += ((On ? 1 : 0) - knob) * 0.25f; }
    public override void Paint(Graphics g, LauncherForm ui) {
        float h = Hover;
        using (var path = Theme.Round(R, 12)) {
            using (var br = new SolidBrush(Theme.Mix(Theme.Card, Theme.CardHi, h))) g.FillPath(br, path);
            using (var pen = new Pen(Theme.Mix(Theme.Line, Theme.A(Theme.Blue, 200), h), 1f)) g.DrawPath(pen, path);
        }
        Theme.Text_(g, Label, Theme.Strong, Theme.Text, new RectangleF(R.X + 20, R.Y + 14, R.Width - 110, 22), StringAlignment.Near, StringAlignment.Near);
        Theme.Text_(g, HelpText, Theme.Small, Theme.Dim, new RectangleF(R.X + 20, R.Y + 40, R.Width - 110, R.Height - 46), StringAlignment.Near, StringAlignment.Near);
        var sw = new RectangleF(R.Right - 74, R.Y + R.Height / 2 - 13, 52, 26);
        using (var p = Theme.Round(sw, 13)) {
            using (var b = new SolidBrush(Theme.Mix(Color.FromArgb(48, 66, 41), Theme.Blue, knob))) g.FillPath(b, p);
            using (var pen = new Pen(Theme.Mix(Theme.Line, Theme.Cyan, knob * 0.6f), 1f)) g.DrawPath(pen, p);
        }
        float kx = sw.X + 3 + (sw.Width - 26) * knob;
        using (var b = new SolidBrush(Theme.A(Color.Black, 70))) g.FillEllipse(b, kx, sw.Y + 4, 20, 20);
        using (var b = new SolidBrush(Color.White)) g.FillEllipse(b, kx, sw.Y + 3, 20, 20);
    }
}

// (the Save button: it names the save its game plays, SaveSlots, and opens the window to choose another)
class SlotBtn : Btn {
    public Func<string> Saves;   // (the save folder of the game it is for)
    public string Dir;
    string shown, of;
    public override void Paint(Graphics g, LauncherForm ui) {
        string folder = Saves();
        if (shown == null || of != folder || ui.SlotsChanged) { of = folder; shown = SaveSlots.Current(Dir, folder); }
        Text = "Save: " + (shown.Length > 9 && Style != Kind.Link ? shown.Substring(0, 8) + "…" : shown);
        base.Paint(g, ui);
    }
}

// (Mako) one of the Master Quest page's trials: a card, gold when chosen
class GoldChoice : Widget {
    public string Title, Sub; public Func<bool> IsOn; public Action Click;
    public override void Down(PointF p, LauncherForm ui) { if (Click != null) Click(); }
    public override void Paint(Graphics g, LauncherForm ui) {
        bool on = IsOn != null && IsOn();
        var gold = Color.FromArgb(226, 184, 106);
        using (var path = Theme.Round(R, 10)) {
            using (var b = new SolidBrush(on ? Theme.A(gold, 22) : Theme.Mix(Theme.Card, Theme.CardHi, Hover))) g.FillPath(b, path);
            using (var pen = new Pen(on ? gold : Theme.Mix(Theme.Line, Theme.A(gold, 160), Hover), on ? 1.4f : 1f)) g.DrawPath(pen, path);
        }
        Theme.Text_(g, Title, Theme.Value, on ? gold : Theme.Text, new RectangleF(R.X + 18, R.Y, 60, R.Height), StringAlignment.Near, StringAlignment.Center);
        Theme.Text_(g, Sub, Theme.Small, on ? Theme.Text : Theme.Dim, new RectangleF(R.X + 62, R.Y, R.Width - 70, R.Height), StringAlignment.Near, StringAlignment.Center);
    }
}

// (the second button of the left panel: it opens the window to choose the game and the save, and says under its name
// what Continue plays now)
class ChoiceBtn : Widget {
    public string Text; public Func<string> Now; public Action Click;
    public override void Down(PointF p, LauncherForm ui) { if (Click != null) Click(); }
    public override void Paint(Graphics g, LauncherForm ui) {
        float h = Hover;
        using (var path = Theme.Round(R, 14)) {
            using (var br = new SolidBrush(Theme.Mix(Theme.Card, Theme.CardHi, h))) g.FillPath(br, path);
            using (var pen = new Pen(Theme.Mix(Theme.Line, Theme.Blue, h), 1.2f)) g.DrawPath(pen, path);
        }
        using (var b = new SolidBrush(Theme.Mix(Theme.Text, Color.White, h)))
            Theme.Spaced(g, Text, Theme.Pick(13f, FontStyle.Bold, "Bahnschrift", "Segoe UI Semibold", "Segoe UI"), b, R.X + R.Width / 2, R.Y + 11, 3);
        Theme.Text_(g, Now(), Theme.Small, Theme.Mix(Theme.Dim, Theme.Cyan, h), new RectangleF(R.X + 8, R.Y + 34, R.Width - 16, 22),
                    StringAlignment.Center, StringAlignment.Center);
    }
}

class TabW : Widget {
    public string Text; public int Index;
    public override void Down(PointF p, LauncherForm ui) { if (ui.TabPage(ui.PageNow) != Index) ui.ShowPage(Index); }
    public override void Paint(Graphics g, LauncherForm ui) {
        bool on = ui.TabPage(ui.PageNow) == Index;
        Color c = on ? Color.White : Theme.Mix(Theme.Dim, Theme.Text, Hover);
        Theme.Text_(g, Text, Theme.Tab, c, R, StringAlignment.Center, StringAlignment.Center);
    }
}

// (Mako 4.1) a page of More: a pill in the row under the tabs
class SubTab : Widget {
    public string Text; public int Target;
    public override void Down(PointF p, LauncherForm ui) { ui.ShowPage(Target); }
    public override void Paint(Graphics g, LauncherForm ui) {
        bool on = ui.PageNow == Target;
        using (var path = Theme.Round(R, R.Height / 2)) {
            using (var b = new SolidBrush(on ? Theme.A(Theme.Blue, 70) : Theme.Mix(Theme.Card, Theme.CardHi, Hover))) g.FillPath(b, path);
            using (var pen = new Pen(on ? Theme.A(Theme.Cyan, 170) : Theme.Mix(Theme.Line, Theme.Blue, Hover), 1f)) g.DrawPath(pen, path);
        }
        Theme.Text_(g, Text, Theme.Label, on ? Color.White : Theme.Mix(Theme.Dim, Theme.Text, Hover), R, StringAlignment.Center, StringAlignment.Center);
    }
}

// (Mako 4.1) the video memory the game's textures may take (RX_VK_VRAM_MB in hookshot_env.txt): Auto (the game's own
// choice) or a cap in steps of 512 MB, the recommended one for this card marked on the track
class VramSlider : Widget {
    public int MinMB = 1024, MaxMB = 8192, StepMB = 512, ValueMB, RecMB, CardMB;   // (ValueMB 0: Auto)
    public Action<VramSlider> Changed;
    bool dragging;
    public override string Help {
        get {
            return "The most video memory the game's textures may take. Lower it if the game stutters, freezes or the driver crashes after a while of play; " +
                   "higher keeps more textures loaded. Auto lets the game choose." + (RecMB > 0 ? " Recommended for this card: " + Gb(RecMB) + "." : "");
        }
    }
    public RectangleF Track { get { return new RectangleF(R.X + 250, R.Y + 30, R.Width - 250 - 120, 4); } }
    public RectangleF AutoChip { get { return new RectangleF(R.Right - 104, R.Y + 16, 88, 30); } }
    public RectangleF RecChip { get { return new RectangleF(R.X + 16, R.Y + 34, 0, 0); } }
    public static string Gb(int mb) { return (mb / 1024.0).ToString(mb % 1024 == 0 ? "0" : "0.0", System.Globalization.CultureInfo.InvariantCulture) + " GB"; }
    float XOf(int mb) { var t = Track; return t.X + t.Width * (mb - MinMB) / (float)Math.Max(1, MaxMB - MinMB); }
    int MbAt(float x) {
        var t = Track;
        float f = Math.Max(0, Math.Min(1, (x - t.X) / Math.Max(1, t.Width)));
        int mb = MinMB + (int)Math.Round(f * (MaxMB - MinMB) / StepMB) * StepMB;
        return Math.Max(MinMB, Math.Min(MaxMB, mb));
    }
    public override void Press(PointF p, LauncherForm ui) {
        if (AutoChip.Contains(p)) return;
        var t = Track;
        if (p.X >= t.X - 12 && p.X <= t.Right + 12) { dragging = true; ValueMB = MbAt(p.X); }
    }
    public override void DragTo(PointF p, LauncherForm ui) { if (dragging) ValueMB = MbAt(p.X); }
    public override void Release(LauncherForm ui) { if (dragging) { dragging = false; if (Changed != null) Changed(this); } }
    public override void Down(PointF p, LauncherForm ui) {
        if (AutoChip.Contains(p)) { ValueMB = 0; if (Changed != null) Changed(this); }
    }
    public override void Paint(Graphics g, LauncherForm ui) {
        float h = Hover;
        using (var path = Theme.Round(R, 12)) {
            using (var br = new SolidBrush(Theme.Mix(Theme.Card, Theme.CardHi, h))) g.FillPath(br, path);
            using (var pen = new Pen(Theme.Mix(Theme.Line, Theme.A(Theme.Blue, 200), h), 1f)) g.DrawPath(pen, path);
        }
        using (var b = new SolidBrush(Theme.A(Theme.Cyan, (int)(40 + 180 * h))))
            using (var p = Theme.Round(new RectangleF(R.X + 1, R.Y + 14, 3, R.Height - 28), 1.5f)) g.FillPath(b, p);
        Theme.Text_(g, "VIDEO MEMORY FOR TEXTURES", Theme.Label, Theme.Dim, new RectangleF(R.X + 16, R.Y + 9, 230, 18), StringAlignment.Near, StringAlignment.Near);
        Theme.Text_(g, ValueMB > 0 ? "At most " + Gb(ValueMB) : "Auto", Theme.Value, Theme.Text, new RectangleF(R.X + 16, R.Y + 27, 230, 24), StringAlignment.Near, StringAlignment.Near);
        var t = Track;
        using (var p = Theme.Round(t, 2)) using (var b = new SolidBrush(Color.FromArgb(48, 66, 41))) g.FillPath(b, p);
        if (RecMB > 0) {   // (the recommended size: a tick and its label under the track)
            float rx = XOf(RecMB);
            using (var b = new SolidBrush(Theme.Green)) g.FillRectangle(b, rx - 1, t.Y - 7, 2, 18);
            Theme.Text_(g, "recommended " + Gb(RecMB), Theme.Small, Theme.Green, new RectangleF(rx - 80, t.Y + 12, 160, 18), StringAlignment.Center, StringAlignment.Near);
        }
        Theme.Text_(g, Gb(MinMB), Theme.Small, Theme.Faint, new RectangleF(t.X - 30, t.Y - 26, 60, 16), StringAlignment.Center, StringAlignment.Near);
        Theme.Text_(g, Gb(MaxMB), Theme.Small, Theme.Faint, new RectangleF(t.Right - 30, t.Y - 26, 60, 16), StringAlignment.Center, StringAlignment.Near);
        if (ValueMB > 0) {
            float vx = XOf(ValueMB);
            using (var p = Theme.Round(new RectangleF(t.X, t.Y, vx - t.X, t.Height), 2))
                using (var b = new LinearGradientBrush(new RectangleF(t.X, t.Y, Math.Max(1, vx - t.X), 4), Theme.Blue, Theme.Cyan, 0f)) g.FillPath(b, p);
            using (var b = new SolidBrush(Theme.A(Color.Black, 70))) g.FillEllipse(b, vx - 9, t.Y - 7, 18, 18);
            using (var b = new SolidBrush(Color.White)) g.FillEllipse(b, vx - 9, t.Y - 8, 18, 18);
        }
        bool auto = ValueMB == 0, over = ui.MouseIn(AutoChip);
        using (var p = Theme.Round(AutoChip, 15)) {
            using (var b = new SolidBrush(auto ? Theme.A(Theme.Blue, 70) : over ? Theme.CardHi : Theme.Card)) g.FillPath(b, p);
            using (var pen = new Pen(auto ? Theme.A(Theme.Cyan, 170) : Theme.Line, 1f)) g.DrawPath(pen, p);
        }
        Theme.Text_(g, "Auto", Theme.Label, auto ? Color.White : Theme.Dim, AutoChip, StringAlignment.Center, StringAlignment.Center);
    }
}

class TitleBtn : Widget {
    public bool Close; public Action Click;
    public override void Down(PointF p, LauncherForm ui) { if (Click != null) Click(); }
    public override void Paint(Graphics g, LauncherForm ui) {
        if (Hover > 0.01f)
            using (var b = new SolidBrush(Theme.A(Close ? Color.FromArgb(232, 17, 35) : Color.White, (int)((Close ? 230 : 22) * Hover)))) g.FillRectangle(b, R);
        float cx = R.X + R.Width / 2, cy = R.Y + R.Height / 2;
        using (var pen = new Pen(Theme.Mix(Theme.Dim, Color.White, Hover), 1.3f)) {
            if (Close) { g.DrawLine(pen, cx - 5, cy - 5, cx + 5, cy + 5); g.DrawLine(pen, cx - 5, cy + 5, cx + 5, cy - 5); }
            else g.DrawLine(pen, cx - 5, cy, cx + 5, cy);
        }
    }
}

// (the drop-down list in the theme)
class DarkMenu : ToolStripProfessionalRenderer {
    protected override void OnRenderToolStripBackground(ToolStripRenderEventArgs e) {
        using (var b = new SolidBrush(Color.FromArgb(28, 43, 22))) e.Graphics.FillRectangle(b, e.AffectedBounds);
    }
    protected override void OnRenderToolStripBorder(ToolStripRenderEventArgs e) {
        using (var p = new Pen(Theme.Line)) e.Graphics.DrawRectangle(p, 0, 0, e.AffectedBounds.Width - 1, e.AffectedBounds.Height - 1);
    }
    protected override void OnRenderImageMargin(ToolStripRenderEventArgs e) { }
    protected override void OnRenderMenuItemBackground(ToolStripItemRenderEventArgs e) {
        var r = new Rectangle(3, 1, e.Item.Width - 6, e.Item.Height - 2);
        if (e.Item.Selected)
            using (var p = Theme.Round(r, 6)) using (var b = new SolidBrush(Theme.A(Theme.Blue, 150))) { e.Graphics.SmoothingMode = SmoothingMode.AntiAlias; e.Graphics.FillPath(b, p); }
    }
    protected override void OnRenderItemText(ToolStripItemTextRenderEventArgs e) {
        e.TextColor = e.Item.Selected ? Color.White : (((ToolStripMenuItem)e.Item).Checked ? Theme.Cyan : Theme.Text);
        base.OnRenderItemText(e);
    }
    protected override void OnRenderItemCheck(ToolStripItemImageRenderEventArgs e) {
        var g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias;
        float cx = e.ImageRectangle.X + e.ImageRectangle.Width / 2f, cy = e.ImageRectangle.Y + e.ImageRectangle.Height / 2f;
        using (var b = new SolidBrush(Theme.Cyan)) g.FillEllipse(b, cx - 3.5f, cy - 3.5f, 7, 7);
    }
}

// (Willow Woods, asked 2026-11-27: the Tracker "viewable while playing. Something like a pop out window") The Tracker in a
// window of its own, a program of its own (this exe with "--tracker <game folder>": it stays when the launcher closes as
// the game starts, and the game's Tracker tab can start it too), left open beside the game or on a second screen. It
// works nothing out: it shows the seed's files (mods\rando-seed\checks.txt, entrances.txt, boss_doors.txt,
// rando_hints.txt) and what the game writes while it runs: rando\tracker_live.txt (the menu's own Tracker's word on every
// check, the checks in logic nearest first, the dungeons' keys and items, what each check gave or still lacks:
// gpu/vk/vk_menu.cpp tracker_live_write), rando\doors_seen.txt, boss_rooms_seen.txt and hints_heard.txt. Read again a
// second after any of them changes. A live file of another seed is not taken: the window says to start the game.
// Wide (the owner, 2026-11-27: "more detailed", on a second screen most of the time), it is three panes: on the left what to
// look at (In logic now, Dungeon items, Doors and bosses, Hints heard, then the areas), in the middle that, and on the right
// the map the game's Tracker uses ("i want the right most side to show the map the tracker uses. clicking the check in
// the middle pane should highlight where it is on the map"): an area's checks as dots over the game's own map picture,
// the one clicked ringed, Link where he stands; the area open, else the one Link is in (no overview of Hyrule: taken out
// at the owner's word the same day). The pictures are the game folder's (maps\index.txt,
// made at a build); the game decodes them for this window once it asks (maps\view\wanted.txt: gpu/vk/vk_map_pictures.cpp
// map_export_wanted writes <name>.raw there, and the window makes a .png of each). Link's place: rando\tracker_link.txt.
// Narrow, one list and a box that chooses which, no map.
class TrackerForm : Form {
    class Check { public string Area, Kind, Ages, Gives, Folder, Note = ""; public char State = '?'; public int Index; public float X, Y, Z; }
    class Canvas : Panel { public Canvas() { DoubleBuffered = true; ResizeRedraw = true; } }
    // (a picture of maps\index.txt: "<folder>|<ages>|<floor>|<name>|<camera x>|<camera z>|<height>|<width px>|<height px>"; where it lies
    //  in the world as gpu/vk/vk_map_pictures.cpp map_row_rect has it: its middle the camera's, its width the height in metres)
    class Picture {
        public string Folder, Ages, Floor, Name; public float X0, Z0, X1, Z1;
    }
    // (the left pane's own rows, before the areas: what a click on one opens. "" In logic now)
    const string OpenDungeons = "*dungeons", OpenDoors = "*doors", OpenHints = "*hints";
    class Row {
        public string Left = "", Right = "", Below = ""; public Color Ink = Theme.Text, RightInk = Theme.Dim, BelowInk = Theme.Amber;
        public bool Head, Wrap, Lit; public char Mark = ' '; public string Open;   // (Open: an area a click opens, "" back: the areas, or In logic now)
        public int Pick = -1;   // (a check's row: its place in the seed's checks; a click rings it on the map)
        // (Below: a second line under the row, whole and wrapped: what a check lacks, a dungeon's items)
    }
    // (the dungeons among the areas, as the menu's map has them: gpu/vk/vk_menu.cpp kWorldMap; tests/test_tracker_window.py)
    public static readonly string[] Dungeons = {
        "Inside the Deku Tree", "Forest Temple", "Dodongo's Cavern", "Fire Temple", "Inside Jabu-Jabu's Belly", "Ice Cavern", "Water Temple",
        "Bottom of the Well", "Shadow Temple", "Spirit Temple", "Gerudo Training Ground", "Inside Ganon's Castle" };
    public static readonly string[] Views = { "In logic now", "Areas", "Doors and bosses", "Dungeon items", "Hints heard" };
    const int MostChecks = 1024;   // (the menu keeps as many: kTrackerChecks)
    const int WideFrom = 860;      // (the window's width from which it is three lists)
    public const string Title = "Willow Woods Tracker";
    /// The other Tracker windows open (programs of this exe's name whose window has the Tracker's title): each one's window
    public static void Others(Action<IntPtr> each) {
        try {
            int me = Process.GetCurrentProcess().Id;
            foreach (var other in Process.GetProcessesByName(Process.GetCurrentProcess().ProcessName))
                if (other.Id != me && other.MainWindowHandle != IntPtr.Zero && other.MainWindowTitle == Title) each(other.MainWindowHandle);
        } catch { }
    }
    /// The Tracker's window shut, and waited for: before this exe is replaced (an update, the builder), which an open one keeps from being written
    public static void CloseOthers() {
        try {
            int me = Process.GetCurrentProcess().Id;
            foreach (var other in Process.GetProcessesByName(Process.GetCurrentProcess().ProcessName))
                if (other.Id != me && other.MainWindowTitle == Title) { other.CloseMainWindow(); other.WaitForExit(3000); }
        } catch { }
    }
    readonly string dir;
    readonly Label top = new Label();
    readonly ComboBox view = new ComboBox();
    readonly CheckBox onTop = new CheckBox();
    readonly ListBox list = new ListBox(), areas = new ListBox();   // (the checks, or another view; wide: what to look at, left of them)
    readonly Canvas map = new Canvas();   // (wide: the map, right of them)
    readonly List<Picture> pictures = new List<Picture>();
    readonly Dictionary<string, Bitmap> loaded = new Dictionary<string, Bitmap>();   // (the map's pictures read, by name: null one not there yet)
    readonly Dictionary<string, Dictionary<int, string>> floorOf = new Dictionary<string, Dictionary<int, string>>();   // (a dungeon's checks' floors, by its folder)
    readonly List<KeyValuePair<RectangleF, int>> dots = new List<KeyValuePair<RectangleF, int>>();   // (the map as drawn: a check's dot, for a click)
    int picked = -1, converting;   // (the check clicked: its place in the seed's checks)
    float linkX, linkZ, linkY; int linkAge = -1; bool linkKnown; string linkSeen = "";
    readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
    readonly List<Check> checks = new List<Check>();
    readonly List<int> near = new List<int>();
    readonly List<string[]> dungeons = new List<string[]>(), doors = new List<string[]>(), bosses = new List<string[]>();
    readonly List<string> hints = new List<string>();
    readonly Dictionary<ListBox, string> shown = new Dictionary<ListBox, string>();   // (what each list last showed: another thing starts at its top)
    int hintsAll;
    string here = "", openArea, signature = "";
    bool live, running, narrowOnly, filling;

    bool Wide { get { return !narrowOnly && ClientSize.Width >= WideFrom; } }

    public TrackerForm(string dir) {
        this.dir = dir;
        Text = Title;
        FormBorderStyle = FormBorderStyle.Sizable; ShowInTaskbar = true; StartPosition = FormStartPosition.Manual;
        BackColor = Theme.Bg1; ForeColor = Theme.Text; Font = new Font("Segoe UI", 10f);
        try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
        MinimumSize = new Size(300, 260);
        var screen = Screen.PrimaryScreen.WorkingArea;
        Size = new Size(Math.Min(1180, screen.Width - 80), Math.Min(760, screen.Height - 80));
        Location = new Point(screen.Left + 40, screen.Top + 40);
        top.ForeColor = Theme.Text; top.BackColor = Theme.Bg1;
        view.DropDownStyle = ComboBoxStyle.DropDownList; view.FlatStyle = FlatStyle.Flat; view.BackColor = Theme.Card; view.ForeColor = Theme.Text;
        view.Items.AddRange(Views); view.SelectedIndex = 0;
        onTop.Text = "Stay on top"; onTop.Checked = true; onTop.ForeColor = Theme.Dim; onTop.BackColor = Theme.Bg1;
        Controls.Add(top); Controls.Add(view); Controls.Add(onTop);
        map.BackColor = Theme.Card;
        map.Paint += DrawMap;
        map.MouseClick += MapClick;
        Controls.Add(map);
        foreach (var l in new[] { list, areas }) {
            l.DrawMode = DrawMode.OwnerDrawVariable; l.IntegralHeight = false; l.BorderStyle = BorderStyle.None;
            l.BackColor = Theme.Card; l.ForeColor = Theme.Text; l.Font = Font;
            l.MeasureItem += Measure;
            l.DrawItem += Draw;
            Controls.Add(l);
        }
        Place(false);
        TopMost = onTop.Checked;
        onTop.CheckedChanged += (o, e) => { TopMost = onTop.Checked; };
        view.SelectedIndexChanged += (o, e) => { if (!filling) { openArea = null; Fill(); } };
        EventHandler open = (o, e) => {
            var row = ((ListBox)o).SelectedItem as Row;
            if (row == null) return;
            if (row.Pick >= 0) { picked = row.Pick == picked ? -1 : row.Pick; Fill(); return; }   // (a check: ringed on the map; again, not)
            if (row.Open == null) return;
            openArea = row.Open.Length > 0 ? row.Open : null;
            picked = -1;
            Fill();
        };
        ReadPictures();
        list.Click += open;
        areas.Click += open;
        Resize += (o, e) => { Arrange(); Fill(); };   // (the wrapped lines measured again)
        FormClosing += (o, e) => { if (Visible) Place(true); };   // (a window never shown, a test's: nothing kept)
        timer.Interval = 1000;
        timer.Tick += (o, e) => Look();
        timer.Start();
        Arrange();
        Look();
    }

    // (where each thing is: wide, three lists side by side under the top's words; narrow, one under the box that chooses)
    void Arrange() {
        int w = ClientSize.Width, h = ClientSize.Height;
        bool wide = Wide;
        top.SetBounds(10, 8, Math.Max(100, w - (wide ? 150 : 20)), 40);
        view.Visible = !wide; areas.Visible = wide; map.Visible = wide;
        if (wide) {
            onTop.SetBounds(w - 130, 14, 120, 22);
            int y = 54, gap = 8, lw = Math.Min(330, (w - 20 - 2 * gap) * 27 / 100), mw = Math.Min(440, (w - 20 - 2 * gap) * 33 / 100), rw = w - 20 - 2 * gap - lw - mw;
            areas.SetBounds(10, y, lw, h - y - 10);
            list.SetBounds(10 + lw + gap, y, mw, h - y - 10);
            map.SetBounds(10 + lw + gap + mw + gap, y, rw, h - y - 10);
        } else {
            view.SetBounds(10, 52, Math.Min(200, w - 140), 26);
            onTop.SetBounds(view.Right + 12, 54, 120, 22);
            list.SetBounds(10, 86, w - 20, h - 96);
        }
    }

    // (where the window was and whether it stayed on top: rando\tracker_window.txt, "<x> <y> <w> <h> <1 on top>")
    void Place(bool write) {
        string path = Path.Combine(dir, "rando", "tracker_window.txt");
        try {
            if (write) {
                var b = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
                File.WriteAllText(path, b.X + " " + b.Y + " " + b.Width + " " + b.Height + " " + (onTop.Checked ? 1 : 0) + "\n");
                return;
            }
            var p = File.ReadAllText(path).Split(new[] { ' ', '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
            if (p.Length < 5) return;
            var r = new Rectangle(int.Parse(p[0]), int.Parse(p[1]), int.Parse(p[2]), int.Parse(p[3]));
            foreach (var s in Screen.AllScreens)   // (only where a screen still is)
                if (s.WorkingArea.IntersectsWith(r)) { Bounds = r; break; }
            onTop.Checked = p[4] == "1";
        } catch { }
    }

    public static string[] ReadLines(string path) {
        try {
            using (var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
            using (var r = new StreamReader(fs, Encoding.UTF8)) {
                var all = new List<string>();
                string line;
                while ((line = r.ReadLine()) != null) all.Add(line);
                return all.ToArray();
            }
        } catch { return new string[0]; }
    }
    string Seed(string name) { return Path.Combine(dir, "mods", "rando-seed", name); }
    string Rando(string name) { return Path.Combine(dir, "rando", name); }

    // (anything changed since the last look: the files' times, and whether the game runs)
    void Look() {
        var s = new StringBuilder();
        foreach (var path in new[] { Seed("checks.txt"), Seed("rando_stamp.txt"), Seed("entrances.txt"), Seed("boss_doors.txt"), Seed("rando_hints.txt"),
                                     Rando("tracker_live.txt"), Rando("doors_seen.txt"), Rando("boss_rooms_seen.txt"), Rando("hints_heard.txt") }) {
            try { s.Append(File.Exists(path) ? File.GetLastWriteTimeUtc(path).Ticks : 0).Append(' '); } catch { s.Append("? "); }
        }
        bool now = LauncherForm.GameRunning();
        s.Append(now);
        LookLink();
        Convert();
        if (s.ToString() == signature) return;
        signature = s.ToString(); running = now;
        Read();
        Fill();
    }

    // (where Link is: rando\tracker_link.txt, "<x> <z> <y> <age>", read when it changed; the map alone drawn again)
    void LookLink() {
        string path = Rando("tracker_link.txt"), seen;
        try { seen = File.Exists(path) ? File.GetLastWriteTimeUtc(path).Ticks.ToString() : ""; } catch { return; }
        if (seen == linkSeen) return;
        linkSeen = seen; linkKnown = false;
        var lines = ReadLines(path);
        var p = lines.Length > 0 ? lines[0].Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries) : new string[0];
        var inv = System.Globalization.CultureInfo.InvariantCulture;
        if (p.Length >= 4 && float.TryParse(p[0], System.Globalization.NumberStyles.Float, inv, out linkX) && float.TryParse(p[1], System.Globalization.NumberStyles.Float, inv, out linkZ)
            && float.TryParse(p[2], System.Globalization.NumberStyles.Float, inv, out linkY) && int.TryParse(p[3], out linkAge)) linkKnown = true;
        map.Invalidate();
    }
    static float Num(string s) { float v; float.TryParse(s, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out v); return v; }
    string Maps(string name) { return Path.Combine(dir, "maps", name); }
    // (the pictures there are, and the game asked to decode them for this window: maps\view\wanted.txt)
    void ReadPictures() {
        foreach (var line in ReadLines(Maps("index.txt"))) {
            var f = line.Split('|');
            float height, w, h;
            if (line.StartsWith("#") || f.Length != 9 || (height = Num(f[6])) <= 0 || (w = Num(f[7])) <= 0 || (h = Num(f[8])) <= 0) continue;
            float halfW = height * 0.5f, halfH = height * 0.5f * h / w, x = Num(f[4]), z = Num(f[5]);
            pictures.Add(new Picture { Folder = f[0], Ages = f[1], Floor = f[2], Name = f[3], X0 = x - halfW, Z0 = z - halfH, X1 = x + halfW, Z1 = z + halfH });
        }
        if (pictures.Count == 0) return;
        try {
            Directory.CreateDirectory(Maps("view"));
            if (!File.Exists(Maps("view\\wanted.txt"))) File.WriteAllText(Maps("view\\wanted.txt"), "The Tracker's window asked the game for its map pictures: the game writes them here as it runs.\n");
        } catch { }
    }
    /// A picture the game decoded (maps\view\<name>.raw: "HWRV", width, height, RGBA) made a .png beside it and taken away: whether it was
    public static bool RawToPng(string rawPath) {
        try {
            byte[] all = File.ReadAllBytes(rawPath);
            if (all.Length < 12 || all[0] != 'H' || all[1] != 'W' || all[2] != 'R' || all[3] != 'V') return false;
            int w = BitConverter.ToInt32(all, 4), h = BitConverter.ToInt32(all, 8);
            if (w <= 0 || h <= 0 || w > 8192 || h > 8192 || all.Length != 12 + (long)w * h * 4) return false;
            for (int i = 12; i < all.Length; i += 4) { byte r = all[i]; all[i] = all[i + 2]; all[i + 2] = r; }   // (RGBA to the bitmap's BGRA)
            string png = Path.ChangeExtension(rawPath, ".png");
            using (var bmp = new Bitmap(w, h, System.Drawing.Imaging.PixelFormat.Format32bppArgb)) {
                var bits = bmp.LockBits(new Rectangle(0, 0, w, h), System.Drawing.Imaging.ImageLockMode.WriteOnly, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
                for (int y = 0; y < h; y++) Marshal.Copy(all, 12 + y * w * 4, new IntPtr(bits.Scan0.ToInt64() + (long)y * bits.Stride), w * 4);
                bmp.UnlockBits(bits);
                bmp.Save(png + ".new", System.Drawing.Imaging.ImageFormat.Png);
            }
            if (File.Exists(png)) File.Delete(png);
            File.Move(png + ".new", png);
            File.Delete(rawPath);
            return true;
        } catch { return false; }
    }
    // (the pictures the game has handed over since the last look, made .png on a thread of the pool; the map drawn again after)
    void Convert() {
        if (pictures.Count == 0 || Interlocked.CompareExchange(ref converting, 1, 0) != 0) return;
        string[] raws;
        try { raws = Directory.GetFiles(Maps("view"), "*.raw"); } catch { raws = new string[0]; }
        if (raws.Length == 0) { converting = 0; return; }
        ThreadPool.QueueUserWorkItem(_ => {
            foreach (var raw in raws) RawToPng(raw);
            converting = 0;
            try { BeginInvoke((Action)(() => { loaded.Clear(); floorOf.Clear(); map.Invalidate(); })); } catch { }
        });
    }
    // (a picture by its name: read once, null while the game has not handed it over)
    Bitmap Loaded(string name) {
        Bitmap bmp;
        if (loaded.TryGetValue(name, out bmp)) return bmp;
        if (loaded.Count > 24) { foreach (var old in loaded.Values) if (old != null) old.Dispose(); loaded.Clear(); floorOf.Clear(); }
        try {
            string path = Maps("view\\" + name + ".png");
            if (File.Exists(path)) using (var ms = new MemoryStream(File.ReadAllBytes(path))) using (var read = new Bitmap(ms)) bmp = new Bitmap(read);
        } catch { bmp = null; }
        loaded[name] = bmp;
        return bmp;
    }

    /// The seed's stamp as the menu reads it: the first line, its first 511 characters
    public static string Stamp(string[] lines) {
        string stamp = lines.Length > 0 ? lines[0] : "";
        return stamp.Length > 511 ? stamp.Substring(0, 511) : stamp;
    }
    /// The seed's checks as the menu counts them (gpu/vk/vk_menu.cpp tracker_load): a line with an area, a kind, a folder,
    /// ages and a place of three numbers, MostChecks at most
    public static List<string[]> CheckLines(string[] lines) {
        var all = new List<string[]>();
        foreach (var line in lines) {
            if (all.Count >= MostChecks) break;
            if (line.StartsWith("#")) continue;
            var f = line.Split('|');
            if (f.Length < 5 || f[4].Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries).Length != 3) continue;
            all.Add(f);
        }
        return all;
    }
    /// The keys of a "seed <stamp>" record that is this seed's (the doors found, the boss rooms, the stones heard)
    public static HashSet<string> Record(string[] lines, string stamp) {
        var seen = new HashSet<string>();
        if (lines.Length == 0 || stamp.Length == 0 || !lines[0].StartsWith("seed ") || !lines[0].Substring(5).StartsWith(stamp)) return seen;
        for (int i = 1; i < lines.Length; i++) seen.Add(lines[i].Trim());
        return seen;
    }
    /// What an item's name in the game's files reads as, where the game has not said its name (a live file before the
    /// names were in it): without its first word, a space before each capital
    public static string ItemName(string actor) {
        int at = actor.IndexOf('_');
        string rest = at >= 0 ? actor.Substring(at + 1) : actor;
        var words = new StringBuilder();
        for (int i = 0; i < rest.Length; i++) {
            char ch = rest[i];
            if (ch == '_') { words.Append(' '); continue; }
            if (char.IsUpper(ch) && words.Length > 0 && words[words.Length - 1] != ' ' && !char.IsUpper(rest[i - 1])) words.Append(' ');
            words.Append(ch);
        }
        return words.ToString();
    }

    void Read() {
        checks.Clear(); near.Clear(); dungeons.Clear(); doors.Clear(); bosses.Clear(); hints.Clear();
        here = ""; live = false; hintsAll = 0;
        string stamp = Stamp(ReadLines(Seed("rando_stamp.txt")));
        foreach (var f in CheckLines(ReadLines(Seed("checks.txt")))) {
            // (where it is on the map: its own place, or its grotto's hole's, the line's last field when it has one)
            var at = (f.Length > 9 && f[9].Trim().Split(' ').Length == 3 ? f[9].Trim() : f[4]).Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
            checks.Add(new Check { Area = f[0], Kind = f[1], Folder = f[2], Ages = f[3], Gives = f.Length > 7 && f[7] != "-" ? ItemName(f[7].Trim()) : "",
                                   Index = checks.Count, X = Num(at[0]), Y = Num(at[1]), Z = Num(at[2]) });
        }
        if (picked >= checks.Count) picked = -1;
        floorOf.Clear();
        var liveLines = ReadLines(Rando("tracker_live.txt"));
        string states = "";
        bool mine = false;
        var detail = new List<string>();
        foreach (var line in liveLines) {
            if (line.StartsWith("seed ")) mine = stamp.Length > 0 && line.Substring(5) == stamp;
            else if (line.StartsWith("here ")) here = line.Substring(5);
            else if (line.StartsWith("states ")) states = line.Substring(7);
            else if (line.StartsWith("near")) {
                foreach (var n in line.Substring(4).Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries)) {
                    int i;
                    if (int.TryParse(n, out i) && i >= 0 && i < checks.Count) near.Add(i);
                }
            } else if (line.StartsWith("dungeon ")) {
                var f = line.Substring(8).Split('|');
                if (f.Length == 6) dungeons.Add(f);
            } else if (line.StartsWith("gave ") || line.StartsWith("note ")) detail.Add(line);
        }
        live = mine && states.Length == checks.Count && checks.Count > 0;
        if (live) {
            for (int i = 0; i < checks.Count; i++) checks[i].State = states[i];
            foreach (var line in detail) {   // ("gave <i>|<the item's name>", "note <i>|<what the check lacks or waits for>")
                int bar = line.IndexOf('|'), i;
                if (bar < 6 || !int.TryParse(line.Substring(5, bar - 5), out i) || i < 0 || i >= checks.Count) continue;
                if (line[0] == 'g') checks[i].Gives = line.Substring(bar + 1); else checks[i].Note = line.Substring(bar + 1);
            }
        } else { near.Clear(); dungeons.Clear(); here = ""; }
        // (the doors and boss rooms: "<key>|<...>|<from>|<to>", found when the game's record of this seed has the key)
        var doorsSeen = Record(ReadLines(Rando("doors_seen.txt")), stamp);
        foreach (var line in ReadLines(Seed("entrances.txt"))) {
            var f = line.Split('|');
            if (f.Length == 4) doors.Add(new[] { f[2], f[3], doorsSeen.Contains(f[0]) ? "1" : "0" });
        }
        var bossSeen = Record(ReadLines(Rando("boss_rooms_seen.txt")), stamp);
        foreach (var line in ReadLines(Seed("boss_doors.txt"))) {
            var f = line.Split('|');
            if (f.Length == 4) bosses.Add(new[] { f[2], f[3], bossSeen.Contains(f[0]) ? "1" : "0" });
        }
        // (the hints: "<stone>|<folder>|<x y z>|<what it says>", heard when the game's record has the stone; each line once)
        var heard = Record(ReadLines(Rando("hints_heard.txt")), stamp);
        var said = new HashSet<string>();
        foreach (var line in ReadLines(Seed("rando_hints.txt"))) {
            var f = line.Split(new[] { '|' }, 4);
            if (line.StartsWith("#") || f.Length < 4) continue;
            hintsAll++;
            if (heard.Contains(f[0]) && said.Add(f[3])) hints.Add(f[3]);
        }
    }

    /// A view chosen, narrow (an area's checks: area), and what it lists then: "<the top's words>", then a line a row,
    /// "<mark>|<left>|<right>". which -1: the window wide, its three lists one after another, a line "--" between them
    public string Rows(int which, string area) {
        narrowOnly = which >= 0;
        if (which >= 0) view.SelectedIndex = which;
        else ClientSize = new Size(1100, 700);
        openArea = area;
        Arrange();
        Fill();
        var s = new StringBuilder(top.Text.Replace("\n", " / ") + "\n");
        foreach (var l in which >= 0 ? new[] { list } : new[] { areas, list }) {
            if (l == list && which < 0) s.Append("--\n");
            foreach (Row r in l.Items)
                s.Append(r.Head ? '#' : r.Mark).Append('|').Append(r.Left).Append('|').Append(r.Right).Append(r.Below.Length > 0 ? "|" + r.Below : "").Append("\n");
        }
        return s.ToString();
    }
    /// A check clicked (its place in the seed's checks, -1 none), and what the map shows then: "<the area, or Hyrule>|<the
    /// pictures drawn, in order>|<the check ringed>|<its floor>"
    public void Pick(int pick) { picked = pick >= 0 && pick < checks.Count ? pick : -1; Fill(); }
    public string MapWords(int pick) {
        picked = pick >= 0 && pick < checks.Count ? pick : -1;
        string area = MapArea();
        if (area == null) return "|||";
        string floor = picked >= 0 ? Floor(checks[picked]) : "";
        var names = new List<string>();
        foreach (var p in MapPictures(area, floor)) names.Add(p.Name);
        return area + "|" + string.Join(",", names.ToArray()) + "|" + (picked >= 0 ? checks[picked].Kind : "") + "|" + floor;
    }
    static string Count(int n, string one) { return n + " " + one + (n == 1 ? "" : "s"); }
    static Row Head(string text, string right = "") { return new Row { Left = text, Right = right, Head = true, Ink = Theme.Cyan }; }
    static Row Say(string text) { return new Row { Left = text, Ink = Theme.Dim, Wrap = true }; }

    void Fill() {
        int done = 0, junk = 0, inLogic = 0;
        foreach (var k in checks) { if (k.State == 'c') done++; else if (k.State == 'j') junk++; else if (k.State == 'i') inLogic++; }
        if (checks.Count == 0) top.Text = "No seed here yet: make one on the launcher's Randomizer page.";
        else if (!live) top.Text = Count(checks.Count, "check") + " in this seed.\nStart the game: the tracker fills in while it runs.";
        else top.Text = done + " of " + checks.Count + " collected" + (junk > 0 ? ", " + junk + " junk" : "") + ", " + inLogic + " in logic now\n" +
                        (here.Length > 0 ? "Link is in: " + here : "") + (running ? "" : (here.Length > 0 ? "   " : "") + "(game closed: as it was last)");
        filling = true;
        if (Wide) {   // (what to look at, that, and the map)
            Put(areas, "areas", AreaRows(true));
            Put(list, openArea ?? "", openArea == null ? NowRows() : openArea == OpenDungeons ? DungeonRows() : openArea == OpenDoors ? DoorRows()
                                      : openArea == OpenHints ? HintRows() : CheckRows(openArea, false));
            for (int i = 0; i < list.Items.Count; i++)   // (the check clicked on the map: brought into view)
                if (((Row)list.Items[i]).Lit && (i < list.TopIndex || i > list.TopIndex + Math.Max(1, list.ClientSize.Height / 24 - 2))) list.TopIndex = Math.Max(0, i - 3);
            map.Invalidate();
        } else {
            int which = view.SelectedIndex;
            Put(list, which + "|" + openArea, which == 0 ? NowRows() : which == 1 && openArea != null ? CheckRows(openArea, true) : which == 1 ? AreaRows(false)
                                              : which == 2 ? DoorRows() : which == 3 ? DungeonRows() : HintRows());
        }
        filling = false;
    }
    void Put(ListBox l, string what, List<Row> rows) {
        string was;
        int first = shown.TryGetValue(l, out was) && was == what ? l.TopIndex : 0;
        shown[l] = what;
        l.BeginUpdate();
        l.Items.Clear();
        foreach (var r in rows) l.Items.Add(r);
        if (first > 0 && first < l.Items.Count) l.TopIndex = first;
        l.EndUpdate();
    }
    // (every check in logic, the nearest first, under its area)
    List<Row> NowRows() {
        var rows = new List<Row>();
        int n = 0;
        foreach (int i in near) if (checks[i].State == 'i') n++;
        rows.Add(Head("In logic now", live ? Count(n, "check") + ", nearest first" : ""));
        if (!live) rows.Add(Say("Nothing known until the game runs."));
        else if (n == 0) rows.Add(Say("Nothing in logic right now."));
        string area = null;
        foreach (int i in near) {
            if (checks[i].State != 'i') continue;
            if (checks[i].Area != area) { area = checks[i].Area; rows.Add(Head(area, area == here ? "here" : "")); }
            rows.Add(CheckRow(checks[i]));
        }
        return rows;
    }
    // (an area's checks: the ones to get first, then the ones not in logic with what they lack, then the collected and what they gave)
    List<Row> CheckRows(string area, bool back) {
        var rows = new List<Row>();
        if (back) rows.Add(new Row { Left = "<  Back to the areas", Ink = Theme.Cyan, Open = "" });
        int all = 0, left = 0, can = 0;
        foreach (var k in checks) if (k.Area == area) { all++; if (k.State != 'c' && k.State != 'j') left++; if (k.State == 'i') can++; }
        rows.Add(Head(area, !live ? Count(all, "check") : left == 0 ? "all " + all + " collected" : left + " of " + all + " left, " + can + " in logic"));
        foreach (string order in live ? new[] { "i", "o?", "cj" } : new[] { "?iocj" })
            foreach (var k in checks) if (k.Area == area && order.IndexOf(k.State) >= 0) rows.Add(CheckRow(k));
        return rows;
    }
    // (the areas in the menu's groups: the overworld, the dungeons, the finished ones; wide: In logic now first, and the one open lit)
    List<Row> AreaRows(bool wide) {
        var rows = new List<Row>();
        if (wide) {
            int n = 0;
            foreach (var k in checks) if (k.State == 'i') n++;
            rows.Add(new Row { Left = "In logic now", Right = live ? Count(n, "check") : "", Open = "", Lit = openArea == null, Mark = live && n > 0 ? 'i' : ' ' });
            // (the other views, each a row of its own: the owner, 2026-11-27)
            int keys = 0, found = 0, seen = 0;
            foreach (var d in dungeons) { int k; if (int.TryParse(d[1], out k)) keys += k; for (int i = 3; i < 6; i++) if (d[i] == "1") found++; }
            foreach (var d in doors) if (d[2] == "1") seen++;
            foreach (var b in bosses) if (b[2] == "1") seen++;
            rows.Add(new Row { Left = "Dungeon items", Right = live ? Count(keys, "key") + ", " + Count(found, "item") : "", Open = OpenDungeons, Lit = openArea == OpenDungeons });
            rows.Add(new Row { Left = "Doors and bosses", Right = doors.Count + bosses.Count > 0 ? seen + " of " + (doors.Count + bosses.Count) + " found" : "not shuffled",
                               Open = OpenDoors, Lit = openArea == OpenDoors });
            rows.Add(new Row { Left = "Hints heard", Right = hints.Count + " of " + hintsAll, Open = OpenHints, Lit = openArea == OpenHints });
        }
        var names = new List<string>();
        foreach (var k in checks) if (!names.Contains(k.Area)) names.Add(k.Area);
        names.Sort(StringComparer.OrdinalIgnoreCase);
        var finished = new List<Row>();
        for (int group = 0; group < 2; group++) {
            bool any = false;
            foreach (var name in names) {
                if ((Array.IndexOf(Dungeons, name) >= 0) != (group == 1)) continue;
                int all = 0, left = 0, can = 0;
                foreach (var k in checks) if (k.Area == name) { all++; if (k.State != 'c' && k.State != 'j') left++; if (k.State == 'i') can++; }
                var row = new Row { Left = name, Open = name, Lit = wide && name == openArea };
                if (!live) row.Right = Count(all, "check");
                else if (left == 0) { row.Right = "all collected"; row.Ink = Theme.Faint; row.RightInk = Theme.Faint; }
                else { row.Right = left + " left" + (can > 0 ? ", " + can + (wide ? " now" : " in logic") : ""); row.Mark = can > 0 ? 'i' : 'o'; }   // (a narrow column: a short word)
                if (name == here && wide) row.Ink = Theme.Cyan;   // (a narrow column: no room for a word after the name; the top says where Link is)
                else if (name == here) row.Left = name + "  (here)";
                if (live && left == 0) { finished.Add(row); continue; }
                if (!any) { rows.Add(Head(group == 1 ? "Dungeons" : "Overworld")); any = true; }
                rows.Add(row);
            }
        }
        if (finished.Count > 0) { rows.Add(Head("Finished areas")); rows.AddRange(finished); }
        return rows;
    }
    // (the doors and boss rooms the seed shuffles, each filled in once found)
    List<Row> DoorRows() {
        var rows = new List<Row>();
        if (doors.Count == 0 && bosses.Count == 0) { rows.Add(Head("Doors and bosses")); rows.Add(Say("No doors or boss rooms are shuffled in this seed.")); }
        if (doors.Count > 0) rows.Add(Head("Door of", "leads to"));
        foreach (var d in doors) rows.Add(PairRow(d, "its own dungeon"));
        if (bosses.Count > 0) rows.Add(Head("Boss room of", "has the boss of"));
        foreach (var b in bosses) rows.Add(PairRow(b, "its own boss"));
        return rows;
    }
    // (each dungeon's keys in hand and its map, compass and Boss Key)
    List<Row> DungeonRows() {
        var rows = new List<Row>();
        rows.Add(Head("Dungeon items", "keys in hand"));
        if (dungeons.Count == 0) rows.Add(Say("Nothing known until the game runs."));
        foreach (var d in dungeons) {
            string keys = d[2] == "0" ? "no keys" : d[1] + " of " + d[2] + " keys";
            string[] names = { "map", "compass", "Boss Key" };
            var have = new StringBuilder();
            for (int k = 0; k < 3; k++) if (d[3 + k] != "-") have.Append(have.Length > 0 ? ", " : "").Append(names[k]).Append(d[3 + k] == "1" ? " yes" : " no");
            rows.Add(new Row { Left = d[0], Right = keys, RightInk = d[2] == "0" ? Theme.Faint : Theme.Text, Below = have.ToString(), BelowInk = Theme.Dim });
        }
        return rows;
    }
    // (the Gossip Stones' hints heard)
    List<Row> HintRows() {
        var rows = new List<Row>();
        rows.Add(Head(hints.Count + " of " + hintsAll + " hints heard"));
        foreach (var h in hints) rows.Add(new Row { Left = h, Wrap = true });
        return rows;
    }
    Row CheckRow(Check k) {
        string what = k.Kind + (k.Ages == "C" ? " (child)" : k.Ages == "A" ? " (adult)" : "");
        var row = new Row { Left = what, Mark = k.State, Pick = k.Index, Lit = k.Index == picked };
        if (k.State == 'c') { row.Ink = Theme.Faint; row.Right = k.Gives; }
        else if (k.State == 'j') { row.Ink = Theme.Faint; row.Right = "junk"; row.RightInk = Theme.Faint; }
        else if (k.State == 'o') { row.Ink = Theme.Dim; row.Below = k.Note; }
        return row;
    }
    static Row PairRow(string[] pair, string own) {
        bool seen = pair[2] == "1";
        return new Row { Left = pair[0], Right = !seen ? "?" : pair[0] == pair[1] ? own : pair[1],
                         RightInk = !seen ? Theme.Faint : pair[0] == pair[1] ? Theme.Dim : Theme.Amber };
    }

    // ---- the map ----
    /// The area the map shows: the check's clicked, else the one open, else the one Link is in (the owner, 2026-11-27: no
    /// overview of Hyrule there, "make the map for whatever area you in"); null: none known yet
    string MapArea() {
        if (picked >= 0 && picked < checks.Count) return checks[picked].Area;
        if (openArea != null && !openArea.StartsWith("*")) return openArea;
        return here.Length > 0 ? here : null;
    }
    /// The age whose pictures are drawn: the check's clicked when it is one age's, else Link's (the child's when not known)
    int MapAge() {
        if (picked >= 0 && picked < checks.Count && checks[picked].Ages == "A") return 1;
        if (picked >= 0 && picked < checks.Count && checks[picked].Ages == "C") return 0;
        return linkKnown && linkAge == 1 ? 1 : 0;
    }
    string FolderOf(string area) { foreach (var k in checks) if (k.Area == area) return k.Folder; return ""; }
    /// The pictures to draw for an area, in the index's order, as the menu picks them (gpu/vk/vk_map_pictures.cpp
    /// map_rows_pick): an outdoor map's of the age, any age's when it has none of that age; a dungeon's shape ("All") and,
    /// with a floor named, that floor's
    List<Picture> MapPictures(string area, string floor) {
        string folder = FolderOf(area);
        char want = MapAge() == 1 ? 'A' : 'C';
        bool ofAge = false;
        foreach (var p in pictures) if (p.Folder == folder && p.Floor.Length == 0 && p.Ages.IndexOf(want) >= 0) ofAge = true;
        var picks = new List<Picture>();
        foreach (var p in pictures) {
            if (p.Folder != folder) continue;
            if (p.Floor.Length == 0 ? (!ofAge || p.Ages.IndexOf(want) >= 0) : (p.Floor == "All" || (floor.Length > 0 && p.Floor == floor))) picks.Add(p);
        }
        return picks;
    }
    /// A dungeon check's floor: the floor whose picture is drawn on where the check is; where rooms lie over each other
    /// (several) or the place is on none, the floor nearest in height, a floor's height being the middle one of the checks
    /// that are on its picture alone (as the menu's: tracker_floors_assign). "" outdoors, or the pictures not here yet
    string Floor(Check k) {
        Dictionary<int, string> floors;
        if (!floorOf.TryGetValue(k.Folder, out floors)) {
            floors = new Dictionary<int, string>();
            var rows = new List<Picture>();
            foreach (var p in pictures) if (p.Folder == k.Folder && p.Floor.Length > 0 && p.Floor != "All") rows.Add(p);
            bool all = rows.Count > 0;
            foreach (var p in rows) if (Loaded(p.Name) == null) all = false;
            if (!all) return "";   // (not kept: asked again when the pictures are here)
            var on = new Dictionary<int, List<int>>();   // (a check: the floors drawn on at its place)
            var heights = new List<float>[rows.Count];
            for (int f = 0; f < rows.Count; f++) heights[f] = new List<float>();
            foreach (var c in checks) {
                if (c.Folder != k.Folder) continue;
                var at = new List<int>();
                for (int f = 0; f < rows.Count; f++) {
                    var bmp = Loaded(rows[f].Name); var p = rows[f];
                    int px = (int)((c.X - p.X0) / (p.X1 - p.X0) * bmp.Width), pz = (int)((c.Z - p.Z0) / (p.Z1 - p.Z0) * bmp.Height);
                    bool drawn = false;   // (the place and the pixels around it: a chest against a wall is on the wall's line)
                    for (int dz = -4; dz <= 4 && !drawn; dz += 4)
                        for (int dx = -4; dx <= 4 && !drawn; dx += 4)
                            drawn = px + dx >= 0 && px + dx < bmp.Width && pz + dz >= 0 && pz + dz < bmp.Height && bmp.GetPixel(px + dx, pz + dz).A > 32;
                    if (drawn) at.Add(f);
                }
                on[c.Index] = at;
                if (at.Count == 1) heights[at[0]].Add(c.Y);
            }
            var middle = new float?[rows.Count];
            for (int f = 0; f < rows.Count; f++) if (heights[f].Count > 0) { heights[f].Sort(); middle[f] = heights[f][heights[f].Count / 2]; }
            foreach (var c in checks) {
                if (c.Folder != k.Folder) continue;
                var at = on[c.Index];
                int best = at.Count == 1 ? at[0] : -1;
                if (best < 0) {
                    float nearest = float.MaxValue;
                    for (int f = 0; f < rows.Count; f++) {
                        if (middle[f] == null || (at.Count > 1 && !at.Contains(f))) continue;
                        float far = Math.Abs(middle[f].Value - c.Y);
                        if (far < nearest) { nearest = far; best = f; }
                    }
                }
                floors[c.Index] = best >= 0 ? rows[best].Floor : "";
            }
            floorOf[k.Folder] = floors;
        }
        string floor;
        return floors.TryGetValue(k.Index, out floor) ? floor : "";
    }
    static Color StateInk(char state) { return state == 'i' ? Theme.Green : state == 'o' || state == '?' ? Theme.Dim : Theme.Faint; }

    void DrawMap(object sender, PaintEventArgs e) {
        var g = e.Graphics;
        var r = map.ClientRectangle;
        g.Clear(Theme.Card);
        g.SmoothingMode = SmoothingMode.AntiAlias;
        dots.Clear();
        string area = MapArea();
        if (area == null) {   // (Link nowhere known: the game has not run with this seed)
            TextRenderer.DrawText(g, "The map of the area Link is in shows here while the game runs. Or choose an area on the left.", Font,
                                  new Rectangle(r.X + 12, r.Y + 10, r.Width - 24, 60), Theme.Dim, TextFormatFlags.Left | TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix);
            return;
        }
        var mine = new List<Check>();
        foreach (var k in checks) if (k.Area == area) mine.Add(k);
        if (mine.Count == 0) return;
        Check ring = picked >= 0 && picked < checks.Count ? checks[picked] : null;
        bool linkHere = linkKnown && here == area;
        // (a dungeon: the floor looked at, the check's clicked, else Link's by the check nearest him in height)
        string floor = "";
        if (Array.IndexOf(Dungeons, area) >= 0) {
            if (ring != null) floor = Floor(ring);
            else if (linkHere) { Check near = null; foreach (var k in mine) if (near == null || Math.Abs(k.Y - linkY) < Math.Abs(near.Y - linkY)) near = k; floor = Floor(near); }
        }
        // (what the map takes in: the area's checks, and Link when he is there; x to the right, z down: north up)
        float x0 = float.MaxValue, z0 = float.MaxValue, x1 = float.MinValue, z1 = float.MinValue;
        foreach (var k in mine) { x0 = Math.Min(x0, k.X); x1 = Math.Max(x1, k.X); z0 = Math.Min(z0, k.Z); z1 = Math.Max(z1, k.Z); }
        if (linkHere) { x0 = Math.Min(x0, linkX); x1 = Math.Max(x1, linkX); z0 = Math.Min(z0, linkZ); z1 = Math.Max(z1, linkZ); }
        float spanX = Math.Max(30, x1 - x0) * 1.2f, spanZ = Math.Max(30, z1 - z0) * 1.2f, midX = (x0 + x1) / 2, midZ = (z0 + z1) / 2;
        var box = new RectangleF(r.X + 8, r.Y + 34, r.Width - 16, r.Height - 34 - 72);
        float scale = Math.Min(box.Width / spanX, box.Height / spanZ);
        Func<float, float, PointF> at = (x, z) => new PointF(box.X + box.Width / 2 + (x - midX) * scale, box.Y + box.Height / 2 + (z - midZ) * scale);
        g.SetClip(box);
        g.InterpolationMode = InterpolationMode.HighQualityBilinear;
        bool any = false;
        foreach (var p in MapPictures(area, floor)) {
            var bmp = Loaded(p.Name);
            if (bmp == null) continue;
            any = true;
            PointF a = at(p.X0, p.Z0), b = at(p.X1, p.Z1);
            g.DrawImage(bmp, new RectangleF(a.X, a.Y, b.X - a.X, b.Y - a.Y));
        }
        // (the checks: the other floors' faint; the ones left over the ones collected)
        foreach (string pass in new[] { "cj", "o?", "i" })
            foreach (var k in mine) {
                if (pass.IndexOf(k.State) < 0) continue;
                PointF p = at(k.X, k.Z);
                bool other = floor.Length > 0 && Floor(k) != floor;
                var ink = Theme.A(StateInk(k.State), other ? 70 : 255);
                float size = k.State == 'i' ? 5 : 4;
                using (var br = new SolidBrush(ink)) using (var edge = new Pen(Theme.A(Color.Black, other ? 60 : 200), 1.5f)) {
                    if (k.State == 'i') { g.FillEllipse(br, p.X - size, p.Y - size, size * 2, size * 2); g.DrawEllipse(edge, p.X - size, p.Y - size, size * 2, size * 2); }
                    else using (var pen = new Pen(ink, 2f)) { g.DrawEllipse(edge, p.X - size - 1, p.Y - size - 1, size * 2 + 2, size * 2 + 2); g.DrawEllipse(pen, p.X - size, p.Y - size, size * 2, size * 2); }
                }
                dots.Add(new KeyValuePair<RectangleF, int>(new RectangleF(p.X - 9, p.Y - 9, 18, 18), k.Index));
            }
        if (linkHere) {   // (Link: a cyan mark)
            PointF p = at(linkX, linkZ);
            using (var br = new SolidBrush(Theme.Cyan)) using (var edge = new Pen(Color.Black, 2f)) {
                var tri = new[] { new PointF(p.X, p.Y - 8), new PointF(p.X + 7, p.Y + 6), new PointF(p.X - 7, p.Y + 6) };
                g.FillPolygon(br, tri); g.DrawPolygon(edge, tri);
            }
        }
        if (ring != null) {   // (the check clicked: ringed in gold, over all)
            PointF p = at(ring.X, ring.Z);
            using (var dark = new Pen(Color.Black, 6f)) g.DrawEllipse(dark, p.X - 13, p.Y - 13, 26, 26);
            using (var gold = new Pen(SaveCopiesForm.Gold, 3f)) g.DrawEllipse(gold, p.X - 13, p.Y - 13, 26, 26);
            using (var br = new SolidBrush(StateInk(ring.State))) g.FillEllipse(br, p.X - 5, p.Y - 5, 10, 10);
        }
        g.ResetClip();
        using (var bold = new Font(Font, FontStyle.Bold))
            TextRenderer.DrawText(g, area + (floor.Length > 0 ? "  " + floor : ""), bold, new Rectangle(r.X + 8, r.Y + 6, r.Width - 16, 24), Theme.Cyan,
                                  TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis);
        string under = ring != null ? ring.Kind + (ring.Ages == "C" ? " (child)" : ring.Ages == "A" ? " (adult)" : "") +
                                      (ring.State == 'i' ? ": in logic" : ring.State == 'c' ? ": collected" : ring.State == 'j' ? ": junk" : ring.Note.Length > 0 ? ": " + ring.Note : "")
                       : "Click a check in the list, or a dot here, to ring it." + (any || pictures.Count == 0 ? "" : " The map's picture comes once the game has run.");
        TextRenderer.DrawText(g, under, Font, new Rectangle(r.X + 8, r.Bottom - 68, r.Width - 16, 64), ring != null ? Theme.Text : Theme.Dim,
                              TextFormatFlags.Left | TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis);
    }
    // (a click on the map: a check's dot rings it and lights its row)
    // (a click on the map: a check's dot rings it and lights its row; an area's box of the overview opens it)
    void MapClick(object sender, MouseEventArgs e) {
        int best = -1; float nearest = float.MaxValue;
        foreach (var d in dots) {
            if (!d.Key.Contains(e.Location)) continue;
            float dx = d.Key.X + 9 - e.X, dy = d.Key.Y + 9 - e.Y, far = dx * dx + dy * dy;
            if (far < nearest) { nearest = far; best = d.Value; }
        }
        if (best < 0) return;
        picked = best;
        if (openArea == null || openArea.StartsWith("*") || openArea != checks[best].Area) openArea = checks[best].Area;
        Fill();
    }

    void Measure(object sender, MeasureItemEventArgs e) {
        var l = (ListBox)sender;
        var row = e.Index >= 0 && e.Index < l.Items.Count ? l.Items[e.Index] as Row : null;
        e.ItemHeight = row != null && row.Head ? 28 : 22;
        if (row != null && row.Wrap) {
            var size = TextRenderer.MeasureText(row.Left, l.Font, new Size(Math.Max(80, l.ClientSize.Width - 40), 0), TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix);
            e.ItemHeight = Math.Min(250, Math.Max(22, size.Height + 8));
        }
        if (row != null && row.Below.Length > 0) {
            var size = TextRenderer.MeasureText(row.Below, l.Font, new Size(Math.Max(80, l.ClientSize.Width - 44), 0), TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix);
            e.ItemHeight = Math.Min(250, 22 + size.Height + 4);
        }
    }
    void Draw(object sender, DrawItemEventArgs e) {
        var l = (ListBox)sender;
        if (e.Index < 0 || e.Index >= l.Items.Count) return;
        var row = (Row)l.Items[e.Index];
        var g = e.Graphics;
        var b = e.Bounds;
        bool chosen = row.Lit || ((e.State & DrawItemState.Selected) != 0 && row.Open != null);
        using (var back = new SolidBrush(chosen ? Theme.CardHi : Theme.Card)) g.FillRectangle(back, b);
        if (row.Lit) using (var bar = new SolidBrush(Theme.Cyan)) g.FillRectangle(bar, b.X, b.Y + 2, 3, b.Height - 4);
        if (row.Head) {
            using (var pen = new Pen(Theme.Line)) g.DrawLine(pen, b.X + 6, b.Bottom - 3, b.Right - 6, b.Bottom - 3);
            using (var bold = new Font(l.Font, FontStyle.Bold)) {
                TextRenderer.DrawText(g, row.Left, bold, new Rectangle(b.X + 6, b.Y + 4, b.Width - 12, b.Height - 8), row.Ink,
                                      TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis);
                if (row.Right.Length > 0)
                    TextRenderer.DrawText(g, row.Right, l.Font, new Rectangle(b.X + 6, b.Y + 4, b.Width - 14, b.Height - 8), Theme.Dim,
                                          TextFormatFlags.Right | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix);
            }
            return;
        }
        // (the mark, as the menu's: a dot in logic, a ring not, a tick collected, a cross junk)
        int mx = b.X + 14, my = b.Y + Math.Min(b.Height, 22) / 2;
        var smooth = g.SmoothingMode;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        if (row.Mark == 'i') using (var br = new SolidBrush(Theme.Green)) g.FillEllipse(br, mx - 5, my - 5, 10, 10);
        else if (row.Mark == 'o') using (var pen = new Pen(Theme.Dim, 1.6f)) g.DrawEllipse(pen, mx - 4, my - 4, 8, 8);
        else if (row.Mark == 'c') using (var pen = new Pen(Theme.Faint, 2f)) g.DrawLines(pen, new[] { new Point(mx - 5, my), new Point(mx - 1, my + 4), new Point(mx + 6, my - 5) });
        else if (row.Mark == 'j') using (var pen = new Pen(Theme.Faint, 1.8f)) { g.DrawLine(pen, mx - 4, my - 4, mx + 4, my + 4); g.DrawLine(pen, mx - 4, my + 4, mx + 4, my - 4); }
        else if (row.Mark == '?') using (var pen = new Pen(Theme.Faint, 1.6f)) g.DrawLine(pen, mx - 4, my, mx + 4, my);
        g.SmoothingMode = smooth;
        int left = b.X + 28, rightW = 0;
        int line = row.Below.Length > 0 ? 22 : b.Height;   // (the row's own line; what is below it under that)
        if (row.Below.Length > 0)
            TextRenderer.DrawText(g, row.Below, l.Font, new Rectangle(left, b.Y + 20, b.Width - 44, b.Height - 22), row.BelowInk,
                                  TextFormatFlags.Left | TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix);
        if (row.Right.Length > 0) {   // (the right's words: half the line at most)
            rightW = Math.Min(b.Width / 2, TextRenderer.MeasureText(row.Right, l.Font, new Size(0, 0), TextFormatFlags.NoPrefix).Width + 6);
            TextRenderer.DrawText(g, row.Right, l.Font, new Rectangle(b.Right - rightW - 8, b.Y, rightW, line), row.RightInk,
                                  TextFormatFlags.Right | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis);
        }
        var flags = row.Wrap ? TextFormatFlags.Left | TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix
                             : TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis;
        TextRenderer.DrawText(g, row.Left, l.Font, new Rectangle(left, b.Y + (row.Wrap ? 4 : 0), b.Width - 36 - rightW - (rightW > 0 ? 8 : 0), line - (row.Wrap ? 4 : 0)),
                              row.Ink, flags);
    }
}

class LauncherForm : Form {
    readonly string dir;
    readonly string optionsPath, envPath, langPath;
    readonly List<Widget> widgets = new List<Widget>();
    readonly Dictionary<string, Selector> settings = new Dictionary<string, Selector>();
    readonly Dictionary<string, Toggle> fixes = new Dictionary<string, Toggle>();
    readonly List<TabW> tabs = new List<TabW>();
    Selector langSel;
    Btn updateButton, playButton, fsrButton, benchButton;
    const bool UpdatesOn = true;   // (the Update button and the check at start; see where updateButton is made)
    // (Willow Woods: Master Quest and the Mods tab are Mako's and untested here: hidden, their code kept)
    internal const bool MasterQuestOn = false, ModsOn = false;
    const int SendLogsRow = 4;   // (FileRows' Send logs: Mako's report to its own Discord; left out, the owner's choice 2026-11-20)
    Bench bench; bool benchBusy;   // (Mako 4.0: Test my PC, its last result)
    string fsrLine = ""; Color fsrLineColor = Theme.Dim; bool fsrBusy;
    Image logo, mqLogo;
    Bitmap backdrop;
    readonly System.Windows.Forms.Timer timer;
    readonly Stopwatch clock = Stopwatch.StartNew();
    public float Time;
    public int PageNow;
    float tabX, tabW;        // (the underline under the current tab, eased)
    float pageFade = 1;      // (0..1 as a page appears)
    float helpFade; string helpShown = "";
    string busyLine;   // (said in the help line while Play waits: RunAtPlay)
    PointF mouse = new PointF(-1, -1);
    Widget pressed;
    bool loading, vramTooHigh;
    int randoSeed;          // (rando_seed: the randomizer seed's random part, 0 none yet)
    bool randoDropImport;   // (a randomizer setting was changed here: a rando_import line still in the file would undo it at the game's start)
    readonly Dictionary<string, Selector> cosmetics = new Dictionary<string, Selector>();   // (the Cosmetics page's selectors, by their line)
    readonly string cosmeticsPath;
    // (update card)
    Color updDot = Theme.Faint; string updTitle = "Checking for updates…", updLine = "";
    float updProgress = -1;  // (-1: none; else 0..1)
    string patchDll, patchTag; long patchSize;
    string rebuildTag, builderZip; long builderZipSize;   // (a release that needs the game built again)
    // (bubbles rising in the left panel)
    struct Bubble { public float X, Y, R, V, P; }
    readonly Bubble[] bubbles = new Bubble[26];
    readonly Random rnd = new Random(7);

    const int W = 1120, H = 680, LeftW = 400;

    // (key in hookshot_options.ini, label, choices shown, the value each choice writes, help)
    static readonly object[][] GraphicsRows = {
        new object[] { "quality_preset", "Quality preset", new[] { "Custom", "Minimum (4 GB)", "Low (6 GB)", "Balanced (8 GB)", "High (12 GB)", "Ultra (16 GB+)" }, new[] { 0, 1, 2, 3, 4, 5 },
            "Sets the settings below for your graphics card's memory. Changing one of them by hand makes it Custom." },
        new object[] { "output_res", "Output resolution", new[] { "1280 x 720", "1600 x 900", "1920 x 1080", "2048 x 1152 (the game's)", "2560 x 1440", "3840 x 2160 (4K)" }, new[] { 6, 5, 3, 0, 1, 2 },
            "The size the game draws its whole picture at, menus included, before it is fitted to your screen. Higher is sharper and heavier." },
        new object[] { "resolution", "3D resolution", new[] { "Auto", "100%", "75%", "67%", "50%" }, new[] { 0, 1, 2, 3, 4 },
            "How sharp the 3D is drawn, as a share of the output resolution. Auto lowers it when the graphics card is busy." },
        new object[] { "dlss", "Upscaler", new[] { "The game's own", "AMD FSR 3.1", "AMD FSR 4", "AMD FSR 4 Native AA" }, new[] { 0, 3, 4, 5 },
            "What brings the 3D up to the output resolution. FSR 3.1 works on any graphics card. FSR 4 is sharper: RX 9000 cards, and AMD's FSR 4 files in the game folder. Native AA keeps the full resolution and only smooths the edges." },
        new object[] { "upscaling", "Screen filter", new[] { "Off", "Catmull-Rom", "Lanczos" }, new[] { 0, 1, 2 },
            "The filter that fits the picture to your screen. Catmull-Rom is sharper, Lanczos sharper still." },
        new object[] { "sharpness", "Sharpness", new[] { "0%", "10%", "20%", "30%", "40%", "50%", "60%", "70%", "80%", "90%", "100%" }, new[] { 0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100 },
            "Sharpens the picture on its way to the screen. Too much shows halos around edges." },
        new object[] { "frame_generation", "Frame generation", new[] { "Off", "2x", "3x", "4x", "5x", "6x", "7x", "8x", "AMD Redstone 2x" }, new[] { 0, 2, 3, 4, 5, 6, 7, 8, 2 },
            "Shows extra in-between frames for smoother motion. AMD Redstone 2x: AMD's AI frame generation instead of Willow Woods's, for RX 9000 cards with AMD's files (More > AMD FSR) and FSR 4. Best with 12 GB+." },
        new object[] { "frame_rate_cap", "Frame rate cap", new[] { "30", "60 (the console's)", "90", "120", "144", "165", "240", "Uncapped" }, new[] { -1, 0, 1, 2, 3, 4, 5, 6 },
            "The most frames per second the game runs at. 30: steadier on a slow PC, at the game's normal speed. Above 60 needs a screen that shows them." },
        new object[] { "amd_anti-lag_2", "AMD Anti-Lag 2", new[] { "Off", "On" }, new[] { 0, 1 },
            "AMD graphics cards: less delay between your button and the screen. Has no effect while frame generation is on." },
        new object[] { "frame_pacing", "Frame pacing", new[] { "Off", "On" }, new[] { 0, 1 },
            "Spaces the frames evenly: steadier motion." },
        new object[] { "vsync", "VSync", new[] { "Off", "On" }, new[] { 0, 1 },
            "Waits for your screen before showing each frame: no tearing, at a little more delay." },
        new object[] { "fullscreen", "Display", new[] { "Window", "Fullscreen" }, new[] { 0, 1 },
            "Play in a window or full screen. Alt+Enter switches in game." },
        new object[] { "ultrawide", "Screen shape", new[] { "16:9", "Monitor's shape" }, new[] { 0, 1 },
            "Monitor's shape widens the camera to fill a screen wider than 16:9." },
        new object[] { "handheld_profile", "Handheld profile", new[] { "Off", "On" }, new[] { 0, 1 },
            "Runs the game as if the console were undocked: lower resolutions, lighter on the graphics card." },
    };
    static readonly object[][] GameRows = {
        new object[] { "fps_counter", "FPS counter", new[] { "Off", "On" }, new[] { 0, 1 },
            "Shows the frames per second in a corner of the screen." },
        new object[] { "game_speed", "Game speed", new[] { "Per frame", "Real time" }, new[] { 0, 1 },
            "Real time keeps the game at its normal speed even when the frame rate drops." },
        new object[] { "text_speed", "Text speed", new[] { "Normal", "2x", "4x", "Instant" }, new[] { 0, 1, 2, 3 },
            "How fast the dialogue text appears." },
        new object[] { "fast_forward", "Fast forward", new[] { "Off", "Hold", "Toggle" }, new[] { 0, 1, 2 },
            "The ` key (under Esc) or both sticks clicked in: the game runs 4x, to get through cutscenes. Toggle: press once for on, again for off." },
        new object[] { "controller_in_background", "Controller in background", new[] { "Off", "On" }, new[] { 0, 1 },
            "Keeps the controller working when the game window is not in front." },
    };
    // (the randomizer: the settings of gpu/vk/oot_rando.h. The same keys, choices and order: tests/test_rando_settings.py
    // checks them against that file. The seed's random part, rando_seed, is the New seed button's. The game's Insert menu
    // has no Randomizer tab since Mako 3.3 (its menu was written anew): this page is where they are set, and where a
    // seed's ID is copied and pasted)
    // (the settings a seed does nothing with yet, and the first of each one's choices that is so: the row offers the
    // choices before it, and with only Off left says "Not available yet". Dungeon rewards' Anywhere and
    // (Dungeon keys' Anywhere is made since 2026-11-24, key_tags.) tools/rando/rando_seed.py is what places a seed. Songs'
    // Anywhere is made: its line is here again, { "rando_songs", 2 }, while the script's SONGS_ANYWHERE is False)
    // (Songs' fourth choice, "Anywhere, ocarina too", is no longer offered: the ocarinas are a setting of their own since
    //  2026-11-21, rando_ocarinas. A file or a seed's ID that has it still makes the same seed: the seed tool reads it so)
    internal static readonly Dictionary<string, int> RandoNotYet = new Dictionary<string, int> {
        { "rando_dungeon_rewards", 2 }, { "rando_songs", 3 } };
    // (rows that are no longer a choice and are not shown: the frogs of Zora's River take part whenever Quest rewards is
    // on. The row stays in RandoRows, its place being its place in a seed's ID, gpu/vk/oot_rando.h)
    internal static readonly HashSet<string> RandoHidden = new HashSet<string> { "rando_frogs" };
    internal static int RandoChoices(string key, int count) { int n; return RandoNotYet.TryGetValue(key, out n) ? Math.Min(n, count) : count; }
    const int NoPage = 1000;   // (a widget's page that no tab shows)
    // (the randomizer's two pages: numbers Mako's own pages do not have, 0 to 8)
    public const int RandoPage = 9, CosmeticPage = 10;
    public const int CoopPage = 11;   // (Willow Woods co-op: the Co-op tab, only with the co-op module: CoopSetup)
    internal static readonly object[][] RandoRows = {
        new object[] { "rando_on", "Randomizer", new[] { "Off", "On" }, new[] { 0, 1 },
            "Turns the randomizer on: the items are shuffled by the settings below when you press Play. Set Chests to something other than Off, or nothing is shuffled. Most of the logic comes from the original game's, so a rule may be wrong here and there. Randomizer saves are kept apart from the normal game's." },
        new object[] { "rando_chests", "Chests", new[] { "Off", "Overworld", "Dungeons", "All" }, new[] { 0, 1, 2, 3 },
            "Which treasure chests hold a shuffled item. All is every chest in the game." },
        new object[] { "rando_skulltulas", "Gold Skulltulas", new[] { "Off", "Dungeons", "Overworld", "All" }, new[] { 0, 1, 2, 3 },
            "Which Gold Skulltulas take part as chests do: one can drop any item of the shuffle a pick-up can be (not rupees, Pieces of Heart, keys, songs or bottles), and its token can be anywhere. The Skulltula house's rewards ask for their tokens." },
        new object[] { "rando_quests", "Quest rewards", new[] { "Off", "On" }, new[] { 0, 1 },
            "What some characters give takes part with the chests: Darunia, mini-games (the frogs of Zora's River among them), side quests, the Gold Skulltula family and the three Great Fairies of the spells (a fairy may then give only an item there is one of)." },
        new object[] { "rando_songs", "Songs", new[] { "Off", "Song spots", "Anywhere", "Anywhere, ocarina too" }, new[] { 0, 1, 2, 3 },
            "Song spots: the twelve songs are shuffled among the twelve lessons. The teacher still plays the old song's notes; the song you get is named after. Anywhere: the songs are items like any other, in chests, shops and gifts (a song looks like a green rupee), and a lesson gives whatever the seed put there. Some lessons can only hold a song or a few one-of-a-kind items, so some songs stay in lessons. The two ocarinas: Shuffle the ocarinas." },
        new object[] { "rando_heart_pieces", "Heart Pieces", new[] { "Off", "On" }, new[] { 0, 1 },
            "The 14 Pieces of Heart lying in the world and the 8 Heart Containers the bosses leave take part as chests do: each can give any item of the shuffle but keys and songs. One that gives another item shows that item lying there and in its scene, and the heart is somewhere else. Pieces given by a character or held by a chest are not these." },
        new object[] { "rando_shops", "Shops", new[] { "Off", "Low prices", "Any price", "Affordable" }, new[] { 0, 1, 2, 3 },
            "Four shelves of each shop sell a shuffled item, once each, at a rolled price of 10 to 750 rupees, in tens. Affordable: every shelf costs 10 rupees. The wallets are shuffled too: a price asks for one that holds it." },
        new object[] { "rando_scrubs", "Deku Scrubs", new[] { "Off", "On", "On, 10 rupees each" }, new[] { 0, 1, 2 },
            "The Business Scrubs' one-time sales (two Pieces of Heart, the Deku Stick and Deku Nut upgrades) take part with the chests. On, 10 rupees each: the same, and each of those four costs 10 rupees (moves no item)." },
        new object[] { "rando_dungeon_rewards", "Dungeon rewards", new[] { "Off", "Dungeons", "Anywhere" }, new[] { 0, 1, 2 },
            "The Spiritual Stones and Medallions the eight dungeons end in. Dungeons: shuffled among those eight endings. Anywhere: any item's place. None is needed to go on: the story goes by each dungeon being done, not by its stone or medallion." },
        new object[] { "rando_keys", "Dungeon keys", new[] { "Off", "Own dungeon", "Anywhere" }, new[] { 0, 1, 2 },
            "Small keys and Boss Keys. Own dungeon: shuffled inside their own dungeon. Warning: without the logic, so a seed may be impossible to finish (a dungeon's keys can all be behind its own locked doors). Anywhere: a dungeon's small keys can be in any chest of the game (or on a Gold Skulltula or in a pot when those are shuffled), placed by the logic, so the seed can always be finished. The Tracker counts the keys you have found for each dungeon. Not tried in play yet." },
        new object[] { "rando_major", "Major items", new[] { "Off", "On" }, new[] { 0, 1 },
            "The big items in chests (Kokiri Sword, Bow, Megaton Hammer and the like) are shuffled too, placed so the game can be finished." },
        new object[] { "rando_open_deku", "Open Deku Tree", new[] { "Off", "On" }, new[] { 0, 1 },
            "A new game's way to the Great Deku Tree is open from the start: Mido lets Link by without a sword and a shield." },
        new object[] { "rando_open_forest", "Open forest exit", new[] { "Off", "On" }, new[] { 0, 1 },
            "A new game's way out of Kokiri Forest is open from the start: Link can leave before the Deku Tree is done." },
        new object[] { "rando_skip_intro", "Skip opening", new[] { "Off", "On" }, new[] { 0, 1 },
            "A new game starts in Link's house, without the narration and Navi's flight." },
        new object[] { "rando_frogs", "Frogs", new[] { "Off", "On" }, new[] { 0, 1 },
            "With Quest rewards: the frogs of Zora's River take part too." },
        new object[] { "rando_light_arrows", "Light Arrows", new[] { "Off", "On" }, new[] { 0, 1 },
            "With Quest rewards: the Light Arrows Zelda gives take part too, and can be anywhere." },
        new object[] { "rando_start_rupees", "Starting rupees", new[] { "Off", "200" }, new[] { 0, 1 },
            "A new game starts with 200 rupees in Link's wallet." },
        new object[] { "rando_progressive", "Progressive items", new[] { "Off", "On" }, new[] { 0, 1 },
            "An upgrade found gives the next one Link has not: bomb bags, the bow and quivers, the slingshot and bullet bags, Hookshot and Longshot, strength, scales, wallets, stick and nut bags, magic. A chest still shows the item it was shuffled as." },
        new object[] { "rando_skip_cutscenes", "Skip cutscenes", new[] { "Off", "On" }, new[] { 0, 1 },
            "Cutscenes are passed over as soon as they start, with the game's own skip: Saria's goodbye, the Deku Tree's story and the like. The scenes made of talk (Saria's first words, the owl's) lose their talk, camera moves and waits and keep what they do. Song lessons go straight to the song. Chests, item scenes, the Great Fairies and the Royal Family's Tomb still play. Not the title, the opening narration or the credits." },
        new object[] { "rando_shop_shelves", "Every shop shelf", new[] { "Off", "On" }, new[] { 0, 1 },
            "With Shops. Off: four shelves of each shop sell a shuffled item, and what a game buys again and again stays for sale (bombs, arrows, nuts, potions, shields, tunics). On: every shelf of the six shops does, each sold once; those supplies then come from grass, pots and enemies." },
        new object[] { "rando_sword_shield", "Shuffle sword and shield", new[] { "Off", "On" }, new[] { 0, 1 },
            "The Kokiri Sword in its chest and the Deku Shield on the Kokiri shop's shelf. Off: both stay where the game has them. On: the sword's chest takes part with Major items and the shield's shelf with Shops, and the way past Mido asks for both unless Open Deku Tree is on." },
        new object[] { "rando_open_door", "Open Door of Time", new[] { "Off", "On", "With the Song of Time" }, new[] { 0, 1, 2 },
            "On: the Temple of Time's inner door is open from the start, and the Master Sword takes Link forward and back in time whenever he draws it or puts it back. With the Song of Time: the door stays shut until Link holds the Song of Time and an ocarina, then it is gone the next time he enters the temple. The Sage of Light's scene still comes when the three stones and the Song of Time are done. The logic knows about it." },
        new object[] { "rando_ammo_pickups", "Ammo pick-ups", new[] { "As the game has it", "5 each", "Fill the bag" }, new[] { 0, 1, 2 },
            "Bombs, Deku Nuts, Deku Seeds, Deku Sticks and arrows lying in the world or dropped by grass, pots and enemies. As the game has it: what the pick-up says. 5 each: at least 5. Fill the bag: the bag is filled to what it holds. Not chests or shops." },
        new object[] { "rando_rupee_fill", "Rupees fill the wallet", new[] { "Off", "On" }, new[] { 0, 1 },
            "A rupee lying in the world or dropped by grass, pots and enemies fills the wallet to what it holds. Not chests, shops or prizes." },
        new object[] { "rando_skulltulas_day", "Gold Skulltulas by day", new[] { "Off", "On" }, new[] { 0, 1 },
            "The 30 Gold Skulltulas that come out only at night are there by day too. Moves no item." },
        new object[] { "rando_ganon_bridge", "Ganon's Castle bridge", new[] { "As the game has it", "Open", "Medallions" }, new[] { 0, 1, 2 },
            "The rainbow bridge to Ganon's Castle. As the game has it: after the Shadow and Spirit Temples' sages wake. Open: from the start. Medallions: once Link holds as many medallions as Bridge medallions says (six unless changed). The bridge appears when Link next stands at the castle's edge." },
        new object[] { "rando_hints", "Gossip Stone hints", new[] { "Off", "On" }, new[] { 0, 1 },
            "Talking to a Gossip Stone gives one of the seed's hints, each said by two stones: where a needed item is, an area on the way of the hero (it holds a needed item), or a foolish one (it holds none). No Mask of Truth needed. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_ageless", "Either age's swords", new[] { "Off", "On" }, new[] { 0, 1 },
            "The Kokiri Sword and the Master Sword can be equipped by both ages: young Link with the Master Sword, adult Link with the Kokiri Sword. The logic does not count on it. Moves no item." },
        new object[] { "rando_letter", "Kakariko gate", new[] { "As the game has it", "Letter shuffled", "Open" }, new[] { 0, 1, 2 },
            "Kakariko's gate to Death Mountain. Letter shuffled: the letter Zelda gives at the end of her meeting is an item of the shuffle, and the meeting gives what the seed put there; a child's check up the mountain then asks for the letter, or bombs (the Lost Woods' way to Goron City), or the Bolero of Fire when the songs are shuffled. Open: the gate is open for a child from the start (and in a save being played), as if the letter had been shown to its guard." },
        new object[] { "rando_magic", "Magic and the fairies' gifts", new[] { "Off", "On" }, new[] { 0, 1 },
            "The Great Fairies of the improved spin attack, doubled magic and halved damage join the shuffle (as the spell fairies do with Quest rewards), and magic becomes two items of the shuffle: the first gives the magic meter, the second doubles it. The Lens of Truth, the spells and the magic arrows no longer give magic by themselves. Needs Quest rewards." },
        new object[] { "rando_ageless_items", "Either age's items", new[] { "Off", "On" }, new[] { 0, 1 },
            "Each age can use the other's items: young Link the Bow and its arrows, the Hammer, the Hookshots and the Iron and Hover Boots; adult Link the Slingshot, the Boomerang and Deku Sticks; both the Kokiri and Mirror Shields. Not the Biggoron's Sword for young Link. Known quirks: adult Link's Boomerang may hang in the air after it comes back (choose another item, then the Boomerang again); Link's model may look stretched for a moment or in some cutscenes. The logic does not count on it. Moves no item." },
        new object[] { "rando_chest_size", "Chest size matches contents", new[] { "Off", "On" }, new[] { 0, 1 },
            "A chest holding a major item (one the seed's logic needs, a song or magic) is a big chest; any other is a small chest, so a chest's size tells you whether it is worth opening. Moves no item: it can be turned on for a seed being played. Big chests keep their long opening." },
        new object[] { "rando_bridge_medallions", "Bridge medallions", new[] { "6", "5", "4", "3" }, new[] { 0, 1, 2, 3 },
            "With Ganon's Castle bridge at Medallions: how many of the six medallions Link must hold for the bridge to appear. Moves no item. The logic still asks for every progression item for the castle." },
        new object[] { "rando_master_sword", "Shuffle the Master Sword", new[] { "Off", "On" }, new[] { 0, 1 },
            "The Master Sword is an item of the shuffle, found in a chest or given like any other item, and the pedestal gives what the seed put there the first time young Link goes through time. Adult Link may travel without it; the logic asks for it wherever only an adult can go. Needs Open Door of Time." },
        new object[] { "rando_infinite_ammo", "Infinite ammo", new[] { "Off", "On" }, new[] { 0, 1 },
            "Deku Sticks, Deku Nuts, bombs, Bombchus, arrows and Deku Seeds are not used up: a moment after one is used, Link has as many as before (the bag filled again). Only what Link already carries: it gives nothing he has none of. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_epona_song", "Epona by Epona's Song", new[] { "Off", "On" }, new[] { 0, 1 },
            "The first time adult Link plays Epona's Song where he can ride, Epona becomes his horse and comes: no ranch, no races. The Epona quest is done as well, as after Ingo's races (Ingo and Talon move on, the trade goes on, the horseback archery opens); Malon still teaches her song to young Link. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_castle_guards", "Castle guards let Link pass", new[] { "Off", "On" }, new[] { 0, 1 },
            "When a castle guard spots young Link on the way to Zelda, he goes back to his post and Link carries on: no talk, no being sent back to the start. The castle, Malon, Talon and everything else there are as the game has them. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_free_scarecrow", "Free Scarecrow's Song", new[] { "Off", "On" }, new[] { 0, 1 },
            "The Scarecrow's Song is known from the start, as L R L R L: play it at Pierre's spots to call him, with no visits to Bonooru. A save that already has a Scarecrow's Song of its own keeps it. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_ocarinas", "Shuffle the ocarinas", new[] { "Off", "On" }, new[] { 0, 1 },
            "Saria's Fairy Ocarina (her goodbye on the bridge) and Zelda's Ocarina of Time (at the moat) are items of the shuffle, found anywhere; every check that needs a song then needs the Fairy Ocarina too. Needs Songs (Song spots or Anywhere)." },
        new object[] { "rando_ageless_tunics", "Either age's tunics", new[] { "Off", "On" }, new[] { 0, 1 },
            "Young Link can wear the Goron and Zora Tunics: equip them from the Equipment screen; the Goron Tunic keeps the heat off, the Zora Tunic lets him breathe underwater. He keeps his own clothes: a tunic does not show on him. The logic does not count on it. Moves no item." },
        new object[] { "rando_water_gate", "Water Temple gate", new[] { "Shut", "Open" }, new[] { 0, 1 },
            "The gate in front of the Water Temple, at the bottom of Lake Hylia. Shut (the default): it is closed as the game has it; with the Iron Boots on, fire the Hookshot or Longshot at the ring above the door to open it (the Ice Cavern is not needed). Open: it is open from the start. The logic asks for the Iron Boots, the Longshot and the Bow to enter either way. A save whose gate is already open keeps it open. Moves no item." },
        new object[] { "rando_any_fish", "Any fish wins", new[] { "Off", "On" }, new[] { 0, 1 },
            "At the fishing pond, any fish you hand in wins the prize, young Link's and adult Link's, whatever its size; the loach and the sinking lure win it too. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_skull_kid_fast", "Faster Skull Kid game", new[] { "Off", "On" }, new[] { 0, 1 },
            "The Skull Kids' ocarina game in the Lost Woods is one turn of 6 notes; winning it gives its check. The rupee prizes of the longer game are gone. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_skip_tower", "Skip the tower escape", new[] { "Off", "On" }, new[] { 0, 1 },
            "After Ganondorf falls, Link goes straight to the field below the tower, as if he had run out of the collapsing castle, and the Ganon fight follows. Moves no item." },
        new object[] { "rando_fairy_prices", "Great Fairy prices", new[] { "As the shops", "The game's own", "Low prices", "Affordable" }, new[] { 0, 1, 2, 3 },
            "What the Great Fairies ask as an offering for their gift. As the shops: rolled as the shops' prices are (the game's own when Shops is off). The game's own: 25 to 500 rupees, as the game has them. Low prices, Affordable: rolled as those shop prices are, whatever Shops is. A price asks for a wallet that holds it." },
        new object[] { "rando_archery_wins", "Archery games won", new[] { "Off", "On" }, new[] { 0, 1 },
            "At the end of a round of the Market's and Kakariko's shooting galleries and of the Gerudo horseback archery, Link wins the prize whatever his score: the galleries' prize, and at the horseback archery the 1000 and 1500 points prizes (the Piece of Heart first, then the quiver's). At Bombchu Bowling, a round that runs out of Bombchus is won too. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_fast_push", "Faster block pushing", new[] { "Off", "On" }, new[] { 0, 1 },
            "Link pushes and pulls the movable blocks twice as fast: the Forest Temple's, Dodongo's Cavern's, the Fire, Shadow and Spirit Temples' blocks, the Armos and Goron statues and the graveyard's tombstones. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_soil_bottle", "Soil Skulltulas without bugs", new[] { "Off", "On" }, new[] { 0, 1 },
            "With a bottle got (empty or full), the Gold Skulltula in each of the ten patches of bean soil is there without letting bugs out on the soil: walk up to it and it comes out. The rules ask for a bottle either way. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_gerudo_guards", "Gerudo guards don't jail Link", new[] { "Off", "On" }, new[] { 0, 1 },
            "When a Gerudo guard at the fortress catches adult Link, she goes back to her post and Link stays where he is: no talk, no being thrown in the cell or out of the fortress. The fortress, its carpenters and its checks are as the game has them. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_house_hints", "Skulltula House hints", new[] { "Off", "On" }, new[] { 0, 1 },
            "Talking to the cursed man in Kakariko's House of Skulltula, his line about the next reward goes on with what each reward (10, 20, 30, 40 and 50 tokens) gives in this seed, so you know which are worth collecting for. Words in English in every language, as the Gossip Stones' hints. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_maps", "Maps and compasses", new[] { "With the keys", "Anywhere", "From the start" }, new[] { 0, 1, 2 },
            "With the keys: as Dungeon keys has them. Anywhere: each dungeon's map and compass can be in any chest of the game, or on a Gold Skulltula or in a pot when those are shuffled; found in another place, it still counts for its own dungeon. From the start: every dungeon's map and compass are had from a new game's start, and the chests that held them hold rupees instead. Maps and compasses open no way: no rule asks for them. Not tried in play yet." },
        new object[] { "rando_boss_keys", "Boss Keys", new[] { "With the keys", "Anywhere" }, new[] { 0, 1 },
            "With the keys: as Dungeon keys has them. Anywhere: each dungeon's Boss Key can be in any chest of the game, or on a Gold Skulltula or in a pot when those are shuffled, but only one you can reach with what its boss already asks for (so it is never behind another dungeon it waits on). Found in another place, it still opens its own dungeon's boss door. The Tracker counts the Boss Keys you have found. Not tried in play yet." },
        new object[] { "rando_fast_crawl", "Link crawls faster", new[] { "Off", "On" }, new[] { 0, 1 },
            "Link crawls through the crawlspaces twice as fast (Kokiri Forest's to the Lost Woods, the Deku Tree's, the castle's hole and the others). His crawl's animation keeps its own pace, so he slides a little. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_pots", "Pots", new[] { "Off", "On" }, new[] { 0, 1 },
            "Every pot in the game (about 520) is a check: the first time it is broken it drops an item of the shuffle (what a Gold Skulltula may drop), and it shows on the Tracker. A broken pot is back when you leave its area and come back; its item is given only once. Most pots borrow the logic of the nearest chest or Gold Skulltula, so a pot's rule may be off here and there." },
        new object[] { "rando_keyrings", "Key rings", new[] { "Off", "On" }, new[] { 0, 1 },
            "With Dungeon keys on Anywhere: each dungeon's small keys are one item, a key ring, in place of a key each. Found anywhere, it gives every small key of its dungeon at once. The chests the other keys left hold blue rupees. Off: a key each, as before. Not tried in play yet." },
        new object[] { "rando_entrances", "Dungeon entrances", new[] { "Off", "Adult dungeons", "Child dungeons", "Both" }, new[] { 0, 1, 2, 3 },
            "A dungeon's door leads to another dungeon; leaving brings you back out of the door you came in by. Adult dungeons: the Forest, Fire, Water and Shadow Temples, the Ice Cavern and the Gerudo Training Ground. Child dungeons: the Deku Tree, Dodongo's Cavern, the Bottom of the Well and Jabu-Jabu's Belly (needs the Door of Time open; the Deku Tree moves only with Open forest exit). Both: each group among its own doors. The seed can always be finished, and the spoiler says which door leads where. Don't change Either age's items during such a seed. Ganon's Castle stays. Not tried in play yet." },
        new object[] { "rando_entrances_mix", "Mix child and adult dungeons", new[] { "Off", "On" }, new[] { 0, 1 },
            "With Dungeon entrances on Both and Either age's items on: a child's dungeon can be behind an adult's door and an adult's behind a child's, each only where it can be finished. Young Link in an adult's temple is little tried: his model may look wrong in its scenes. Don't change Either age's items or tunics during such a seed. Needs Dungeon entrances: Both and Either age's items. Not tried in play yet." },
        new object[] { "rando_boss_shuffle", "Boss shuffle", new[] { "Off", "On" }, new[] { 0, 1 },
            "Walking into a boss's room sends you to another boss's fight. Gohma and King Dodongo trade places (with the Door of Time open and Open forest exit); Phantom Ganon, Volvagia, Morpha, Bongo Bongo and Twinrova change among themselves. With Either age's items, the two groups mix. After the fight, the Heart Container, reward and warp are that boss's own, and you come out of the dungeon you walked into. The seed can always be finished; the spoiler says who is where. Barinade and Ganondorf stay. Not tried in play yet." },
        new object[] { "rando_jabu_adult", "Jabu-Jabu as an adult", new[] { "Off", "On" }, new[] { 0, 1 },
            "Adult Link can enter Jabu-Jabu's Belly by the pillar on Zora's Fountain's ice, and inside it the Bow and the Hookshot do what the Boomerang does to the tentacles. Nowhere else do they change. Not finished: Barinade's first phase still needs the Boomerang, and the items are still placed for young Link with the Boomerang, so an adult's way through is not counted on. Off: Jabu-Jabu is the game's own, for young Link, with no adult door. Not tried in play yet." },
        new object[] { "rando_no_logic", "No logic", new[] { "Off", "On" }, new[] { 0, 1 },
            "On: every item goes anywhere it can physically be, with no thought for what you need to reach it, and Dungeon entrances and Boss shuffle drop their safety rules too. A seed made this way may be impossible to finish. The Tracker still shows its usual rules, but they no longer promise anything. Not tried in play yet." },
        new object[] { "rando_gerudo_card", "Shuffle the Gerudo's Card", new[] { "Off", "On" }, new[] { 0, 1 },
            "The carpenters' thanks after the rescue at Gerudo's Fortress is a check, and the Gerudo's Card is an item of the shuffle, found in a chest, as a character's gift or as a Piece of Heart lying in the world. Finding it makes the Gerudo friendly without the rescue; the rescue still does too. The card is needed for nothing. Not tried in play yet." },
        new object[] { "rando_low_health", "No low-health warning", new[] { "Off", "On" }, new[] { 0, 1 },
            "Off: the game's warning, as it has it. On: it is gone: no beep when Link's hearts run low, the hearts don't flash, and Link has no tired pose, pained face or red pulse. Getting hurt still looks and sounds as it does. Moves no item: it can be turned on for a seed being played." },
        new object[] { "rando_triforce_hunt", "Triforce Hunt", new[] { "Off", "10 pieces", "20 pieces", "30 pieces", "40 pieces", "50 pieces" }, new[] { 0, 1, 2, 3, 4, 5 },
            "Triforce Pieces are added to the shuffle, and the seed is won by finding them: the ending plays when you pick up the last one required. Ganon is not needed. Pieces can be in chests, characters' gifts, Pieces of Heart, pots and on Gold Skulltulas; not yet on shop shelves or with Deku Scrubs. Needs enough rupees and ammo shuffled to take their places." },
        new object[] { "rando_triforce_need", "Triforce Pieces required", new[] { "All", "5", "10", "15", "20", "25", "30", "35", "40", "45" }, new[] { 0, 1, 2, 3, 4, 5, 6, 7, 8, 9 },
            "How many Triforce Pieces win the seed: all of them, or fewer, so some can be left where they are hard to get. Never more than the seed has." }
    };
    // (cosmetics: the colours of the tunics, the hearts and the magic meter, kept in hookshot_cosmetics.ini beside the options (the game's menu writes the options file
    // whole and would drop lines it does not know). tools/rando/rando_cosmetics.py reads them at Play: the same keys, and
    // the colours of its COLOURS in the same order (tests/test_rando_cosmetics.py))
    static readonly string[] TunicColours = { "The game's", "Green", "Red", "Blue", "Purple", "Pink", "Orange", "Yellow", "Teal", "White", "Black" };
    // (Willow Woods: a swatch beside each colour's name, in TunicColours' order; the game's own has none)
    internal static readonly Color[] TunicSwatches = { Color.Empty, Color.FromArgb(64, 168, 60), Color.FromArgb(206, 44, 44), Color.FromArgb(48, 92, 222),
        Color.FromArgb(132, 64, 204), Color.FromArgb(238, 128, 176), Color.FromArgb(240, 132, 34), Color.FromArgb(238, 208, 52),
        Color.FromArgb(32, 178, 160), Color.FromArgb(242, 242, 238), Color.FromArgb(28, 28, 30) };
    static readonly int[] TunicValues = { 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 };
    static readonly object[][] CosmeticRows = {
        new object[] { "cosmetic_tunic_kokiri", "Kokiri Tunic", TunicColours, TunicValues,
            "The colour of the green tunic's cloth, vest and hat, as an adult and as a child. Mido's clothes are the same cloth and change with it." },
        new object[] { "cosmetic_tunic_goron", "Goron Tunic", TunicColours, TunicValues,
            "The colour of the red tunic's cloth and hat. Its gold trim and leather keep their own." },
        new object[] { "cosmetic_tunic_zora", "Zora Tunic", TunicColours, TunicValues,
            "The colour of the blue tunic's cloth and hat. Its trim and leather keep their own." },
        new object[] { "cosmetic_hearts", "Hearts", TunicColours, TunicValues,
            "The colour of the hearts in the corner of the screen." },
        new object[] { "cosmetic_magic", "Magic meter", TunicColours, TunicValues,
            "The colour of the magic meter under the hearts." },
        new object[] { "cosmetic_colour_shield_deku", "Deku Shield emblem", TunicColours, TunicValues,
            "The colour of the red spiral painted on the Deku Shield. Its wood keeps its own." },
        new object[] { "cosmetic_colour_shield_hylian", "Hylian Shield face", TunicColours, TunicValues,
            "The colour of the Hylian Shield's blue face. Its red bird, gold Triforce and metal keep their own." },
        new object[] { "cosmetic_colour_shield_mirror", "Mirror Shield rim", TunicColours, TunicValues,
            "The colour of the Mirror Shield's red rim. Its mirror keeps its own; the leather of its back takes a little of the colour." },
        new object[] { "cosmetic_colour_sword_kokiri", "Kokiri Sword hilt", TunicColours, TunicValues,
            "The colour of the Kokiri Sword's wooden hilt and guard. Its blade takes a faint tint of it; the red gems keep their own." },
        new object[] { "cosmetic_colour_sword_master", "Master Sword hilt", TunicColours, TunicValues,
            "The colour of the Master Sword's purple hilt, in Link's hand and in its pedestal. Its blade and gold keep their own." },
        new object[] { "cosmetic_colour_sword_biggoron", "Biggoron's Sword grip", TunicColours, TunicValues,
            "The colour of the blue grip of Biggoron's Sword. Its gold and its blade keep their own." },
        new object[] { "cosmetic_navi", "Navi", TunicColours, TunicValues,
            "The colour of Navi's glow and trail. Her middle and wings stay white, and she still turns yellow or green on a target." },
    };
    // (the shields' looks: a shield Link carries shown as another's model, and nothing else of it changed. The same
    // looks in the same order as tools/rando/rando_cosmetics.py SHIELD_MODELS; the lines are in hookshot_cosmetics.ini too)
    static readonly string[] ShieldLooks = { "Its own", "Deku Shield", "Hylian Shield", "Mirror Shield", "Dark Link's shield" };
    static readonly int[] ShieldValues = { 0, 1, 2, 3, 4 };
    const string ShieldHelp = " Only its look changes: it guards, burns and reflects as the shield it is, and is held as that shield is at Link's age. No model is resized.";
    // (the lines the Cosmetics page's selectors take, two to a line)
    static int CosmeticLines { get { return (CosmeticRows.Length + ShieldRows.Length + CharacterRows.Length + 1) / 2; } }
    // (the characters' looks: a character shown with another's model, tools/rando/rando_cosmetics.py LOOKS and CHARACTERS, the
    // same numbers. Link takes only the looks of his own age: his code asks his model for parts of his, and the game's code is
    // made safe for those of his age only (nx2/oot_patches.py patch_model_swap). The others take any)
    static readonly string[] AnyLook = { "Its own", "Young Link", "Adult Link", "Young Zelda", "Adult Zelda", "Ganondorf", "Young Malon",
                                         "Adult Malon", "Talon", "Ingo" };
    static readonly int[] AnyLookValues = { 0, 1, 2, 3, 4, 5, 6, 7, 8, 9 };
    const string LookHelp = " The character keeps its own moves on the other body, and is the same character in every other way. " +
                            "Parts moved by cloth (Ganondorf's cape, Talon's scarf, Malon's skirt) can hang stretched.";
    static readonly object[][] CharacterRows = {
        new object[] { "cosmetic_model_young_link", "Young Link looks like", new[] { "Its own", "Young Zelda", "Young Malon" }, new[] { 0, 3, 6 },
            "Young Link shown as another young character." + LookHelp + " His sword and shield are not shown." },
        new object[] { "cosmetic_model_adult_link", "Adult Link looks like", new[] { "Its own", "Adult Zelda", "Ganondorf", "Adult Malon", "Talon", "Ingo" },
            new[] { 0, 4, 5, 7, 8, 9 }, "Adult Link shown as another grown-up character." + LookHelp + " His sword and shield are not shown." },
        new object[] { "cosmetic_model_young_zelda", "Young Zelda looks like", AnyLook, AnyLookValues, "Young Zelda shown as another character." + LookHelp },
        new object[] { "cosmetic_model_adult_zelda", "Adult Zelda looks like", AnyLook, AnyLookValues, "Zelda as an adult shown as another character." + LookHelp },
        new object[] { "cosmetic_model_ganondorf", "Ganondorf looks like", AnyLook, AnyLookValues,
            "Ganondorf shown as another character, in his scenes and his fight." + LookHelp + " Not tried in his fight yet." },
        new object[] { "cosmetic_model_young_malon", "Young Malon looks like", AnyLook, AnyLookValues, "Young Malon shown as another character." + LookHelp },
        new object[] { "cosmetic_model_adult_malon", "Adult Malon looks like", AnyLook, AnyLookValues, "Malon as an adult shown as another character." + LookHelp },
        new object[] { "cosmetic_model_talon", "Talon looks like", AnyLook, AnyLookValues, "Talon shown as another character." + LookHelp },
        new object[] { "cosmetic_model_ingo", "Ingo looks like", AnyLook, AnyLookValues, "Ingo, young and grown, shown as another character." + LookHelp },
    };
    static readonly object[][] ShieldRows = {
        new object[] { "cosmetic_shield_deku", "Deku Shield looks like", ShieldLooks, ShieldValues,
            "The model shown for the Deku Shield, on Link's back and held up." + ShieldHelp },
        new object[] { "cosmetic_shield_hylian", "Hylian Shield looks like", ShieldLooks, ShieldValues,
            "The model shown for the Hylian Shield." + ShieldHelp },
        new object[] { "cosmetic_shield_mirror", "Mirror Shield looks like", ShieldLooks, ShieldValues,
            "The model shown for the Mirror Shield." + ShieldHelp },
    };
    // (Mako) the Master Quest page (host/master_quest.c): started by its own Play button (HOS_MASTER_QUEST=1), its saves apart
    // (user\save_mq), its title logo made at build time from the player's files (prompts/mq, nx2/mq_logo.py)
    static readonly object[][] MqRows = {
        new object[] { "master_quest_damage", "Master Quest damage", new[] { "x2 (as on 3DS)", "x3 (hard)", "x4 (very hard)" }, new[] { 2, 3, 4 },
            "How much harder enemies, falls and hazards hit in Master Quest. The 3DS Master Quest uses x2." },
    };
    VramSlider vramSlider;
    /// (Mako 4.1) the texture cap advised for a card: what is left once the game's other video memory (render targets, buffers,
    /// pipelines: ~3.5-4 GB in Hyrule Field) is set aside from 90% of the card, in 512 MB steps; at most 6 GB up to 16 GB cards
    /// (more filled them past what they hold), 8 GB above; at least 1 GB; 2.5 GB on a GPU sharing the PC's RAM
    // The slider's end: 60% of the card, at least the recommended value, at most 10 GB. (4.1 went to the card less 2 GB: testers
    // set 9.5 GB on 12 GB cards and 11 GB on 16 GB ones; with the game's other video memory (~3.5-6 GB) the card was full)
    public static int VramMaxMB(long cardMB, bool integrated) {
        if (cardMB <= 0) return 6144;
        int rec = RecommendedVramMB(cardMB, integrated);
        int m = (int)(cardMB * 6 / 10) / 512 * 512;
        return Math.Max(Math.Max(rec, 2048), Math.Min(10240, m));
    }

    public static int RecommendedVramMB(long cardMB, bool integrated) {
        if (integrated) return 2560;
        if (cardMB <= 0) return 0;
        long r = cardMB * 9 / 10 - 4096;
        r = r / 512 * 512;
        long cap = cardMB > 17408 ? 8192 : 6144;
        return (int)Math.Max(1024, Math.Min(cap, r));
    }
    static readonly string[] PresetKeys = { "resolution", "upscaling", "sharpness", "frame_pacing", "game_speed", "handheld_profile" };   // (as the game's presets: frame generation is the player's)
    static readonly string[][] Languages = {
        new[] { "en-US", "English (US)" }, new[] { "en-GB", "English (UK)" }, new[] { "fr", "Français (France)" }, new[] { "fr-CA", "Français (Canada)" },
        new[] { "de", "Deutsch" }, new[] { "it", "Italiano" }, new[] { "es", "Español (España)" }, new[] { "es-419", "Español (Latinoamérica)" },
        new[] { "pt-BR", "Português (Brasil)" }, new[] { "nl", "Nederlands" }, new[] { "pl", "Polski" }, new[] { "ru", "Русский" },
        new[] { "ja", "日本語" }, new[] { "ko", "한국어" }, new[] { "zh-Hans", "简体中文" }, new[] { "zh-Hant", "繁體中文" },
    };
    // (Mako 4.1) More > Files & help: button, what it does
    static readonly string[][] FileRows = {
        new[] { "Saves", "Your saves (user\\save). Copy this folder to keep them safe." },
        new[] { "Import saves", "Bring in saves from another copy of the game or an emulator." },
        new[] { "Master Quest saves", "Master Quest keeps its own saves, apart (user\\save_mq)." },
        new[] { "Game folder", "Where Willow Woods, its settings and its logs are." },
        new[] { "Send logs", "Something went wrong? Send the game's last logs and a few words to the Willow Woods team." },
        new[] { "Report on GitHub", "Open the project's issue page, to report a bug with screenshots." },
        new[] { "Save copies", "Kept copies of your saves: more than the game's one save of your own." },
    };
    // (env name, value when on, label, help, value when off; "" = no line, the game's default)
    const int FixPitch = 96;   // (Mako 4.1's: four switches under More's row)
    static readonly string[][] Fixes = {
        // (the switch wrote no line when on and -1 when off, and the renderer takes both as 0, no wait (vk_replay.cpp: RX_VK_WAIT_GPU=<frames>):
        // it did nothing either way. It writes 1 now. Seen without a player, the Market walked into from Hyrule Field: 15 to 20 frames
        // washed with glare in 20 s without the wait, none with it, for about 5 fps)
        new[] { "RX_VK_WAIT_GPU", "1", "No light flashes", "Each frame waits for the graphics card to finish the previous one. Stops the one-frame flashes of glare (the Market, Hyrule Field). Costs a few fps. Recommended.", "0" },
        new[] { "HOOKSHOT_OCCLUSION_OFF", "1", "Occlusion tests off", "The game no longer guesses what is hidden: everything is drawn. Steadier sun glare on AMD cards, a little slower.", "" },
        // (Mako) Ducky's controller workaround: HOS_NO_SDL=1 leaves SDL out (host/pad_sdl.c), pads only through XInput
        new[] { "HOS_NO_SDL", "1", "Basic controller mode (tip by Ducky)", "Controller not detected, double inputs or wrong buttons? Reads only Xbox-style (XInput) pads: a PlayStation pad then needs Steam or DS4Windows. No motion aiming.", "" },
        // (Mako) the predicted pipelines behind the game (gpu/vk/vk_draw.cpp predict_background); off: all before the title
        new[] { "RX_VK_PREDICT_BG", "1", "Quick first start", "Off (recommended): effects are prepared the first time they appear, as in Mako 3.3 (short hitches the first time only). On: they are also prepared behind the game while you play, which costs some fps for a while.", "" },
        // (Mako) AMD FSR Redstone frame generation (gpu/vk/vk_redstone.h), off unless switched on: it takes video memory
    };

    [DllImport("user32.dll")] static extern bool ReleaseCapture();
    [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr h, int msg, int w, int l);
    [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h, int attr, ref int value, int size);

    protected override CreateParams CreateParams {
        get { var cp = base.CreateParams; cp.ClassStyle |= 0x20000; cp.Style |= 0x20000; return cp; }   // (drop shadow; minimize from the taskbar)
    }

    public LauncherForm(string dir) {
        this.dir = dir;
        optionsPath = Path.Combine(dir, "hookshot_options.ini");
        cosmeticsPath = Path.Combine(dir, "hookshot_cosmetics.ini");
        envPath = Path.Combine(dir, "hookshot_env.txt");
        langPath = Path.Combine(dir, "language.txt");

        Text = "Willow Woods";
        FormBorderStyle = FormBorderStyle.None;
        FormClosing += (s, e) => { if (atPlay) e.Cancel = true; };
        ClientSize = new Size(W, H);
        StartPosition = FormStartPosition.CenterScreen;
        BackColor = Theme.Bg0;
        DoubleBuffered = true;
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
        try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
        try {
            using (var s = typeof(LauncherForm).Assembly.GetManifestResourceStream("willowwoods_logo.png"))
                if (s != null) logo = Image.FromStream(s);
        } catch { }

        for (int i = 0; i < bubbles.Length; i++) { bubbles[i] = NewBubble(); bubbles[i].Y = (float)(rnd.NextDouble() * H); }

        // (title bar)
        widgets.Add(new TitleBtn { R = new RectangleF(W - 92, 0, 46, 36), Click = () => WindowState = FormWindowState.Minimized });
        widgets.Add(new TitleBtn { R = new RectangleF(W - 46, 0, 46, 36), Close = true, Click = Close });

        // (left panel: update card button and PLAY)
        updateButton = new Btn { Text = "Check again", R = new RectangleF(236, 448, 116, 30), Font = Theme.Label, Enabled = false };
        updateButton.Click = OnUpdateButton;
        // (the Update button and the check at start: Willow Woods' own releases (Fork.Api_Url), never upstream Mako's, whose
        //  releases have no randomizer. Off from 2026-11-15, on again 2026-11-20: the owner's wish, for their releases)
        if (UpdatesOn || UpdateState.Unfinished(dir)) widgets.Add(updateButton);
        // (Continue plays the game and the save played last, without asking; the button under it opens the window to choose
        // the game (the normal one, the randomizer, Master Quest) and its save, and plays those. PlayMode, SaveSlots)
        playButton = new Btn { Text = "CONTINUE", Style = Btn.Kind.Play, R = new RectangleF(32, 504, 336, 62), Click = OnPlay,
                               Sub = () => PlayStamp() != PlayedStamp() ? "new seed or changes: the start takes longer" : null };
        widgets.Add(playButton);
        widgets.Add(new ChoiceBtn { Text = "CHOOSE GAME AND SAVE", R = new RectangleF(32, 576, 336, 64), Click = OnChoose,
                                    Now = () => {
                                        string save = SaveSlots.Current(dir, SaveFolder()), tag = PlayMode() == 1 ? SaveSlots.SeedTag(dir, save) : "";
                                        return PlayChoiceForm.Modes[PlayMode()] + "  ·  " + save + (tag.Length > 0 ? "  ·  seed " + tag : "");
                                    } });
        // (Mako) Master Quest's own Play, under it: its logo on the button (prompts/mq/logo.png, made by the build from the player's files)
        try {
            string mqPath = Path.Combine(dir, "prompts", "mq", "logo.png");
            if (File.Exists(mqPath)) mqLogo = Image.FromStream(new MemoryStream(File.ReadAllBytes(mqPath)));
        } catch { }
        try { mqMode = MasterQuestOn && File.ReadAllText(ModeFile).Trim() == "mq"; } catch { }
        SyncPlay();
        widgets.Add(new Btn { Text = "Willow Woods  ·  built on Mako by sharkiix", Style = Btn.Kind.Link, R = new RectangleF(32, 648, 300, 24),
                              Click = () => OpenUrl(Fork.Home) });

        // (tabs)
        // (Mako 4.1: five tabs, the rarely used pages under More with their own row: fewer buttons on every page. The
        //  randomizer's two pages are tabs of their own between Game and Mods, with page numbers of their own)
        // (Willow Woods: the randomizer's two pages first; Mako's Home, the PC check, is under More)
        string[] names = ModsOn ? new[] { "Randomizer", "Cosmetics", "Graphics", "Game", "Mods", "More" }
                                : new[] { "Randomizer", "Cosmetics", "Graphics", "Game", "More" };
        int[] firstPage = ModsOn ? new[] { RandoPage, CosmeticPage, 1, 2, 7, 3 } : new[] { RandoPage, CosmeticPage, 1, 2, 3 };
        if (CoopHere) {   // (Willow Woods co-op: before More)
            var n = new List<string>(names); n.Insert(n.Count - 1, "Co-op"); names = n.ToArray();
            var f = new List<int>(firstPage); f.Insert(f.Count - 1, CoopPage); firstPage = f.ToArray();
        }
        float tx = LeftW + 36;
        using (var g = CreateGraphics()) {
            // (nine tabs with the randomizer's two and Master Quest: the room around each name is made smaller until they fit the page's width)
            float room = W - LeftW - 72, text = 0, pad = 26, gap = 6;
            foreach (string name in names) text += g.MeasureString(name, Theme.Tab).Width;
            if (text + names.Length * pad + (names.Length - 1) * gap > room) {
                gap = 2;
                pad = Math.Max(2, (room - text - (names.Length - 1) * gap) / names.Length);
            }
            for (int i = 0; i < names.Length; i++) {
                float w = g.MeasureString(names[i], Theme.Tab).Width + pad;
                var t = new TabW { Text = names[i], Index = firstPage[i], R = new RectangleF(tx, 50, w, 40) };
                tabs.Add(t); widgets.Add(t);
                tx += w + gap;
            }
        }
        string[] subNames = { "Fixes", "AMD FSR", "Files & help", "PC check", "About" };
        int[] subPages = { 3, 4, 8, 0, 5 };
        float sx = LeftW + 36;
        using (var g = CreateGraphics())
            for (int i = 0; i < subNames.Length; i++) {
                float w = g.MeasureString(subNames[i], Theme.Label).Width + 30;
                foreach (int pg in subPages) widgets.Add(new SubTab { Text = subNames[i], Target = subPages[i], Page = pg, R = new RectangleF(sx, 104, w, 32) });
                sx += w + 8;
            }

        float cx = LeftW + 36, cw = W - LeftW - 72, colW = (cw - 14) / 2;
        AddSelectors(GraphicsRows, 1, cx, colW);
        {
            var pcNow = PcInfo.Read();
            int card = (int)pcNow.VramMB;
            vramSlider = new VramSlider { Page = 1, R = new RectangleF(cx, 112 + (GraphicsRows.Length + 1) / 2 * 70, cw, 62), CardMB = card,
                                          RecMB = RecommendedVramMB(card, pcNow.Integrated),
                                          MaxMB = VramMaxMB(card, pcNow.Integrated) };
            vramSlider.Changed = v => { if (!loading) SaveEnv(); };
            widgets.Add(vramSlider);
        }
        AddSelectors(GameRows, 2, cx, colW);
        // (more of them than fit over the seed's buttons: closer lines, and the list scrolls by the wheel inside RandoView)
        // (Willow Woods: in sections by how far each is tested, related settings merged into one row: RandoLayout)
        BuildRandoPage(cx, colW);
        // (fourteen of them: the closer lines of the Randomizer page. The shields' looks follow the colours)
        // (the colours, the shields' looks and the characters' looks: a list that scrolls in RandoView, as the Randomizer page's)
        // (Willow Woods: colours, shields, then the characters' looks under an experimental switch)
        BuildCosmeticPage(cx, colW);
        // (under the list, over the page's note)
        widgets.Add(new Btn { Text = "Randomize all", R = new RectangleF(cx, 542, 160, 36), Page = CosmeticPage, Click = OnRandomCosmetics });
        // (under the selectors: the seed's three buttons, and its ID beside them)
        widgets.Add(new Btn { Text = "New seed", R = new RectangleF(cx, 542, 100, 36), Page = RandoPage, Click = OnNewSeed });
        widgets.Add(new Btn { Text = "Paste seed ID", R = new RectangleF(cx + 108, 542, 120, 36), Page = RandoPage, Click = OnPasteSeedId });
        // (asked 2026-11-27: the Tracker in a window of its own, to look at while playing: TrackerForm)
        widgets.Add(new Btn { Text = "Tracker", R = new RectangleF(cx + 236, 542, 84, 36), Page = RandoPage, Click = OnTracker });
        // (Willow Woods: the seed's ID, big, copied by a click on it)
        widgets.Add(new SeedIdBtn { R = new RectangleF(cx + 328, 542, cw - 328, 36), Page = RandoPage,
                                    Id = () => randoSeed != 0 ? SeedId() : null, Click = OnCopySeedId });
        // (asked 2026-12-04: the Archipelago game this folder plays, rando\archipelago.apww.json (tools/rando/rando_seed.py
        //  AP_GAME_FILE): a bar over the seed's buttons, what it plays and its two buttons. The seed tool builds from the file at
        //  every Play while it is there; Leave sets it aside)
        widgets.Add(new ApBar { R = new RectangleF(cx, ApBarTop, cw, 40), Page = RandoPage, Status = () => ApStatus() });
        widgets.Add(new Btn { Text = "Set up...", R = new RectangleF(cx + cw - 330, ApBarTop + 5, 88, 30), Page = RandoPage, Font = Theme.Label,
                              Click = OnApSetup });
        widgets.Add(new Btn { Text = "Choose game file...", R = new RectangleF(cx + cw - 236, ApBarTop + 5, 150, 30), Page = RandoPage, Font = Theme.Label,
                              Click = OnApChoose });
        apLeave = new Btn { Text = "Leave", R = new RectangleF(cx + cw - 80, ApBarTop + 5, 74, 30), Page = RandoPage, Font = Theme.Label, Click = OnApLeave };
        widgets.Add(apLeave);
        if (CoopHere) BuildCoopPage(cx, cw, colW);
        var langItems = new string[Languages.Length]; var langValues = new int[Languages.Length];
        for (int i = 0; i < Languages.Length; i++) { langItems[i] = Languages[i][1]; langValues[i] = i; }
        langSel = new Selector { Key = "language", Label = "Language", Items = langItems, Values = langValues, Page = 2, Index = 0,
                                 HelpText = "The game's language: text and voices.",
                                 R = new RectangleF(cx + GameRows.Length % 2 * (colW + 14), 112 + GameRows.Length / 2 * 70, colW, 62) };   // (after the Game rows)
        langSel.Changed = s => { if (!loading) SaveLanguage(); };
        widgets.Add(langSel);
        for (int i = 0; i < Fixes.Length; i++) {
            var tg = new Toggle { Key = Fixes[i][0], Label = Fixes[i][2], HelpText = Fixes[i][3], Page = 3, R = new RectangleF(cx, 150 + i * FixPitch, cw, FixPitch - 6) };
            tg.Changed = t => { if (!loading) SaveEnv(); };
            fixes[tg.Key] = tg; widgets.Add(tg);
        }
        // (Mako) the FSR tab: AMD's files, fetched from AMD's own GitHub with one button (Fsr below)
        fsrButton = new Btn { Text = "Download AMD FSR", Style = Btn.Kind.Primary, R = new RectangleF(cx, 504, 260, 44), Page = 4, Click = OnFsrDownload };
        widgets.Add(fsrButton);
        widgets.Add(new Btn { Text = "AMD FSR SDK on GitHub", R = new RectangleF(cx + 272, 504, 220, 44), Page = 4, Click = () => OpenUrl(Fsr.Page) });
        widgets.Add(new Btn { Text = "Project page on GitHub", R = new RectangleF(cx, 504, 220, 40), Page = 5, Click = () => OpenUrl(Fork.Home) });
        widgets.Add(new Btn { Text = "Licence (GPL-3)", R = new RectangleF(cx + 232, 504, 170, 40), Page = 5, Click = () => OpenUrl(Fork.Home + "/blob/HEAD/LICENSE") });

        // (Mako) the Master Quest page: its logo (PaintMasterQuest), its Play button, the damage, its saves
        // (Mako 4.1) Master Quest: no page of its own (its Play is on the left); its damage is a Game setting
        if (MasterQuestOn) AddSelectors(MqRows, 2, cx, colW, null, 70, 62, false, GameRows.Length + 1);

        // (Mako 4.1) the Mods tab (Mods.cs): the drop zone, the list; a mod dropped anywhere on the window is installed
        widgets.Add(new ModDrop { R = new RectangleF(cx, 108, cw, 76), Page = 7, Click = ModsPick });
        widgets.Add(new ModListW { R = new RectangleF(cx, 228, cw - 14, 370), Page = 7 });
        AllowDrop = ModsOn;
        DragEnter += (s, e) => {
            bool files = e.Data.GetDataPresent(DataFormats.FileDrop);
            e.Effect = files && !ModBusy ? DragDropEffects.Copy : DragDropEffects.None;
            if (files) { DropHover = true; ShowPage(7); }
        };
        DragLeave += (s, e) => DropHover = false;
        DragDrop += (s, e) => {
            DropHover = false;
            var paths = e.Data.GetData(DataFormats.FileDrop) as string[];
            if (paths != null && paths.Length > 0) BeginInvoke((Action)(() => ModsInstall(paths)));
        };
        RefreshMods();

        // (bottom row: folders)
        // (Mako 4.1: the folders and Send logs on More > Files & help, not under every page)
        {
            float fw = (cw - 14) / 2;
            // (the randomizer's fork: Saves opens the folder the Randomizer setting names, and the saves' kept copies have a
            //  button here: the row of buttons under every page, where they were, is gone with Mako 4.1)
            Action[] acts = { () => OpenFolder(Path.Combine(dir, "user", SaveFolder())), OnImport,
                              () => { Directory.CreateDirectory(Path.Combine(dir, "user", "save_mq")); OpenFolder(Path.Combine(dir, "user", "save_mq")); },
                              () => OpenFolder(dir), OnSendLogs, () => OpenUrl(Fork.Home + "/issues"),
                              OpenCopies };
            for (int i = 0, at = 0; i < FileRows.Length; i++) {
                if ((i == 2 && !MasterQuestOn) || i == SendLogsRow) continue;   // (Master Quest saves; Send logs: none in Willow Woods)
                widgets.Add(new Btn { Text = FileRows[i][0], Page = 8, Click = acts[i], R = new RectangleF(cx + at % 2 * (fw + 14), 150 + at / 2 * 112, fw, 44) });
                at++;
            }
        }

        // (the save the next Play plays is named under the left panel's second button, which opens the window to choose it:
        //  a button for it in this row said the same twice, its owner's word, and is gone)

        // (Mako) the Recommended tab: this PC read once, and its Apply button
        BuildRecommendations();
        benchButton = new Btn { Text = "Test my PC", R = new RectangleF(cx, 612, 300, 42), Page = 0, Click = OnBench };
        widgets.Add(benchButton);
        widgets.Add(new Btn { Text = "Apply these", Style = Btn.Kind.Primary, R = new RectangleF(cx + 312, 612, cw - 312, 42), Page = 0, Click = OnApplyRecommended });

        LoadAll();
        int first;
        string[] cmd = Environment.GetCommandLineArgs();
        ShowPage(cmd.Length > 2 && int.TryParse(cmd[2], out first) && first >= 0 && (first <= CosmeticPage || (first == CoopPage && CoopHere)) ? first : RandoPage);
        { var t0 = tabs.Find(x => x.Index == TabPage(PageNow)).R; tabX = t0.X; tabW = t0.Width; }
        float scroll0;   // (a third argument: the Recommended tab scrolled, for screenshots)
        if (cmd.Length > 3 && float.TryParse(cmd[3], out scroll0)) {
            recScroll = scroll0;
            if (PageNow == RandoPage) ScrollRando(scroll0);
            if (PageNow == CosmeticPage) ScrollCosmetics(scroll0);
        }

        // (MAKO_TEST_BENCH=1: Test my PC starts with the window, no question: for testing the test)
        // (MAKO_TEST_MOD=<a file or folder>: installs it with the window, as a drop would: for testing)
        string testMod = Environment.GetEnvironmentVariable("MAKO_TEST_MOD");
        if (!string.IsNullOrEmpty(testMod)) Shown += (s, e) => ModsInstall(testMod.Split('|'));
        if (Environment.GetEnvironmentVariable("MAKO_TEST_BENCH") == "1") Shown += (s, e) => { if (!GameRunning()) StartBench(); };

        // (Willow Woods: the first time a game folder's launcher opens, three steps; user\launcher_welcome.txt once seen)
        Shown += (s, e) => {
            string seen = Path.Combine(dir, "user", "launcher_welcome.txt");
            if (File.Exists(seen) || Environment.GetEnvironmentVariable("WILLOW_NO_WELCOME") == "1") return;
            try { Directory.CreateDirectory(Path.Combine(dir, "user")); File.WriteAllText(seen, "seen\n"); } catch { }
            using (var f = new WelcomeForm()) {
                if (f.ShowDialog(this) == DialogResult.OK) {
                    ShowPage(RandoPage);
                    if (settings["rando_on"].Value == 0) settings["rando_on"].Set(1, true);
                }
            }
        };
        timer = new System.Windows.Forms.Timer { Interval = 16 };
        timer.Tick += (s, e) => Step();
        timer.Start();
        if (UpdatesOn || UpdateState.Unfinished(dir)) CheckUpdate();
        else SetUpdate(Theme.Faint, Fork.Shown(Fork.Version), "A test release: new ones are on the GitHub page", "Check again", false, false);
    }

    // (before anything here changes a file: the window's other Shown steps come after. Not while an update is unfinished: that
    //  is finished first, and "Finish update" needs this window. Nothing else changes a save then: UpdateState.Unfinished)
    protected override void OnShown(EventArgs e) {
        if (!UpdateState.Unfinished(dir)) {
            if (!BackupMade()) { Close(); return; }
            if (!Recovered()) { base.OnShown(e); return; }   // (the window stays, and changes no save: SaveSlots.Stopped)
            // (the randomizer's save in the game keeps the seed there is as its own from the start, when it has none kept yet: a
            //  new seed made before its next Play is then not taken for its own)
            try {
                string had = SaveSlots.Current(dir, "save_rando");
                if (!GameRunning() && !SaveSlots.SeedKept(dir, had) && !SaveSlots.IsEmpty(dir, "save_rando", had)) SaveSlots.SeedKeep(dir, had);
            } catch { }
            if (vramTooHigh) { vramTooHigh = false; SaveEnv(); }
        }
        base.OnShown(e);
    }
    // (true: no change of save is cut short, or it was undone now)
    bool Recovered() {
        bool done = false;
        if (!File.Exists(SaveSlots.Switching(dir))) return true;
        try {
            done = SavePlan.Recover(dir, words => MessageBox.Show(this, words, "Changing the save was cut short", MessageBoxButtons.YesNo, MessageBoxIcon.Warning,
                                                                  MessageBoxDefaultButton.Button1) == DialogResult.Yes,
                                    words => MessageBox.Show(this, words, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Error), delegate { SaveSlots.CheckClosed(dir); });
        } finally { LoadAll(); Invalidate(); }
        return done;
    }
    // (true: there is a backup for this version, made now when there was none, or the player went on with an incomplete one)
    bool BackupMade() {
        try {
            return SaveBackup.Ensure(dir, delegate(string words, bool last) {
                using (var f = new BackupAskForm(words, last)) { f.ShowDialog(this); return f.Answer; }
            }, delegate {
                using (var f = new FolderBrowserDialog { Description = "A folder for the backup, outside the game's", ShowNewFolderButton = true })
                    return f.ShowDialog(this) == DialogResult.OK ? f.SelectedPath : null;
            }, words => MessageBox.Show(this, words, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information),
            delegate {
                if (making != null && making.Stop) throw new SaveBackup.Cancelled();
                SaveSlots.CheckClosed(dir);
            }, delegate(Action<Action<int>> work) {
                using (making = new BackupForm(work)) {
                    Exception error;
                    try { making.ShowDialog(this); } finally { error = making.Error; }
                    making = null;
                    if (error != null) System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(error).Throw();
                }
            });
        } catch (SaveBackup.Cancelled) { return false; }
        catch (Exception ex) {
            MessageBox.Show(this, "The backup was not made, so nothing was changed:\n\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return false;
        }
    }
    BackupForm making;

    protected override void OnHandleCreated(EventArgs e) {
        base.OnHandleCreated(e);
        try { int round = 2; DwmSetWindowAttribute(Handle, 33, ref round, 4); } catch { }   // (Windows 11: rounded corners)
    }

    // The Randomizer page's list of settings: what of it shows (down to the seed's buttons), how far it is scrolled, its
    // whole height. A row is shown, lit and pressed only inside the view.
    // (Willow Woods: on the Randomizer page the list starts under its bar, the search box and the presets)
    const float RandoTop = 150;
    const float CosmeticTop = 104;   // (the Cosmetics page's list: its view's top, whatever page is shown now)
    // (Willow Woods: the Archipelago bar under the Randomizer page's list, ApBarTop to the seed's buttons: the list ends over it)
    const float ApBarTop = 494;
    RectangleF RandoView { get { return PageNow == RandoPage ? new RectangleF(LeftW + 1, RandoTop, W - LeftW - 2, ApBarTop - 4 - RandoTop)
                                                             : new RectangleF(LeftW + 1, CosmeticTop, W - LeftW - 2, 534 - CosmeticTop); } }
    float randoScroll, randoHeight;
    float cosmeticScroll, cosmeticHeight;   // (the Cosmetics page's list, the same way)
    bool InView(Widget w, PointF p) { return !w.Scrolls || RandoView.Contains(p); }
    /// (--page-shot) a page shown with these choices ("key=index"), scrolled: the settings are set here only, never saved
    public void PageShot(int page, float scroll, string[] sets) {
        foreach (string one in sets) {
            int eq = one.IndexOf('=');
            if (eq > 0 && settings.ContainsKey(one.Substring(0, eq))) settings[one.Substring(0, eq)].Set(int.Parse(one.Substring(eq + 1)), false);
        }
        ShowPage(page);
        if (page == RandoPage) { LayoutRando(); ScrollRando(scroll); }
        Invalidate();
    }
    void ScrollRando(float by) {
        randoScroll = Math.Max(0, Math.Min(randoScroll + by, Math.Max(0, randoHeight - RandoView.Height)));
        foreach (var w in widgets) if (w.Scrolls && w.Page == RandoPage) w.R.Y = w.HomeY - randoScroll;
    }
    void ScrollCosmetics(float by) {
        cosmeticScroll = Math.Max(0, Math.Min(cosmeticScroll + by, Math.Max(0, cosmeticHeight - RandoView.Height)));
        foreach (var w in widgets) if (w.Scrolls && w.Page == CosmeticPage) w.R.Y = w.HomeY - cosmeticScroll;
    }

    void AddSelectors(object[][] rows, int page, float x0, float colW, Dictionary<string, Selector> into = null, int pitch = 70, int height = 62, bool scrolls = false, int first = 0) {
        int place = first;   // (first: the place of the rows' first, counted from the page's first)
        for (int i = 0; i < rows.Length; i++) {
            var row = rows[i];
            bool hidden = RandoHidden.Contains((string)row[0]);   // (kept, for a seed's ID, and on no page)
            int col = place % 2, line = place / 2;
            if (!hidden) place++;
            var s = new Selector { Key = (string)row[0], Label = (string)row[1], Items = (string[])row[2], Values = (int[])row[3], HelpText = (string)row[4],
                                   Page = hidden ? NoPage : page, R = new RectangleF(x0 + col * (colW + 14), 112 + line * pitch, colW, height),
                                   Scrolls = scrolls, HomeY = 112 + line * pitch };
            if (RandoNotYet.ContainsKey(s.Key)) s.Limit = RandoNotYet[s.Key];
            if (into == null) { s.Changed = OnSetting; settings[s.Key] = s; }
            else { s.Changed = OnCosmetic; into[s.Key] = s; }
            widgets.Add(s);
        }
    }

    // (Willow Woods) the Randomizer page. Every setting's own selector is made, as before (settings[key]: what is saved and
    // what a seed's ID holds), but the page shows RandoLayout's sections: a heading, then rows, a row being a setting's own
    // selector or a pair of them side by side (RandoDuo, DuoSelector).
    // (the page's sections as made: each heading and its rows, in order; LayoutRando places the ones the search leaves)
    readonly List<KeyValuePair<Heading, List<Selector>>> randoSections = new List<KeyValuePair<Heading, List<Selector>>>();
    readonly Dictionary<Selector, SubHeading> randoGroups = new Dictionary<Selector, SubHeading>();   // (a group's first row: its name, over it)
    float randoX0, randoColW;
    TextBox randoSearch;
    void BuildRandoPage(float x0, float colW) {
        randoX0 = x0; randoColW = colW;
        foreach (var row in RandoRows) {
            var s = new Selector { Key = (string)row[0], Label = (string)row[1], Items = (string[])row[2], Values = (int[])row[3],
                                   HelpText = (string)row[4], Page = NoPage };
            if (RandoNotYet.ContainsKey(s.Key)) s.Limit = RandoNotYet[s.Key];
            s.Changed = OnSetting; settings[s.Key] = s; widgets.Add(s);
        }
        // (dimmed while Chests is Off: RandoLayout.NeedsChests)
        foreach (string key in RandoLayout.NeedsChests)
            if (settings.ContainsKey(key)) settings[key].Off = () => settings.ContainsKey("rando_chests") && settings["rando_chests"].Value == 0;
        foreach (var section in RandoLayout.Sections) {
            var head = new Heading { Text = section.Title, Sub = section.Sub, Accent = section.Accent, Page = RandoPage, Scrolls = true,
                                     DotKey = randoSections.Count == 0 };
            widgets.Add(head);
            var rows = new List<Selector>();
            SubHeading group = null;
            foreach (string entry in section.Rows) {
                if (entry.StartsWith("-")) {   // (a group's name: over the next row)
                    group = new SubHeading { Text = entry.Substring(1), Page = NoPage, Scrolls = true };
                    widgets.Add(group);
                    continue;
                }
                Selector s;
                var duo = RandoLayout.Duo(entry);
                if (duo != null) {
                    Selector a = settings[duo.A.Key], b = settings[duo.B.Key];
                    var items = new List<string>(a.Items); items.AddRange(b.Items);
                    Color sa = RandoLayout.Status(duo.A.Key), sb = RandoLayout.Status(duo.B.Key);
                    s = new DuoSelector { Key = "duo_" + duo.Id, Label = duo.Label, Items = items.ToArray(), Values = new[] { 0 }, HelpText = duo.Help,
                                          SA = a, SB = b, D = duo,
                                          Status = sa == RandoLayout.Experimental || sb == RandoLayout.Experimental ? RandoLayout.Experimental :
                                                   sa == RandoLayout.ShouldWork || sb == RandoLayout.ShouldWork ? RandoLayout.ShouldWork : RandoLayout.Tested };
                    widgets.Add(s);
                } else { s = settings[entry]; s.Status = RandoLayout.Status(entry); }
                s.Scrolls = true;
                rows.Add(s);
                if (group != null) { randoGroups[s] = group; group = null; }
            }
            randoSections.Add(new KeyValuePair<Heading, List<Selector>>(head, rows));
        }
        // (the bar over the list: a search box, and the presets)
        randoSearch = new TextBox { Location = new Point((int)x0, 110), Size = new Size(236, 26), BorderStyle = BorderStyle.FixedSingle,
                                    BackColor = Theme.Card, ForeColor = Theme.Text, Font = new Font("Segoe UI", 10.5f), Visible = false };
        randoSearch.TextChanged += (o, e) => { LayoutRando(); Invalidate(); };
        Controls.Add(randoSearch);
        randoSearch.HandleCreated += (o, e) => SendMessage(randoSearch.Handle, 0x1501, (IntPtr)1, "Search settings...");   // (EM_SETCUEBANNER)
        string[] presetNames = { "Beginner", "Standard", "Everything" };
        float px = x0 + 2 * colW + 14;
        for (int i = presetNames.Length - 1; i >= 0; i--) {
            float w = i == 2 ? 112 : 100;
            px -= w;
            int at = i + 1;
            widgets.Add(new Btn { Text = presetNames[i], R = new RectangleF(px, 106, w, 34), Page = RandoPage, Font = Theme.Label, Click = () => ApplyRandoPreset(at) });
            px -= 8;
        }
        randoPresetsX = px;
        LayoutRando();
    }
    float randoPresetsX;
    [System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)]
    static extern IntPtr SendMessage(IntPtr h, int msg, IntPtr w, string l);

    // (a row the search finds: its name or its choices; with none of those found anywhere, its words too (loose))
    static bool Matches(Selector s, string q, bool loose) {
        if (q.Length == 0) return true;
        var c = StringComparison.OrdinalIgnoreCase;
        if (s.Label.IndexOf(q, c) >= 0 || (loose && (s.HelpText ?? "").IndexOf(q, c) >= 0)) return true;
        foreach (string item in s.Items) if (item.IndexOf(q, c) >= 0) return true;
        return false;
    }
    int randoShown;   // (how many rows the search leaves: none, and the page says so)
    void LayoutRando() {
        string q = randoSearch != null ? randoSearch.Text.Trim() : "";
        float y = RandoTop + 8;
        randoShown = 0;
        bool loose = !randoSections.Exists(sec => sec.Value.Exists(s => Matches(s, q, false)));
        foreach (var group in randoGroups.Values) group.Page = NoPage;   // (shown below, over their rows, when nothing is searched)
        foreach (var section in randoSections) {
            var shown = section.Value.FindAll(s => Matches(s, q, loose));
            foreach (var s in section.Value) s.Page = NoPage;
            var head = section.Key;
            head.Page = shown.Count > 0 ? RandoPage : NoPage;
            if (shown.Count == 0) continue;
            head.R = new RectangleF(randoX0, y, randoColW * 2 + 14, 28); head.HomeY = y;
            y += 34;
            int col = 0;   // (a single row takes a column; a pair (DuoSelector) the whole width, on a line of its own)
            foreach (var s in shown) {
                bool wide = s is DuoSelector;
                SubHeading group;
                if (q.Length == 0 && randoGroups.TryGetValue(s, out group)) {   // (a group starts on a line of its own, under its name)
                    if (col == 1) { y += 47; col = 0; }
                    group.Page = RandoPage; group.R = new RectangleF(randoX0, y + 2, randoColW * 2 + 14, 22); group.HomeY = y + 2;
                    y += 26;
                }
                if (wide && col == 1) { y += 47; col = 0; }
                s.Page = RandoPage; s.HomeY = y;
                s.R = new RectangleF(randoX0 + col * (randoColW + 14), y, wide ? randoColW * 2 + 14 : randoColW, 45);
                if (wide || col == 1) { y += 47; col = 0; } else col = 1;
            }
            if (col == 1) y += 47;
            randoShown += shown.Count;
            y += 12;
        }
        randoHeight = y - 14 - RandoTop;
        randoScroll = 0;
        ScrollRando(0);
    }

    // (a preset: every setting to its choice in RandoSeedForm's presets, clamped to what the row offers; the experimental
    //  settings stay off; the randomizer on)
    void ApplyRandoPreset(int p) {
        string[] names = { "", "Beginner", "Standard", "Everything" };
        if (MessageBox.Show(this, "Set every randomizer setting to the " + names[p] + " preset?\n\nYour current choices on this page are replaced; " +
                            "the settings that do not work yet are left off. You can change any of them after.", Fork.Name,
                            MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
        var experimental = new HashSet<string>(RandoLayout.NotYetKeys);
        loading = true;
        foreach (var row in RandoRows) {
            string key = (string)row[0];
            if (key == "rando_on") continue;
            int want;
            if (experimental.Contains(key) || !RandoSeedForm.Presets[p].TryGetValue(key, out want)) want = 0;
            settings[key].Set(want, false);
        }
        settings["rando_on"].Set(1, false);
        loading = false;
        OnSetting(settings["rando_on"]);
        Invalidate();
    }

    // (a merged row chosen: each setting under it set, then saved as a row of its own would be)
    // (Willow Woods) the Cosmetics page: colours, shields' looks, and the characters' looks, which mostly do not work yet,
    // behind a switch of their own. Off sets them all back to their own looks; the switch is the launcher's only (on at
    // start when any of them is set).
    Selector modelsSwitch;
    readonly HashSet<string> pendingSwatches = new HashSet<string>();
    readonly List<Selector> modelRows = new List<Selector>();
    float cosmeticsBase;   // (the list's height without the characters' rows)
    // (the owner, 2026-12-03: the characters' looks hidden until they work; true shows them again)
    const bool ShowModelSwaps = false;
    void BuildCosmeticPage(float x0, float colW) {
        float y = 112;
        y = CosmeticSection(x0, colW, y, "COLOURS", "tunics, hearts, magic, shields and swords", Theme.Cyan, CosmeticRows);
        y = CosmeticSection(x0, colW, y, "SHIELDS", "one shield shown as another", Theme.Cyan, ShieldRows);
        float beforeModels = y;
        widgets.Add(new Heading { Text = "EXPERIMENTAL", Sub = "the characters' looks: most of them do not work yet", Accent = RandoLayout.Experimental,
                                  Page = ShowModelSwaps ? CosmeticPage : NoPage, Scrolls = true, R = new RectangleF(x0, y, colW * 2 + 14, 28), HomeY = y });
        y += 34;
        modelsSwitch = new Selector { Key = "models_experimental", Label = "Character model swaps", Items = new[] { "Off", "On" }, Values = new[] { 0, 1 },
                                      HelpText = "Shows Link, Zelda, Malon and the others as other characters. Experimental: most swaps do not work yet and can look broken. Off puts every character back to its own look.",
                                      Page = ShowModelSwaps ? CosmeticPage : NoPage, Scrolls = true, HomeY = y, R = new RectangleF(x0, y, colW, 45) };
        modelsSwitch.Changed = s => { ShowModels(); if (!loading && s.Index == 0) { foreach (var m in modelRows) m.Set(0, false); SaveCosmetics(); } };
        widgets.Add(modelsSwitch);
        y += 47;
        cosmeticsBase = ShowModelSwaps ? y - 2 : beforeModels - 2;   // (hidden: the page ends after Shields)
        AddSelectors(CharacterRows, CosmeticPage, x0, colW, cosmetics, 47, 45, true);
        for (int i = 0; i < CharacterRows.Length; i++) {
            var s = cosmetics[(string)CharacterRows[i][0]];
            float ry = y + i / 2 * 47;
            s.HomeY = ry; s.R = new RectangleF(x0 + i % 2 * (colW + 14), ry, colW, 45);
            modelRows.Add(s);
        }
        ShowModels();
    }
    float CosmeticSection(float x0, float colW, float y, string title, string sub, Color accent, object[][] rows) {
        foreach (var row in rows) if (row[2] == (object)TunicColours) pendingSwatches.Add((string)row[0]);
        widgets.Add(new Heading { Text = title, Sub = sub, Accent = accent, Page = CosmeticPage, Scrolls = true,
                                  R = new RectangleF(x0, y, colW * 2 + 14, 28), HomeY = y });
        y += 34;
        AddSelectors(rows, CosmeticPage, x0, colW, cosmetics, 47, 45, true);
        for (int i = 0; i < rows.Length; i++) {
            var s = cosmetics[(string)rows[i][0]];
            if (pendingSwatches.Contains(s.Key)) s.Swatches = TunicSwatches;
            float ry = y + i / 2 * 47;
            s.HomeY = ry; s.R = new RectangleF(x0 + i % 2 * (colW + 14), ry, colW, 45);
        }
        return y + (rows.Length + 1) / 2 * 47 + 12;
    }
    void ShowModels() {
        bool on = ShowModelSwaps && modelsSwitch.Index == 1;
        foreach (var s in modelRows) s.Page = on ? CosmeticPage : NoPage;
        // (from the Cosmetics view's own top: made at the start, RandoView was the Randomizer page's, 46 lower, and the list
        //  stopped 46 short, the Experimental heading's switch out of reach, the owner, 2026-11-23)
        cosmeticHeight = (on ? cosmeticsBase + (modelRows.Count + 1) / 2 * 47 : cosmeticsBase) - CosmeticTop;
        ScrollCosmetics(0);
    }

    Bubble NewBubble() {
        return new Bubble { X = (float)(rnd.NextDouble() * LeftW), Y = H + 10 + (float)(rnd.NextDouble() * 60), R = 1f + (float)(rnd.NextDouble() * 2.6),
                            V = 0.25f + (float)(rnd.NextDouble() * 0.55), P = (float)(rnd.NextDouble() * 6.28) };
    }

    public bool MouseIn(RectangleF r) { return r.Contains(mouse); }

    // (Mako 4.1) the tab a page belongs to: More's pages light More (3)
    public int TabPage(int page) { return page == 0 || page == 4 || page == 5 || page == 6 || page == 8 ? 3 : page; }
    public void ShowPage(int k) {
        if (k == 6) k = 0;   // (the old Master Quest page)
        if (k == PageNow && pageFade >= 1 && tabW > 0) return;
        if (k == 7 && k != PageNow && !ModBusy) RefreshMods();
        PageNow = k; pageFade = 0;
        if (randoSearch != null) randoSearch.Visible = k == RandoPage;
    }

    // ---- animation ----
    void Step() {
        float dt = 1 / 60f;
        Time = (float)clock.Elapsed.TotalSeconds;
        foreach (var w in widgets) {
            bool visible = (w.Page < 0 && w.HideOn != PageNow && w.HideOn2 != PageNow) || w.Page == PageNow;
            float target = visible && w.Enabled && w.R.Contains(mouse) && InView(w, mouse) ? 1 : 0;
            w.Hover += (target - w.Hover) * 0.22f;
            w.Tick();
        }
        var t = tabs.Find(x => x.Index == TabPage(PageNow)).R;
        tabX += (t.X - tabX) * 0.2f; tabW += (t.Width - tabW) * 0.2f;
        pageFade = Math.Min(1, pageFade + dt * 5);
        for (int i = 0; i < bubbles.Length; i++) {
            bubbles[i].Y -= bubbles[i].V;
            if (bubbles[i].Y < -10) bubbles[i] = NewBubble();
        }
        // (the help line: the hovered setting's explanation)
        string want = null;
        foreach (var w in widgets) if ((w.Page == PageNow) && w.Help != null && w.R.Contains(mouse) && InView(w, mouse)) want = w.Help;
        if (busyLine != null) want = busyLine;
        if (want != null && want != helpShown) { helpShown = want; helpFade = 0; }
        helpFade = want != null ? Math.Min(1, helpFade + dt * 6) : Math.Max(0, helpFade - dt * 3);
        if (WindowState != FormWindowState.Minimized) Invalidate();
    }

    // ---- painting ----
    void MakeBackdrop() {
        backdrop = new Bitmap(W, H);
        using (var g = Graphics.FromImage(backdrop)) {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (var b = new LinearGradientBrush(new Rectangle(0, 0, W, H), Theme.Bg1, Theme.Bg0, 60f)) g.FillRectangle(b, 0, 0, W, H);
            // (the left panel: deeper, with a blue light from below)
            var left = new RectangleF(0, 0, LeftW, H);
            using (var b = new LinearGradientBrush(left, Color.FromArgb(15, 24, 11), Color.FromArgb(8, 14, 6), LinearGradientMode.Vertical)) g.FillRectangle(b, left);
            using (var p = new GraphicsPath()) {
                p.AddEllipse(-160, H - 300, LeftW + 320, 520);
                using (var pb = new PathGradientBrush(p) { CenterColor = Color.FromArgb(70, 115, 204, 78), SurroundColors = new[] { Color.FromArgb(0, 115, 204, 78) } })
                    g.FillPath(pb, p);
            }
            using (var p = new GraphicsPath()) {
                p.AddEllipse(LeftW + 200, -260, 700, 520);
                using (var pb = new PathGradientBrush(p) { CenterColor = Color.FromArgb(26, 144, 204, 92), SurroundColors = new[] { Color.FromArgb(0, 144, 204, 92) } })
                    g.FillPath(pb, p);
            }
            using (var pen = new Pen(Color.FromArgb(28, 152, 204, 128), 1f)) g.DrawLine(pen, LeftW, 0, LeftW, H);
            using (var pen = new Pen(Color.FromArgb(40, 152, 204, 128), 1f)) g.DrawRectangle(pen, 0, 0, W - 1, H - 1);
        }
    }

    protected override void OnPaint(PaintEventArgs e) {
        var g = e.Graphics;
        if (backdrop == null) MakeBackdrop();
        g.DrawImageUnscaled(backdrop, 0, 0);
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        g.PixelOffsetMode = PixelOffsetMode.HighQuality;

        PaintLeft(g);
        // (title)
        using (var b = new SolidBrush(Theme.A(Theme.Dim, 160))) Theme.Spaced(g, "WILLOW WOODS LAUNCHER", Theme.Caps, b, LeftW + (W - LeftW) / 2f, 13, 4);

        // (tabs underline and the page)
        if (PageNow == 6) PaintMqScene(g);
        using (var b = new LinearGradientBrush(new RectangleF(tabX, 88, Math.Max(1, tabW), 3), PageNow == 6 ? Color.FromArgb(196, 150, 70) : Theme.Blue,
                                               PageNow == 6 ? Color.FromArgb(232, 196, 128) : Theme.Cyan, 0f))
            using (var p = Theme.Round(new RectangleF(tabX + 10, 88, Math.Max(1, tabW - 20), 3), 1.5f)) g.FillPath(b, p);
        using (var pen = new Pen(Color.FromArgb(24, 152, 204, 128))) g.DrawLine(pen, LeftW + 36, 92, W - 36, 92);

        var state = g.Save();
        float slide = (1 - Ease(pageFade)) * 14;
        g.TranslateTransform(0, slide);
        foreach (var w in widgets) {
            if (w.Page < 0 || w.Page != PageNow) continue;
            if (!w.Scrolls) { w.Paint(g, this); continue; }
            if (!w.R.IntersectsWith(RandoView)) continue;
            var whole = g.Save();   // (a row of the list: cut off at the view's edges)
            g.SetClip(RandoView, CombineMode.Intersect);
            w.Paint(g, this);
            g.Restore(whole);
        }
        g.Restore(state);
        float listScroll = PageNow == CosmeticPage ? cosmeticScroll : randoScroll, listHeight = PageNow == CosmeticPage ? cosmeticHeight : randoHeight;
        if ((PageNow == RandoPage || PageNow == CosmeticPage) && listHeight > RandoView.Height) {   // (the list goes on under the view, or over it: a fade at that edge, and a bar at the right)
            float x = LeftW + 36, w = W - LeftW - 72, more = listHeight - RandoView.Height;
            if (listScroll < more - 1)
                using (var b = new LinearGradientBrush(new RectangleF(x, RandoView.Bottom - 24, w, 25), Theme.A(Theme.Bg1, 0), Theme.A(Theme.Bg1, 235), LinearGradientMode.Vertical))
                    g.FillRectangle(b, x, RandoView.Bottom - 24, w, 24);
            if (listScroll > 1)
                using (var b = new LinearGradientBrush(new RectangleF(x, RandoView.Y - 1, w, 19), Theme.A(Theme.Bg1, 235), Theme.A(Theme.Bg1, 0), LinearGradientMode.Vertical))
                    g.FillRectangle(b, x, RandoView.Y, w, 18);
            float track = RandoView.Height - 16, bar = Math.Max(30, track * RandoView.Height / listHeight);
            using (var b = new SolidBrush(Theme.A(Theme.Cyan, 110)))
            using (var p = Theme.Round(new RectangleF(W - 30, RandoView.Y + 8 + (track - bar) * listScroll / more, 4, bar), 2)) g.FillPath(b, p);
        }
        if (pageFade < 1)   // (the page fading in: a veil of the background over it)
            using (var b = new SolidBrush(Theme.A(Theme.Bg1, (int)(255 * (1 - Ease(pageFade)))))) g.FillRectangle(b, LeftW + 1, 100, W - LeftW - 2, 496);
        PaintPageExtras(g);

        // (help line: as tall as its words, growing up over the list, its bottom just above the slow-start note; it once
        //  held two lines, and a longer description was cut off with the faint line under it showing through)
        if (helpFade > 0.01f) {
            float tw = W - LeftW - 72 - 40;
            float th = g.MeasureString(helpShown ?? "", Theme.Small, (int)tw).Height;
            bool slowNote = PageNow == RandoPage || PageNow == CosmeticPage;   // (PaintSlowStart's note at 610: down to it; else as before)
            float bottom = slowNote ? 604 : 594;
            float h = Math.Min(Math.Max(slowNote ? 68 : 46, th + 16), bottom - RandoTop);   // (68: over the whole of the seed's and Randomize all's buttons)
            var r = new RectangleF(LeftW + 36, bottom - h, W - LeftW - 72, h);
            float dotY = r.Y + Math.Max(8, (h - th) / 2) + Theme.Small.GetHeight(g) / 2;   // (by the first line)
            // (over what the page has there, the Randomizer page's seed buttons: the words were read through them)
            using (var p = Theme.Round(r, 10)) using (var b = new SolidBrush(Theme.A(Theme.Bg1, (int)(255 * helpFade)))) g.FillPath(b, p);
            using (var p = Theme.Round(r, 10)) using (var b = new SolidBrush(Theme.A(Theme.Blue, (int)(22 * helpFade)))) g.FillPath(b, p);
            using (var b = new SolidBrush(Theme.A(Theme.Cyan, (int)(255 * helpFade)))) g.FillEllipse(b, r.X + 14, dotY - 3, 6, 6);
            Theme.Text_(g, helpShown, Theme.Small, Theme.A(Theme.Text, (int)(230 * helpFade)), new RectangleF(r.X + 30, r.Y, r.Width - 40, r.Height),
                        StringAlignment.Near, StringAlignment.Center);
        }
        foreach (var w in widgets) if (w.Page < 0 && w.HideOn != PageNow && w.HideOn2 != PageNow) w.Paint(g, this);
    }

    static float Ease(float t) { t = Math.Max(0, Math.Min(1, t)); return 1 - (1 - t) * (1 - t) * (1 - t); }

    void PaintLeft(Graphics g) {
        float t = Time;
        // (bubbles)
        foreach (var b in bubbles) {
            float x = b.X + (float)Math.Sin(t * 0.8 + b.P) * 6;
            int a = (int)(40 + 50 * Math.Sin(t + b.P) * Math.Sin(t + b.P));
            using (var pen = new Pen(Color.FromArgb(Math.Min(255, a), 206, 232, 128), 1f)) g.DrawEllipse(pen, x, b.Y, b.R * 2, b.R * 2);
        }
        // (light streaks sweeping like the logo's, slowly drifting)
        var clip0 = g.Save(); g.SetClip(new RectangleF(0, 0, LeftW, H));
        for (int i = 0; i < 3; i++) {
            float ph = t * 0.35f + i * 2.1f;
            float y0 = 330 + i * 70 + (float)Math.Sin(ph) * 16;
            var p0 = new PointF(-40, y0 + 120); var p1 = new PointF(120, y0 - 10); var p2 = new PointF(280, y0 - 60); var p3 = new PointF(LeftW + 40, y0 - 70 - i * 10);
            float shine = (float)((t * 0.22 + i * 0.37) % 1.0);
            using (var br = new LinearGradientBrush(new RectangleF(-40, 0, LeftW + 80, 10), Color.Transparent, Color.Transparent, 0f)) {
                var blend = new ColorBlend(4);
                int a = 34 - i * 8;
                blend.Colors = new[] { Color.FromArgb(0, Theme.Cyan), Color.FromArgb(a, Theme.Blue), Color.FromArgb(a * 3, Theme.Cyan), Color.FromArgb(0, Theme.Cyan) };
                blend.Positions = new[] { 0f, Math.Max(0.01f, shine * 0.9f), Math.Min(0.98f, shine * 0.9f + 0.08f), 1f };
                br.InterpolationColors = blend;
                using (var pen = new Pen(br, 2.2f - i * 0.5f)) g.DrawBezier(pen, p0, p1, p2, p3);
            }
        }
        g.Restore(clip0);
        // (the logo with a soft glow behind it, breathing)
        var lr = new RectangleF(40, 56, 320, 320f * 400 / 680);   // (Willow Woods: the tree, launcher/make_tree_logo.py)
        if (logo != null) lr.Height = lr.Width * logo.Height / logo.Width;
        float pulse = 0.5f + 0.5f * (float)Math.Sin(t * 1.4);
        using (var p = new GraphicsPath()) {
            var gr = RectangleF.Inflate(lr, 10, 26);
            p.AddEllipse(gr);
            using (var pb = new PathGradientBrush(p) { CenterColor = Color.FromArgb((int)(40 + 30 * pulse), 96, 168, 60), SurroundColors = new[] { Color.FromArgb(0, 96, 168, 60) } })
                g.FillPath(pb, p);
        }
        if (logo != null) {
            float bob = (float)Math.Sin(t * 1.1) * 3;
            g.DrawImage(logo, lr.X, lr.Y + bob, lr.Width, lr.Height);
        }
        // (wordmark)
        float my = lr.Bottom + 16;
        var MarkFont = Fork.Name.Length > 10 ? Theme.MarkSmall : Theme.Mark;
        using (var b = new LinearGradientBrush(new RectangleF(0, my, LeftW, 60), Color.White, Color.FromArgb(204, 240, 185), LinearGradientMode.Vertical))
            Theme.Spaced(g, Fork.Name.ToUpperInvariant(), MarkFont, b, LeftW / 2f, my + (52f - MarkFont.Size) / 2, 3);
        using (var b = new SolidBrush(Theme.Dim)) Theme.Spaced(g, "OCARINA OF TIME  ·  PC", Theme.Caps, b, LeftW / 2f, my + 66, 3.5f);
        // (version pill)
        string v = Fork.Me(Installed());
        var vs = g.MeasureString(v, Theme.Small);
        var pill = new RectangleF(LeftW / 2f - vs.Width / 2 - 12, my + 90, vs.Width + 24, 22);
        using (var p = Theme.Round(pill, 11)) {
            using (var b = new SolidBrush(Theme.A(Theme.Blue, 34))) g.FillPath(b, p);
            using (var pen = new Pen(Theme.A(Theme.Blue, 120))) g.DrawPath(pen, p);
        }
        Theme.Text_(g, v, Theme.Small, Theme.Cyan, pill, StringAlignment.Center, StringAlignment.Center);

        // (update card)
        var card = new RectangleF(32, 398, 336, 94);
        using (var p = Theme.Round(card, 14)) {
            using (var b = new SolidBrush(Color.FromArgb(200, 23, 36, 17))) g.FillPath(b, p);
            using (var pen = new Pen(Theme.Line)) g.DrawPath(pen, p);
        }
        float dp = 0.5f + 0.5f * (float)Math.Sin(t * 3);
        using (var b = new SolidBrush(Theme.A(updDot, (int)(60 * dp)))) g.FillEllipse(b, card.X + 14, card.Y + 16, 16, 16);
        using (var b = new SolidBrush(updDot)) g.FillEllipse(b, card.X + 18, card.Y + 20, 8, 8);
        Theme.Text_(g, updTitle, Theme.Strong, Theme.Text, new RectangleF(card.X + 38, card.Y + 12, card.Width - 50, 22), StringAlignment.Near, StringAlignment.Near);
        Theme.Text_(g, updLine, Theme.Small, Theme.Dim, new RectangleF(card.X + 38, card.Y + 34, card.Width - 50, 18), StringAlignment.Near, StringAlignment.Near);
        if (updProgress >= 0) {
            var bar = new RectangleF(card.X + 16, card.Bottom - 26, card.Width - 32, 8);
            using (var p = Theme.Round(bar, 4)) using (var b = new SolidBrush(Color.FromArgb(46, 66, 38))) g.FillPath(b, p);
            var fill = new RectangleF(bar.X, bar.Y, Math.Max(8, bar.Width * updProgress), bar.Height);
            using (var p = Theme.Round(fill, 4)) using (var b = new LinearGradientBrush(bar, Theme.Blue, Theme.Cyan, 0f)) g.FillPath(b, p);
            updateButton.Enabled = false;
        }
    }

    // (Willow Woods) under the Randomizer and Cosmetics pages: a new seed or a changed look makes the next start longer
    void PaintSlowStart(Graphics g, float x) {
        var r = new RectangleF(x, 610, W - LeftW - 72, 50);
        using (var p = Theme.Round(r, 12)) {
            using (var b = new SolidBrush(Theme.A(Theme.Amber, 26))) g.FillPath(b, p);
            using (var pen = new Pen(Theme.A(Theme.Amber, 150))) g.DrawPath(pen, p);
        }
        using (var b = new SolidBrush(Theme.Amber)) {
            var tri = new[] { new PointF(r.X + 26, r.Y + 13), new PointF(r.X + 37, r.Y + 34), new PointF(r.X + 15, r.Y + 34) };
            g.FillPolygon(b, tri);
        }
        using (var b = new SolidBrush(Theme.Bg0)) {
            g.FillRectangle(b, r.X + 25, r.Y + 19, 2, 8);
            g.FillRectangle(b, r.X + 25, r.Y + 29, 2, 2);
        }
        Theme.Text_(g, "After a new seed or a change on this page, the next start of the game takes longer, sometimes several minutes: the seed and the game's files are written again. Let it finish.",
                    Theme.Small, Theme.Text, new RectangleF(r.X + 48, r.Y + 4, r.Width - 60, r.Height - 8), StringAlignment.Near, StringAlignment.Center);
    }

    void PaintPageExtras(Graphics g) {
        float x = LeftW + 36;
        if (PageNow == 0) PaintRecommended(g, x);
        if (PageNow == 2)
            Theme.Text_(g, "Controls are set in game: press Insert or F1 for the menu.", Theme.Small, Theme.Faint, new RectangleF(x, 112 + (GameRows.Length + 3) / 2 * 70 + 6, 500, 20),
                        StringAlignment.Near, StringAlignment.Near);
        if (PageNow == RandoPage) {   // (the randomizer: the search's result, and what the page does not do yet)
            Theme.Text_(g, "PRESETS", Theme.Label, Theme.Dim, new RectangleF(randoPresetsX - 70, 106, 64, 34), StringAlignment.Far, StringAlignment.Center);
            if (randoShown == 0)
                Theme.Text_(g, "No setting matches \"" + randoSearch.Text.Trim() + "\".", Theme.Body, Theme.Dim, new RectangleF(x, RandoTop + 20, 500, 24),
                            StringAlignment.Near, StringAlignment.Near);
        }
        // (only when the next start will be slow: a new seed or changes not played yet, as Continue says. It showed always,
        //  and said what Continue and the line under the seed said: the owner's tidy-up, 2026-12-03, point 3)
        if ((PageNow == RandoPage || PageNow == CosmeticPage) && PlayStamp() != PlayedStamp()) PaintSlowStart(g, x);
        if (PageNow == CosmeticPage)
            Theme.Text_(g, "Written when Play is pressed (about half a minute after a change). The equipment menu's pictures keep the game's own.",
                        Theme.Small, Theme.Faint, new RectangleF(x + 172, 540, W - LeftW - 72 - 172, 40), StringAlignment.Near, StringAlignment.Near);
        if (PageNow == 3)
            Theme.Text_(g, "Read by the game when it starts.", Theme.Small, Theme.Faint, new RectangleF(x, 150 + Fixes.Length * FixPitch, 500, 20),
                        StringAlignment.Near, StringAlignment.Near);
        if (PageNow == 4) PaintFsr(g, x);
        if (PageNow == 6) PaintMasterQuest(g, x);
        if (PageNow == 7) PaintMods(g, x);
        if (PageNow == 8) PaintFiles(g, x);
        if (PageNow == 5) {
            var r = new RectangleF(x, 150, W - LeftW - 72, 340);
            using (var p = Theme.Round(r, 14)) {
                using (var b = new SolidBrush(Theme.Card)) g.FillPath(b, p);
                using (var pen = new Pen(Theme.Line)) g.DrawPath(pen, p);
            }
            Theme.Text_(g, "Willow Woods", Theme.Pick(26f, FontStyle.Bold, "Bahnschrift", "Segoe UI"), Color.White, new RectangleF(r.X + 24, r.Y + 20, 400, 34), StringAlignment.Near, StringAlignment.Near);
            Theme.Text_(g, Fork.Me(Installed()) + "  ·  a randomizer built on Mako by sharkiix", Theme.Body, Theme.Cyan, new RectangleF(r.X + 24, r.Y + 58, 500, 22), StringAlignment.Near, StringAlignment.Near);
            Theme.Text_(g,
                "A randomizer for the native PC version of The Legend of Zelda: Ocarina of Time: every seed shuffles where the items " +
                "are, with logic that keeps the game beatable, and a Tracker in the game's menu.\n\n" +
                "Willow Woods is built on Mako by sharkiix, itself based on Hookshot, the open-source recompilation project, and is " +
                "free software under the GNU GPL version 3. It contains no game data: you need your own copy of the game.\n\n" +
                "Thanks to the Mako and Hookshot authors, the other ports whose fixes it takes, and everyone who tests and reports.",
                Theme.Body, Theme.Text, new RectangleF(r.X + 24, r.Y + 96, r.Width - 48, r.Height - 110), StringAlignment.Near, StringAlignment.Near);
        }
    }

    void PaintFiles(Graphics g, float x) {
        float cw = W - LeftW - 72, fw = (cw - 14) / 2;
        for (int i = 0, at = 0; i < FileRows.Length; i++) {
            if ((i == 2 && !MasterQuestOn) || i == SendLogsRow) continue;   // (Master Quest saves: no button; Send logs: none in Willow Woods)
            Theme.Text_(g, FileRows[i][1], Theme.Small, Theme.Dim, new RectangleF(x + at % 2 * (fw + 14) + 4, 150 + at / 2 * 112 + 50, fw - 8, 54),
                        StringAlignment.Near, StringAlignment.Near);
            at++;
        }
    }

    // (Mako) the Master Quest page's backdrop: dark, a little warm light behind the logo. Still, drawn once
    Bitmap mqBack;
    void PaintMqScene(Graphics g) {
        var area = new RectangleF(LeftW + 1, 96, W - LeftW - 1, H - 96);
        if (mqBack == null) {
            mqBack = new Bitmap((int)area.Width, (int)area.Height);
            using (var bg = Graphics.FromImage(mqBack)) {
                bg.SmoothingMode = SmoothingMode.AntiAlias;
                var r = new RectangleF(0, 0, area.Width, area.Height);
                using (var br = new LinearGradientBrush(r, Theme.Bg1, Color.FromArgb(14, 12, 12), LinearGradientMode.Vertical)) bg.FillRectangle(br, r);
                using (var path = new GraphicsPath()) {
                    path.AddEllipse(r.Width / 2 - 260, 0, 520, 340);
                    using (var pb = new PathGradientBrush(path) { CenterColor = Color.FromArgb(26, 255, 200, 120), SurroundColors = new[] { Color.FromArgb(0, 255, 200, 120) } })
                        bg.FillPath(pb, path);
                }
            }
        }
        g.DrawImageUnscaled(mqBack, (int)area.X, (int)area.Y);
    }

    // (Mako) the Master Quest page: the logo the build made from the player's files, the line under it
    void PaintMasterQuest(Graphics g, float x) {
        float cw = W - LeftW - 72, mid = x + cw / 2;
        var lr = new RectangleF(mid - 208, 100, 416, 320);
        if (mqLogo != null) {   // (its own proportions, centred in that space)
            float lw = Math.Min(416f, 300f * mqLogo.Width / mqLogo.Height), lh = lw * mqLogo.Height / mqLogo.Width;
            lr = new RectangleF(mid - lw / 2, 100 + (310 - lh) / 2, lw, lh);
        }
        if (mqLogo != null) {
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            g.DrawImage(mqLogo, lr);
        } else {
            using (var b = new SolidBrush(Color.FromArgb(232, 196, 128)))
                Theme.Spaced(g, "MASTER QUEST", Theme.Pick(30f, FontStyle.Bold, "Constantia", "Georgia"), b, mid, lr.Y + 120, 4);
            Theme.Text_(g, "The logo appears once the game is built with this version.", Theme.Small, Theme.Faint,
                        new RectangleF(x, lr.Y + 176, cw, 20), StringAlignment.Center, StringAlignment.Center);
        }
        Theme.Text_(g, "Enemies hit harder. Master Quest keeps its own saves, apart from the normal game's.", Theme.Small, Theme.Dim,
                    new RectangleF(x, 426, cw, 20), StringAlignment.Center, StringAlignment.Center);
        Theme.Text_(g, "DIFFICULTY", Theme.Caps, Theme.Faint, new RectangleF(x, 526, 300, 16), StringAlignment.Near, StringAlignment.Center);
        Theme.Text_(g, "Applies at the next start.", Theme.Small, Theme.Faint, new RectangleF(x, 622, 300, 26), StringAlignment.Near, StringAlignment.Center);
    }

    // ---- (Mako 4.1) mods ----
    public List<ModInfo> ModItems = new List<ModInfo>();
    public bool ModBusy, DropHover;
    public string ModStatus = ""; Color modStatusColor = Theme.Dim;
    public float ModScroll;

    void RefreshMods() {
        try { ModItems = Mods.List(dir); } catch { ModItems = new List<ModInfo>(); }
        float total = ModItems.Count * (ModListW.RowH + ModListW.Gap) - ModListW.Gap;
        ModScroll = Math.Max(0, Math.Min(ModScroll, Math.Max(0, total - 370)));
    }

    void PaintMods(Graphics g, float x) {
        float cw = W - LeftW - 72;
        Theme.Text_(g, "YOUR MODS" + (ModItems.Count > 0 ? "  ·  " + ModItems.Count : ""), Theme.Caps, Theme.Faint, new RectangleF(x, 192, 200, 16), StringAlignment.Near, StringAlignment.Center);
        Theme.Text_(g, "Lower in the list wins when two mods change the same file  ·  applies at the next start", Theme.Small, Theme.Faint,
                    new RectangleF(x + 160, 190, cw - 160, 20), StringAlignment.Far, StringAlignment.Center);
        if (ModStatus.Length > 0 && !ModBusy)
            Theme.Text_(g, ModStatus, Theme.Small, modStatusColor, new RectangleF(x, 208, cw, 18), StringAlignment.Near, StringAlignment.Center);
    }

    bool ModsLocked() {
        if (ModBusy) return true;
        if (GameRunning()) { MessageBox.Show(this, "Close the game first: it reads the mods when it starts.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information); return true; }
        return false;
    }

    void ModsPick() {
        if (ModsLocked()) return;
        using (var d = new OpenFileDialog { Title = "Choose a mod", Filter = "Mods (*.zip; *.7z; *.rar)|*.zip;*.7z;*.rar|All files|*.*", Multiselect = true })
            if (d.ShowDialog(this) == DialogResult.OK) ModsInstall(d.FileNames);
    }

    void ModsInstall(string[] paths) {
        ShowPage(7);
        if (ModsLocked()) return;
        var todo = new List<string>();
        foreach (var p in paths) {
            if (Directory.Exists(p)) todo.Add(p);
            else if (File.Exists(p) && Array.IndexOf(Mods.Kinds, Path.GetExtension(p).ToLowerInvariant()) >= 0) todo.Add(p);
        }
        if (todo.Count == 0) { ModStatus = "That isn't a mod: drop a .zip, .7z or .rar file, or a folder."; modStatusColor = Theme.Amber; return; }
        ModBusy = true;
        new Thread(() => {
            var lines = new List<string>(); bool allOk = true;
            foreach (var p in todo) {
                string shown = Path.GetFileName(p.TrimEnd('\\'));
                BeginInvoke((Action)(() => ModStatus = shown));
                bool ok; lines.Add(Mods.Install(dir, p, out ok)); allOk &= ok;
            }
            BeginInvoke((Action)(() => {
                ModBusy = false;
                ModStatus = string.Join("  ", lines.ToArray()); modStatusColor = allOk ? Theme.Green : Theme.Amber;
                RefreshMods();
                float total = ModItems.Count * (ModListW.RowH + ModListW.Gap) - ModListW.Gap;
                ModScroll = Math.Max(0, total - 370);   // (the new one, at the bottom, in view)
                if (ModStatus.Length > 110) MessageBox.Show(this, string.Join("\n\n", lines.ToArray()), Fork.Name, MessageBoxButtons.OK, allOk ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
            }));
        }) { IsBackground = true }.Start();
    }

    void ModChange(Action<List<ModInfo>> change, string done) {
        if (ModsLocked()) return;
        try {
            var list = Mods.List(dir);
            change(list);
            Mods.Write(dir, list);
            ModStatus = done; modStatusColor = Theme.Dim;
        } catch (Exception e) { ModStatus = "Could not change the mods folder: " + e.Message; modStatusColor = Theme.Amber; }
        RefreshMods();
    }
    public void ModToggle(int i) {
        if (i < 0 || i >= ModItems.Count) return;
        string name = ModItems[i].Name; bool on = !ModItems[i].On;
        ModChange(l => { if (i < l.Count) l[i].On = on; }, name + (on ? " is on." : " is off."));
    }
    public void ModMove(int i, int by) {
        int j = i + by;
        if (i < 0 || j < 0 || i >= ModItems.Count || j >= ModItems.Count) return;
        ModChange(l => { if (j < l.Count) { var m = l[i]; l[i] = l[j]; l[j] = m; } }, "Order changed.");
    }
    public void ModRemove(int i) {
        if (i < 0 || i >= ModItems.Count || ModsLocked()) return;
        string name = ModItems[i].Name, folder = ModItems[i].Folder;
        if (MessageBox.Show(this, "Remove " + name + "?\nIts files go to the Recycle Bin.", Fork.Name, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
        try { Mods.Remove(folder); ModChange(l => { }, name + " removed (in the Recycle Bin)."); }
        catch (Exception e) { ModStatus = "Could not remove " + name + ": " + e.Message; modStatusColor = Theme.Amber; RefreshMods(); }
    }

    // ---- mouse ----
    protected override void OnMouseMove(MouseEventArgs e) {
        mouse = e.Location;
        if (pressed != null && (e.Button & MouseButtons.Left) != 0) pressed.DragTo(e.Location, this);
        Widget w = At(mouse);
        Cursor = w != null ? Cursors.Hand : Cursors.Default;
        base.OnMouseMove(e);
    }
    protected override void OnMouseLeave(EventArgs e) { mouse = new PointF(-1, -1); Cursor = Cursors.Default; base.OnMouseLeave(e); }
    Widget At(PointF p) {
        for (int i = widgets.Count - 1; i >= 0; i--) {
            var w = widgets[i];
            if (((w.Page < 0 && w.HideOn != PageNow && w.HideOn2 != PageNow) || w.Page == PageNow) && w.Hit(p) && InView(w, p)) return w;
        }
        return null;
    }
    protected override void OnMouseDown(MouseEventArgs e) {
        base.OnMouseDown(e);
        if (e.Button != MouseButtons.Left) return;
        pressed = At(e.Location);
        if (pressed != null) pressed.Press(e.Location, this);
        if (pressed == null && e.Y < 40) { ReleaseCapture(); SendMessage(Handle, 0xA1, 2, 0); }   // (drag the window by its top)
    }
    protected override void OnMouseUp(MouseEventArgs e) {
        base.OnMouseUp(e);
        var w = At(e.Location);
        if (w != null && w == pressed && e.Button == MouseButtons.Left) w.Down(e.Location, this);
        if (pressed != null && e.Button == MouseButtons.Left) pressed.Release(this);
        pressed = null;
    }

    public void ShowList(Selector s) {
        var m = new ContextMenuStrip { Renderer = new DarkMenu(), ShowImageMargin = true, Font = new Font("Segoe UI", 10f), BackColor = Color.FromArgb(28, 43, 22) };
        for (int i = 0; i <= s.Last; i++) {   // (not the choices that are not available yet)
            int k = i;
            var it = new ToolStripMenuItem(s.Items[i]) { Checked = i == s.Index, ForeColor = Theme.Text, Padding = new Padding(4, 3, 4, 3) };
            it.Click += (o, e) => s.Set(k, true);
            m.Items.Add(it);
        }
        m.MinimumSize = new Size((int)s.R.Width, 0);
        m.Show(this, new Point((int)s.R.X, (int)s.R.Bottom + 4));
    }

    // ---- settings ----
    Dictionary<string, int> ReadOptions() { return ReadNumbers(optionsPath); }

    // (a file of key=number lines)
    static Dictionary<string, int> ReadNumbers(string path) {
        var d = new Dictionary<string, int>();
        if (!File.Exists(path)) return d;
        foreach (var raw in File.ReadAllLines(path)) {
            int eq = raw.IndexOf('=');
            int v;
            if (eq > 0 && int.TryParse(raw.Substring(eq + 1).Trim(), out v)) d[raw.Substring(0, eq).Trim()] = v;
        }
        return d;
    }

    void SetSetting(string key, int value) {
        Selector s;
        if (!settings.TryGetValue(key, out s)) return;
        if (key == "frame_generation" && value == 1) value = 2;
        if (key == "frame_generation" && value == 2 && IsRedstone()) return;   // (2x stays AMD's when it was)
        int best = 0;
        for (int i = 0; i < s.Values.Length; i++) if (Math.Abs(s.Values[i] - value) < Math.Abs(s.Values[best] - value)) best = i;
        best = Math.Min(best, s.Last);   // (a choice not available yet, from an older file or a pasted ID: the last that is)
        if (s.Index < 0) s.Index = best; else s.Set(best, false);
    }

    bool IsRedstone() { Selector s; return settings.TryGetValue("frame_generation", out s) && s.Index == s.Items.Length - 1; }

    void LoadAll() {
        loading = true;
        var o = ReadOptions();
        // (the game's own defaults where the file has nothing yet: options.ini is written by the game's Insert menu)
        var defaults = new Dictionary<string, int> { { "quality_preset", 0 }, { "output_res", 0 }, { "resolution", 0 }, { "upscaling", 2 }, { "sharpness", 30 },
            { "frame_generation", 0 }, { "frame_pacing", 1 }, { "vsync", 0 }, { "fullscreen", 1 }, { "ultrawide", 0 }, { "handheld_profile", 0 },
            { "fps_counter", 0 }, { "dlss", 0 }, { "frame_rate_cap", 0 }, { "amd_anti-lag_2", 0 }, { "game_speed", 1 }, { "text_speed", 0 }, { "fast_forward", 0 }, { "controller_in_background", 0 },
            { "master_quest_damage", 2 } };
        foreach (var row in RandoRows) defaults[(string)row[0]] = 0;   // (the randomizer: off, every setting the game's own)
        foreach (var kv in defaults) SetSetting(kv.Key, o.ContainsKey(kv.Key) ? o[kv.Key] : kv.Value);
        randoSeed = o.ContainsKey("rando_seed") ? Math.Max(0, o["rando_seed"]) : 0;
        var c = ReadNumbers(cosmeticsPath);
        foreach (var kv in cosmetics) {   // (a colour this launcher does not have: the game's own)
            int v = c.ContainsKey(kv.Key) ? c[kv.Key] : 0;
            kv.Value.Index = Math.Max(0, Array.IndexOf(kv.Value.Values, v));
        }
        var env = ReadEnv();
        foreach (var f in Fixes) {
            string v;
            fixes[f[0]].On = env.TryGetValue(f[0], out v) ? v == f[1] : f[1].Length == 0;
            fixes[f[0]].Snap();
        }
        string vm; int vmb;
        if (vramSlider != null)
            vramSlider.ValueMB = env.TryGetValue("RX_VK_VRAM_MB", out vm) && int.TryParse(vm, out vmb) && vmb > 0
                                     ? Math.Max(vramSlider.MinMB, vmb) : 0;
        // (4.1.1: a cap set past the safe maximum in 4.1 (9.5 GB on a 12 GB card filled it: device lost) comes back to it, saved)
        if (vramSlider != null && vramSlider.ValueMB > vramSlider.MaxMB) { vramSlider.ValueMB = vramSlider.MaxMB; vramTooHigh = true; }
        string rs;
        if (env.TryGetValue("RX_VK_REDSTONE", out rs) && rs == "1" && settings["frame_generation"].Value == 2)
            settings["frame_generation"].Index = settings["frame_generation"].Items.Length - 1;
        string lang = ReadLanguage();
        for (int i = 0; i < Languages.Length; i++) if (string.Equals(Languages[i][0], lang, StringComparison.OrdinalIgnoreCase)) langSel.Index = i;
        if (modelsSwitch != null) { modelsSwitch.Index = modelRows.Exists(m => m.Index > 0) ? 1 : 0; ShowModels(); }
        // (hidden: a swap left on from before goes back to its own look, so nothing hidden stays active)
        if (!ShowModelSwaps && modelRows.Exists(m => m.Index > 0)) { foreach (var m in modelRows) m.Set(0, false); SaveCosmetics(); }
        loading = false;
    }

    void OnSetting(Selector s) {
        if (loading) return;
        loading = true;
        if (s.Key == "quality_preset") ApplyPreset(s.Value);
        else if (Array.IndexOf(PresetKeys, s.Key) >= 0) SetSetting("quality_preset", 0);   // (changed by hand: Custom)
        if (s.Key.StartsWith("rando_")) {
            randoDropImport = true;
            if (s.Key == "rando_on" && s.Value != 0 && randoSeed == 0) randoSeed = NewSeed();   // (turned on before any seed was made)
        }
        loading = false;
        SaveOptions();
        if (s.Key == "frame_generation") SaveEnv();
    }

    void OnCosmetic(Selector s) { if (!loading) SaveCosmetics(); }

    // (Randomize all: each of the page's selectors gets one of its colours, never the game's own, the first choice)
    void OnRandomCosmetics() {
        var r = new Random(Environment.TickCount ^ Guid.NewGuid().GetHashCode());
        loading = true;
        foreach (var s in cosmetics.Values)   // (the colours and the shields: the characters' looks are the player's own choice)
            if (!s.Key.StartsWith("cosmetic_model_")) s.Set(r.Next(1, s.Items.Length), false);
        loading = false;
        SaveCosmetics();
    }

    // (the Cosmetics page's lines; the file's other lines are kept)
    void SaveCosmetics() {
        try {
            var lines = File.Exists(cosmeticsPath) ? new List<string>(File.ReadAllLines(cosmeticsPath)) : new List<string>();
            var done = new HashSet<string>();
            for (int i = 0; i < lines.Count; i++) {
                int eq = lines[i].IndexOf('=');
                if (eq <= 0) continue;
                string k = lines[i].Substring(0, eq).Trim();
                if (cosmetics.ContainsKey(k)) { lines[i] = k + "=" + cosmetics[k].Value; done.Add(k); }
            }
            foreach (var k in cosmetics.Keys)
                if (!done.Contains(k)) lines.Add(k + "=" + cosmetics[k].Value);
            File.WriteAllLines(cosmeticsPath, lines.ToArray(), new UTF8Encoding(false));
        } catch (Exception ex) {
            MessageBox.Show(this, "The cosmetic settings could not be saved:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    // (a seed's random part, 1 to 2^31 - 2: 0 is "none yet", as in the Insert menu)
    internal static int NewSeed() { return new Random(Environment.TickCount ^ Guid.NewGuid().GetHashCode()).Next(1, int.MaxValue); }

    // (the game keeps a seed's saves apart from its own: host/oot_rando.c hos_save_folder. The Saves button opens the ones
    // the next Play uses)
    string SaveFolder() { return mqMode ? "save_mq" : settings.ContainsKey("rando_on") && settings["rando_on"].Value != 0 ? "save_rando" : "save"; }

    // The game Play starts: 0 the normal game, 1 the randomizer, 2 Master Quest. The randomizer is the Randomizer page's
    // own setting (rando_on), so the two say the same; Master Quest is kept in <game folder>\user\play_mode.txt ("mq")
    // and comes first, as in the game (host/oot_rando.c hos_save_folder).
    bool mqMode;
    string ModeFile { get { return Path.Combine(dir, "user", "play_mode.txt"); } }
    public int PlayMode() { return mqMode ? 2 : settings.ContainsKey("rando_on") && settings["rando_on"].Value != 0 ? 1 : 0; }
    void SetPlayMode(int mode) {
        mqMode = mode == 2;
        if (mode != 2 && settings.ContainsKey("rando_on")) settings["rando_on"].Set(mode == 1 ? 1 : 0, true);
        try { Directory.CreateDirectory(Path.Combine(dir, "user")); File.WriteAllText(ModeFile, mqMode ? "mq" : "game"); } catch { }
        SyncPlay();
    }
    void SyncPlay() { Invalidate(); }

    // (the second button: the game and the save are chosen in a window, made the ones Continue plays, and played)
    void OnChoose() {
        if (StopForUpdate()) return;
        using (var f = new PlayChoiceForm(dir, PlayMode())) {
            var chosen = f.ShowDialog(this);
            LoadAll(); Invalidate();   // (a new seed made in the window for the save in the game is the one set now)
            if (chosen != DialogResult.OK) return;
            if (GameRunning()) { MessageBox.Show(this, "The game is already running.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
            if (StopForUpdate()) return;   // (it can stay open long)
            SetPlayMode(f.Mode);
            string note;
            string error = SaveSlots.SelectSaying(dir, SaveFolder(), f.Save, out note);
            LoadAll();   // (a randomizer's save chosen brings its own seed and settings: SaveSlots.Select)
            SlotsChanged = true; Refresh(); SlotsChanged = false;
            if (error != null) { MessageBox.Show(this, error, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
            if (note != null) MessageBox.Show(this, note, "Saves", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }
        OnPlay(mqMode);
    }

    // (the saves of one game, to choose the one played; the Save buttons read the name again after it)
    public bool SlotsChanged;
    void OpenSlots(string saveFolder) {
        if (StopForUpdate()) return;
        using (var f = new SaveSlotsForm(dir, saveFolder)) f.ShowDialog(this);
        LoadAll();   // (a randomizer's save chosen brings its own seed and settings: SaveSlots.Select)
        SlotsChanged = true; Refresh(); SlotsChanged = false;
        Invalidate();
    }

    // (Willow Woods: New seed asks which save gets it (PlayChoiceForm's seed mode), confirms the page's settings there, and
    // makes that save the one played next)
    void OpenCopies() {
        if (StopForUpdate()) return;
        using (var f = new SaveCopiesForm(dir, SaveFolder())) f.ShowDialog(this);
    }
    void OnNewSeed() {
        if (StopForUpdate()) return;
        if (GameRunning()) { MessageBox.Show(this, "Close the game first.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
        var now = new Dictionary<string, int>();
        foreach (var row in RandoRows) now[(string)row[0]] = settings[(string)row[0]].Value;
        using (var f = new PlayChoiceForm(dir, 1, now)) {
            if (f.ShowDialog(this) != DialogResult.OK) return;
        }
        mqMode = false;
        try { Directory.CreateDirectory(Path.Combine(dir, "user")); File.WriteAllText(ModeFile, "game"); } catch { }
        if (settings["rando_on"].Value == 0) settings["rando_on"].Set(1, true);
        LoadAll();   // (the save chosen brings its new seed and settings: SaveSlots.Select)
        SlotsChanged = true; Refresh(); SlotsChanged = false;
        Invalidate();
        OnPlay(false);   // (Create and start: the seed is written and the game started, as Continue does)
    }

    // (the settings' choices in the table's order, without the on / off selector: what a seed ID holds)
    int[] RandoChoices() {
        var v = new int[RandoRows.Length - 1];
        for (int i = 1; i < RandoRows.Length; i++) v[i - 1] = settings[(string)RandoRows[i][0]].Value;
        return v;
    }
    string SeedId() { return RandoId.Make(randoSeed, RandoChoices()); }

    // (Willow Woods) what the next Play writes for the game: the randomizer's settings and seed when it is on, and the
    // colours. Different from the last Play's (rando\launcher_played.txt): Continue says the start will take longer
    string PlayedFile { get { return Path.Combine(dir, "rando", "launcher_played.txt"); } }
    string playedRead; DateTime playedAt;
    string PlayedStamp() {
        try {
            var at = File.Exists(PlayedFile) ? File.GetLastWriteTimeUtc(PlayedFile) : DateTime.MinValue;
            if (playedRead == null || at != playedAt) { playedAt = at; playedRead = at == DateTime.MinValue ? "" : File.ReadAllText(PlayedFile); }
        } catch { playedRead = ""; }
        return playedRead;
    }
    string PlayStamp() {
        var sb = new StringBuilder();
        bool on = settings.ContainsKey("rando_on") && settings["rando_on"].Value != 0 && !mqMode;
        if (on) {
            sb.Append("seed=").Append(randoSeed);
            foreach (var row in RandoRows) sb.Append(';').Append(settings[(string)row[0]].Value);
        }
        foreach (var kv in cosmetics) sb.Append('|').Append(kv.Key).Append('=').Append(kv.Value.Value);
        if (on && ApStatus() != null) sb.Append("|ap=").Append(apAt.Ticks);   // (an Archipelago game chosen: a seed of its own)
        return sb.ToString();
    }

    // (the Tracker's window: a program of its own, this exe started with "--tracker <game folder>", so it stays when this
    //  launcher closes as the game starts (the owner, 2026-11-27). One at most: started again, the first comes to the front,
    //  Main. The game's Tracker tab starts it the same way: gpu/vk/vk_menu.cpp tracker_window_open)
    // ---- Archipelago (asked 2026-12-04): the game this folder plays, rando\ApFile. tools/rando/rando_seed.py AP_GAME_FILE,
    //      --ap-use and --ap-leave do the same from the command line ----
    internal const string ApFileName = "archipelago.apww.json", ApFormat = "willow-woods-archipelago";
    string ApFile { get { return Path.Combine(dir, "rando", ApFileName); } }
    Btn apLeave;
    string apRead; DateTime apAt; string apSaid;
    // (the slot and seed of the game's file, or null with none: read again when the file changes)
    string ApStatus() {
        DateTime at;
        try { at = File.Exists(ApFile) ? File.GetLastWriteTimeUtc(ApFile) : DateTime.MinValue; } catch { at = DateTime.MinValue; }
        if (apRead == null || at != apAt) {
            apAt = at; apRead = "";
            apSaid = null;
            if (at != DateTime.MinValue) {
                try {
                    string text = File.ReadAllText(ApFile);
                    string slot = ApField(text, "slot"), seed = ApField(text, "seed");
                    apSaid = "Playing " + (slot.Length > 0 ? slot + "'s" : "an") + " Archipelago game" + (seed.Length > 0 ? ", seed " + (seed.Length > 6 ? seed.Substring(0, 6) + "..." : seed) : "");
                } catch { apSaid = "Playing an Archipelago game (its file can't be read now)"; }
            }
        }
        if (apLeave != null) apLeave.Page = apSaid != null ? RandoPage : NoPage;
        return apSaid;
    }
    internal static string ApField(string json, string key) {
        Match m = Regex.Match(json, "\"" + key + "\"\\s*:\\s*(\"((?:[^\"\\\\]|\\\\.)*)\"|(-?\\d+))");
        return !m.Success ? "" : m.Groups[2].Success ? Regex.Unescape(m.Groups[2].Value) : m.Groups[3].Value;
    }
    void OnApChoose() {
        if (atPlay) return;
        string path;
        using (var d = new OpenFileDialog { Title = "Choose your Archipelago game's file", Filter = "Willow Woods' file from Archipelago (*.apww.json)|*.apww.json|All files|*.*" }) {
            if (d.ShowDialog(this) != DialogResult.OK) return;
            path = d.FileName;
        }
        string text;
        try { text = File.ReadAllText(path); }
        catch (Exception ex) { MessageBox.Show(this, "The file could not be read:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
        if (ApField(text, "format") != ApFormat) {
            MessageBox.Show(this, "This is not a Willow Woods file from Archipelago.\n\nArchipelago writes one for each Willow Woods player when it makes a game: " +
                            "its name ends in .apww.json (in the game's zip).", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }
        if (ApStatus() != null && MessageBox.Show(this, "This folder already plays an Archipelago game. Play this one in its place?", Fork.Name,
                                                    MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
        try {
            Directory.CreateDirectory(Path.GetDirectoryName(ApFile));
            if (!string.Equals(Path.GetFullPath(path), Path.GetFullPath(ApFile), StringComparison.OrdinalIgnoreCase)) {
                File.Copy(path, ApFile + ".new", true);
                if (File.Exists(ApFile)) File.Delete(ApFile);
                File.Move(ApFile + ".new", ApFile);
            }
        } catch (Exception ex) { MessageBox.Show(this, "The game's file could not be put in place:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
        apRead = null;
        Invalidate();
        MessageBox.Show(this, ApStatus() + ".\n\nPlay now builds your seed from it: its items where Archipelago put them, and another player's item where " +
                        "theirs is. Keep the Randomizer settings as they were when your files for Archipelago were made: changed, Play says so and " +
                        "doesn't start.\n\nThen start Archipelago's \"Willow Woods Client\", connect it to the room, and START A NEW GAME: " +
                        "an older save never sends or gets items.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
    }
    // (Set up: the player's files for Archipelago, made from this game by rando_seed.py --ap-setup (tools/rando/ap_setup.py)
    //  in <game folder>\archipelago: willow_woods.apworld, <name>.yaml, HOW-TO-PLAY.txt. Reads the game; writes only there)
    // (the words after Set up: plain, the owner's ask 2026-12-04; builder/linux/willow_ap.py SETUP_WORDS says the same)
    internal static string ApSetupWords(string name) {
        return "Done! Your Archipelago files are ready. They are in the \"archipelago\" folder inside your game folder, which opens when you press OK.\n\n" +
               "• willow_woods.apworld: open this with Archipelago once, so it knows Willow Woods. Don't share it: it is made from your copy of the game.\n\n" +
               "• " + name + ".yaml: your entry for a room, just your name and settings. Send it to whoever makes the room (they need Willow Woods too), " +
               "or keep it if you make the room yourself.\n\n" +
               "• HOW-TO-PLAY.txt: all the steps, in order.\n\n" +
               "Don't change your Randomizer settings until you have finished playing the room: it is made from the settings you have now.";
    }
    internal static readonly Regex ApNameOk = new Regex("^[A-Za-z0-9 _\\-]{1,16}$");
    void OnApSetup() {
        if (atPlay) return;
        string script = Path.Combine(dir, "rando", "rando_seed.py"), romfs = Path.Combine(dir, "romfs"), outDir = Path.Combine(dir, "archipelago");
        if (!File.Exists(script) || !Directory.Exists(romfs)) {
            MessageBox.Show(this, "This game folder has no randomizer to make Archipelago files with. Build the game first.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }
        if (!settings.ContainsKey("rando_on") || settings["rando_on"].Value == 0) {
            MessageBox.Show(this, "Turn the Randomizer on and choose your settings first: your Archipelago files carry them.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }
        string name = "";
        while (true) {
            name = TextAsk.Ask(this, "Archipelago", "Your name in the Archipelago room (up to 16 letters, digits, spaces, - or _):", name, "Make files");
            if (name == null) return;
            if (ApNameOk.IsMatch(name)) break;
            MessageBox.Show(this, "Use 1 to 16 letters, digits, spaces, - or _.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
        }
        SaveOptions();   // (the settings as shown are the ones the files carry)
        string said = "", problem = null;
        Cursor = Cursors.WaitCursor; Enabled = false;
        try {
            foreach (string python in Pythons()) {
                try {
                    var psi = new ProcessStartInfo(python, "-I -X utf8 \"" +script + "\" \"" + romfs + "\" --game \"" + dir + "\" --ap-setup \"" + outDir + "\" --ap-name \"" + name + "\"") {
                        WorkingDirectory = dir, UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true,
                        StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8 };   // (and -X utf8: a path with Ł or テ stopped the tool under the code page)
                    using (var p = Process.Start(psi)) {
                        var err = p.StandardError.ReadToEndAsync();
                        var output = p.StandardOutput.ReadToEndAsync();
                        while (!p.WaitForExit(50)) Application.DoEvents();   // (about ten seconds: the window keeps answering Windows)
                        said = (output.Result + err.Result).Trim();
                        problem = p.ExitCode == 0 ? null : (said.Length > 900 ? said.Substring(said.Length - 900) : said);
                        if (p.ExitCode == StorePython) { problem = NoPython; continue; }   // (Windows' Store shortcut: the next one)
                    }
                    break;
                } catch (System.ComponentModel.Win32Exception) { problem = NoPython; }
            }
        } finally { Enabled = true; Cursor = Cursors.Default; }
        if (problem != null) {
            MessageBox.Show(this, "Your Archipelago files could not be made:\n\n" + problem, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }
        MessageBox.Show(this, ApSetupWords(name), Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
        try { Process.Start("explorer.exe", "\"" + outDir + "\""); } catch { }
    }
    void OnApLeave() {
        if (atPlay || ApStatus() == null) return;
        if (MessageBox.Show(this, "Leave the Archipelago game?\n\nThe next Play shuffles a seed from your settings again. The game's file is kept beside it, " +
                            "as " + ApFileName + ".left in the rando folder.", Fork.Name, MessageBoxButtons.YesNo, MessageBoxIcon.Question,
                            MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
        try {
            if (File.Exists(ApFile + ".left")) File.Delete(ApFile + ".left");
            File.Move(ApFile, ApFile + ".left");
        } catch (Exception ex) { MessageBox.Show(this, "The game's file could not be set aside:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning); }
        apRead = null;
        Invalidate();
    }

    void OnTracker() {
        try { Process.Start(new ProcessStartInfo(Application.ExecutablePath, "--tracker \"" + dir + "\"") { UseShellExecute = false, WorkingDirectory = dir }); }
        catch (Exception ex) { MessageBox.Show(this, "The Tracker's window could not be opened:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning); }
    }

    void OnCopySeedId() {
        if (randoSeed == 0) { randoSeed = NewSeed(); randoDropImport = true; SaveOptions(); }
        try { Clipboard.SetText(SeedId()); }
        catch (Exception ex) { MessageBox.Show(this, "The seed ID could not be copied:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning); }
    }

    // (the clipboard's text as a seed ID: its seed and every setting, the randomizer on)
    void OnPasteSeedId() {
        string text = "";
        try { text = Clipboard.ContainsText() ? Clipboard.GetText() : ""; } catch { }
        int seed = 0; int[] v = null;
        var counts = new int[RandoRows.Length - 1];
        for (int i = 1; i < RandoRows.Length; i++) counts[i - 1] = ((string[])RandoRows[i][2]).Length;
        string bad = "no text in the clipboard";
        if (text.Trim().Length != 0) bad = RandoId.Read(text, counts, out seed, out v);
        if (bad != null) {
            MessageBox.Show(this, "That is not a seed ID: " + bad + ".", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }
        ApplySeedId(seed, v);
    }
    void ApplySeedId(int seed, int[] v) {
        loading = true;
        SetSetting("rando_on", 1);
        for (int i = 1; i < RandoRows.Length; i++) SetSetting((string)RandoRows[i][0], v[i - 1]);
        loading = false;
        randoSeed = seed;
        randoDropImport = true;
        SaveOptions();
    }

    // (the Insert menu's presets, gpu/vk/vk_menu.cpp apply_preset)
    void ApplyPreset(int p) {
        int[][] t = {
            null,
            new[] { 4, 2, 30, 1, 1, 1 },
            new[] { 2, 2, 30, 1, 1, 1 },
            new[] { 1, 1, 30, 1, 1, 0 },
            new[] { 1, 2, 40, 1, 1, 0 },
            new[] { 1, 2, 50, 1, 1, 0 },
        };
        if (p <= 0 || p >= t.Length) return;
        for (int i = 0; i < PresetKeys.Length; i++) SetSetting(PresetKeys[i], t[p][i]);
    }

    void SaveOptions() {
        try {
            var lines = File.Exists(optionsPath) ? new List<string>(File.ReadAllLines(optionsPath)) : new List<string>();
            var done = new HashSet<string>();
            if (randoDropImport) lines.RemoveAll(l => l.StartsWith("rando_import="));
            randoDropImport = false;
            for (int i = 0; i < lines.Count; i++) {
                int eq = lines[i].IndexOf('=');
                if (eq <= 0) continue;
                string k = lines[i].Substring(0, eq).Trim();
                if (settings.ContainsKey(k)) { lines[i] = k + "=" + settings[k].Value; done.Add(k); }
                else if (k == "rando_seed") { lines[i] = k + "=" + randoSeed; done.Add(k); }
            }
            // (new keys go before the controls, as the game writes them)
            int at = lines.FindIndex(l => l.StartsWith("options_version=") || l.StartsWith("pad_"));
            if (at < 0) at = lines.Count;
            foreach (var k in settings.Keys)
                if (!done.Contains(k)) lines.Insert(at++, k + "=" + settings[k].Value);
            if (!done.Contains("rando_seed") && randoSeed != 0) lines.Insert(at++, "rando_seed=" + randoSeed);
            if (!lines.Exists(l => l.StartsWith("options_version="))) lines.Insert(at, "options_version=2");
            File.WriteAllLines(optionsPath, lines.ToArray(), new UTF8Encoding(false));
        } catch (Exception ex) {
            MessageBox.Show(this, "The settings could not be saved:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    Dictionary<string, string> ReadEnv() {
        var d = new Dictionary<string, string>();
        if (!File.Exists(envPath)) return d;
        foreach (var raw in File.ReadAllLines(envPath)) {
            string l = raw.Trim();
            if (l.StartsWith("#")) continue;
            int eq = l.IndexOf('=');
            if (eq > 0) d[l.Substring(0, eq).Trim()] = l.Substring(eq + 1).Trim();
        }
        return d;
    }

    void SaveEnv() {
        try {
            var lines = File.Exists(envPath) ? new List<string>(File.ReadAllLines(envPath)) : new List<string>();
            foreach (var f in Fixes) {
                lines.RemoveAll(l => { var t = l.Trim(); return !t.StartsWith("#") && t.StartsWith(f[0] + "="); });
                string v = fixes[f[0]].On ? f[1] : f[4];
                if (v.Length > 0) lines.Add(f[0] + "=" + v);
            }
            lines.RemoveAll(l => { var t = l.Trim(); return !t.StartsWith("#") && t.StartsWith("RX_VK_REDSTONE="); });
            if (IsRedstone()) lines.Add("RX_VK_REDSTONE=1");
            if (vramSlider != null) {   // (Mako 4.1: the texture cap; Auto leaves no line)
                lines.RemoveAll(l => { var t = l.Trim(); return !t.StartsWith("#") && t.StartsWith("RX_VK_VRAM_MB="); });
                if (vramSlider.ValueMB > 0) lines.Add("RX_VK_VRAM_MB=" + vramSlider.ValueMB);
            }
            if (lines.Count == 0 && File.Exists(envPath)) File.Delete(envPath);
            else if (lines.Count > 0) File.WriteAllLines(envPath, lines.ToArray(), new UTF8Encoding(false));
        } catch (Exception ex) {
            MessageBox.Show(this, "The fix switches could not be saved:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    string ReadLanguage() {
        if (!File.Exists(langPath)) return "en-US";
        foreach (var raw in File.ReadAllLines(langPath)) {
            string l = raw.Trim();
            if (l.Length > 0 && !l.StartsWith("#")) return l;
        }
        return "en-US";
    }

    void SaveLanguage() {
        string code = Languages[Math.Max(0, langSel.Index)][0];
        try {
            if (!File.Exists(langPath)) { File.WriteAllText(langPath, code + "\n", new UTF8Encoding(false)); return; }
            var lines = new List<string>(File.ReadAllLines(langPath));
            int i = lines.FindIndex(l => l.Trim().Length > 0 && !l.Trim().StartsWith("#"));
            if (i >= 0) lines[i] = code; else lines.Insert(Math.Min(2, lines.Count), code);
            File.WriteAllLines(langPath, lines.ToArray(), new UTF8Encoding(false));
        } catch (Exception ex) {
            MessageBox.Show(this, "The language could not be saved:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    // ---- update ----
    static string ValueIn(string text, string name) {
        if (text == null) return "";
        foreach (var raw in text.Split('\n')) {
            string l = raw.Trim().TrimStart('﻿');
            if (l.StartsWith(name + "=")) return l.Substring(name.Length + 1).Trim();
        }
        return "";
    }

    // (a release not newer than this folder's: the first number found in each tag)
    static bool Older(string tag, string have) {
        var a = Regex.Match(tag, @"\d+(\.\d+)*"); var b = Regex.Match(have, @"\d+(\.\d+)*");
        if (!a.Success || !b.Success) return false;
        string[] x = a.Value.Split('.'), y = b.Value.Split('.');
        for (int i = 0; i < Math.Max(x.Length, y.Length); i++) {
            int u = i < x.Length ? int.Parse(x[i]) : 0, v = i < y.Length ? int.Parse(y[i]) : 0;
            if (u != v) return u < v;
        }
        return true;   // (the same number)
    }

    string Installed() {
        string p = Path.Combine(dir, "user", "hookshot_vk_version.txt");
        string v = File.Exists(p) ? ValueIn(File.ReadAllText(p), "version") : "";
        if (v.StartsWith("mako-")) v = "";   // (Willow Woods: a renderer update of Mako's, left in an older folder, is not a version of ours)
        return v.Length > 0 && !Older(v, Fork.Version) ? v : Fork.Version;
    }

    static WebClient Client() {
        var c = new WebClient();
        c.Headers[HttpRequestHeader.UserAgent] = "WillowWoods-launcher";
        c.Headers[HttpRequestHeader.Accept] = "application/vnd.github+json";
        return c;
    }

    void SetUpdate(Color dot, string title, string line, string button, bool primary, bool enabled) {
        updDot = dot; updTitle = title; updLine = line;
        updateButton.Text = button;
        updateButton.Style = primary ? Btn.Kind.Primary : Btn.Kind.Ghost;
        updateButton.Enabled = enabled;
    }

    const string Finish = "Finish update";

    // the builder named in hookshot_version.txt, which made this folder; "" when there is none
    string MadeBy() {
        try {
            string vf = Path.Combine(dir, "hookshot_version.txt");
            if (File.Exists(vf)) return ValueIn(File.ReadAllText(vf), "builder");
        } catch { }
        return "";
    }

    // the Pythons the launcher's tools (the seed tool, cosmetics, Archipelago's Set up, co-op's puppet tool) are tried
    // with, best first: the builder's own (tools\python beside the builder that made this folder: it has zstandard,
    // numpy and PIL, and a player need install nothing), then the PC's own python and py. A player's PC rarely has
    // Python, and its "python" is often Windows' Store shortcut (it starts, says to install from the Store, exits 9009)
    List<string> Pythons() { return Pythons(MadeBy()); }
    public static List<string> Pythons(string builder) {
        var list = new List<string>();
        try {
            string b = builder ?? "";
            if (b != "") {
                string py = Path.Combine(Path.GetDirectoryName(b), "tools", "python", "python.exe");
                if (File.Exists(py)) list.Add(py);
            }
        } catch { }
        list.Add("python"); list.Add("py");
        return list;
    }
    // (Windows' Store shortcut for python: no Python at all)
    const int StorePython = 9009;
    const string NoPython = "Python was not found. Keep the Willow Woods builder folder that made this game (its own Python is used), " +
                            "or install Python 3 from python.org with the zstandard package:\n    python -m pip install zstandard";

    static string FetchedRoot() {
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Willow Woods", "builders");
    }

    int looks;        // (CheckUpdate's, by number: only the newest one's answer is shown)
    bool fetching;    // (a builder or graphics update is being downloaded: no look or second download begins)
    bool atPlay;      // (RunAtPlay's tool is working: the window stays until it has ended)

    // every builder that can be on this PC for this folder: the one that made it, and all that were downloaded here
    string[] Builders() {
        var all = new List<string> { MadeBy() };
        all.AddRange(UpdateState.Fetched(FetchedRoot()));
        return all.ToArray();
    }

    // where FetchBuilder puts the builder of a release
    static string FetchedBuilder(string tag) {
        return Path.Combine(FetchedRoot(), Regex.Replace(tag, "[^A-Za-z0-9._-]", "_"), "HookshotBuilder", "HookshotBuilder.exe");
    }

    // said, and the way to finish it looked for: nothing is started or changed in a folder whose update was cut short
    bool StopForUpdate() {
        if (!UpdateState.Unfinished(dir)) return false;
        MessageBox.Show(this, "An update of this game didn't finish, so some of its files may be old and some new.\n\nChoose \"" + Finish +
                        "\" in this launcher. Your saves, settings and seeds are kept.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
        if (!widgets.Contains(updateButton)) widgets.Add(updateButton);   // (update checks off, and it came since)
        if (updateButton.Text != Finish) CheckUpdate();
        return true;
    }

    // The newest full release in GitHub's list of releases (Fork.Api_Url, newest first) alone: from its tag to the end of its
    // assets, before the next release's. A test release (a pre-release, or a draft) is passed over: before, the first in the
    // list was offered whatever it was, and a test version published as a pre-release went to every player's launcher.
    // (Willow Woods' releases up to v0.1.5 were pre-releases; since v0.1.6 they are full ones.) "" when there is none
    public static string NewestRelease(string json) {
        int at = json.IndexOf("\"tag_name\"");
        if (at < 0) return json;
        while (at >= 0) {
            int next = json.IndexOf("\"tag_name\"", at + 1);
            int end = json.IndexOf("\"tarball_url\"", at);
            if (end < 0 || (next >= 0 && end > next)) end = next;
            string one = end > at ? json.Substring(at, end - at) : json.Substring(at);
            if (!Regex.IsMatch(one, "\"(prerelease|draft)\"\\s*:\\s*true")) return one;
            at = next;
        }
        return "";
    }

    void CheckUpdate() {
        if (fetching) return;
        int mine = ++looks;
        patchDll = null; rebuildTag = null; updProgress = -1;
        SetUpdate(Theme.Faint, "Checking for updates…", "Asking GitHub for the latest release", "Check again", false, false);
        bool unfinished = UpdateState.Unfinished(dir);
        string have = unfinished ? Fork.Version : Installed();
        string[] builders = Builders();
        var t = new Thread(() => {
            string tag = "", status = "offline", dll = null, zip = null; long size = 0, zipSize = 0;
            string target = ""; bool online = false;
            try {
                string json;
                using (var c = Client()) json = c.DownloadString(Fork.Api_Url);
                json = NewestRelease(json);
                var m = Regex.Match(json, "\"tag_name\"\\s*:\\s*\"([^\"]+)\"");
                tag = m.Success ? m.Groups[1].Value : "";
                online = true;
                if (!unfinished && (tag.Length == 0 || tag == have || Older(tag, have))) status = "current";
                else {
                    string manifest = null;
                    foreach (Match a in Regex.Matches(json, "\"browser_download_url\"\\s*:\\s*\"([^\"]+)\"")) {
                        string u = a.Groups[1].Value;
                        // (Mako 3.3: the new names first; the old ones are what releases up to 3.0.2 have)
                        if (u.EndsWith("/mako_vk_update.txt") || (manifest == null && u.EndsWith("/hookshot_vk_update.txt"))) manifest = u;
                        if (u.EndsWith("/mako_vk.dll") || (dll == null && u.EndsWith("/hookshot_vk.dll"))) dll = u;
                        if (u.EndsWith("/WillowWoodsBuilder.zip") || (zip == null && u.EndsWith("/HookshotBuilder.zip"))) zip = u;
                    }
                    if (zip != null) {
                        var zm = Regex.Match(json, "\"size\"\\s*:\\s*(\\d+)[^{}]*?\"browser_download_url\"\\s*:\\s*\"" + Regex.Escape(zip) + "\"");
                        if (zm.Success) long.TryParse(zm.Groups[1].Value, out zipSize);
                    }
                    status = "rebuild";
                    if (!unfinished && manifest != null && dll != null) {
                        string mt;
                        using (var c = Client()) mt = c.DownloadString(manifest);
                        int api;
                        long.TryParse(ValueIn(mt, "size"), out size);
                        if (ValueIn(mt, "base") == Fork.Base && int.TryParse(ValueIn(mt, "api"), out api) && api == Fork.Api) status = "patch";
                        // (a graphics patch for the old amd-fix 2.x game - the bridge to Mako - is nothing for a Mako folder)
                        else if (ValueIn(mt, "base").StartsWith("amd-fix-") && zip == null) status = "current";
                    }
                }
            } catch { status = "offline"; }
            if (unfinished) {
                bool can = zip != null || UpdateState.Ready(tag, builders) != null;
                target = UpdateState.Target(online, tag, can, have, UpdateState.ReadyVersion(have, builders));
                status = target.Length > 0 ? "finish" : "unfinished";
                if (target != tag) { zip = null; zipSize = 0; }   // (the release's download is another version's)
            }
            try {
                BeginInvoke((Action)(() => {
                    if (mine != looks || fetching) return;
                    if (status == "finish") {
                        rebuildTag = target; builderZip = zip; builderZipSize = zipSize;
                        SetUpdate(Theme.Amber, "The update didn't finish", "Finish it to play. Your saves are kept", Finish, true, true);
                    } else if (status == "unfinished")
                        SetUpdate(Theme.Red, "The update didn't finish", online ? "No download that can finish it was found" : "Go online to finish it, then check again",
                                  "Check again", false, true);
                    else if (status == "current") SetUpdate(Theme.Green, "Up to date", Fork.Shown(have) + " is the latest version", "Check again", false, true);
                    else if (status == "patch") {
                        patchDll = dll; patchTag = tag; patchSize = size;
                        SetUpdate(Theme.Amber, "Update available: " + Fork.Shown(tag), "Small download, a click to install", "Update", true, true);
                    } else if (status == "rebuild") {
                        rebuildTag = tag; builderZip = zip; builderZipSize = zipSize;
                        SetUpdate(Theme.Amber, "New version: " + Fork.Shown(tag), "Your saves and settings are kept", "Update", true, true);
                    }
                    else SetUpdate(Theme.Faint, "Could not check for updates", "Offline? " + Fork.Shown(have) + " installed", "Check again", false, true);
                }));
            } catch { }
        });
        t.IsBackground = true;
        t.Start();
    }

    void OnUpdateButton() {
        if ((updateButton.Text != "Update" && updateButton.Text != Finish) || (patchDll == null && rebuildTag == null)) { CheckUpdate(); return; }
        if (GameRunning()) { MessageBox.Show(this, "Close the game first.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
        if (patchDll != null && UpdateState.Unfinished(dir)) { CheckUpdate(); return; }   // (cut short since the look: not a patch's to mend)
        if (updateButton.Text == Finish) {
            bool ready = UpdateState.Ready(rebuildTag, Builders()) != null;
            if (MessageBox.Show(this, "Finish the update, with " + Fork.Shown(rebuildTag) + "?\n\n" +
                                (ready ? "Its builder is already on this PC. " : "The builder may have to be downloaded first. ") +
                                "Your game folder is rebuilt with it. Your saves, settings and seeds are kept. The launcher closes while it works, " +
                                "and the first start after takes longer.", Fork.Name, MessageBoxButtons.OKCancel, MessageBoxIcon.Question) == DialogResult.OK)
                StartRebuild();
            return;
        }
        if (patchDll == null) {
            // (asked first: the whole builder is downloaded, about 300 MB, and the launcher closes while it rebuilds the folder)
            string mb = builderZipSize > 0 ? " (" + (builderZipSize >> 20) + " MB)" : "";
            int answer;
            using (var ask = new AskForm("Update " + Fork.Name, "Update to " + Fork.Shown(rebuildTag) + "?\n\nThe new version is downloaded" + mb +
                                         " and your game folder is rebuilt with it. Your saves, settings and seeds are kept. The launcher closes " +
                                         "while it works, and the first start after takes longer.", "Update now", "See what's new")) {
                ask.ShowDialog(this); answer = ask.Answer;
            }
            if (answer == 1) { OpenUrl(Fork.TagPage + rebuildTag); return; }
            if (answer != 0) return;
            StartRebuild();
            return;
        }
        SetUpdate(Theme.Blue, "Downloading " + Fork.Shown(patchTag) + "…", "", "Update", true, false);
        updProgress = 0;
        string url = patchDll, tag = patchTag; long size = patchSize;
        fetching = true;
        var t = new Thread(() => {
            string error = InstallPatch(url, tag, size);
            try {
                BeginInvoke((Action)(() => {
                    updProgress = -1;
                    fetching = false;
                    if (error == null) SetUpdate(Theme.Green, "Updated to " + Fork.Shown(tag), "The first start prepares the shaders again", "Check again", false, true);
                    else SetUpdate(Theme.Red, "The update failed", error, "Check again", false, true);
                }));
            } catch { }
        });
        t.IsBackground = true;
        t.Start();
    }

    // (a release that changes the game's own exe: the game folder is built again by the builder, from the game files it keeps
    // (.hookshot_exefs, romfs), with nx2/make_game.py --update. Saves (user\), settings and this folder's files stay. The builder
    // that made the folder is named in hookshot_version.txt; when it is gone, the release's HookshotBuilder.zip is fetched here.
    // The builder downloads its own newer version itself when it is not the release's (builder Updater.cs))
    void StartRebuild() {
        if (fetching) return;
        string tag = rebuildTag, builder = MadeBy();
        if (!Directory.Exists(Path.Combine(dir, ".hookshot_exefs"))) {
            MessageBox.Show(this, "This game folder has no copy of the game files to update from (it was built before updates came in).\n\n" +
                            "Open the Willow Woods builder, choose your game files and build into this same folder once: your saves are kept.",
                            Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
            OpenUrl(Fork.Page);
            return;
        }
        string ready = UpdateState.Ready(tag, Builders());   // (that version's: it downloads nothing)
        if (ready != null) { RunBuilder(ready, tag); return; }
        // (the builder that made the folder is another version's here, Ready() looked at it too: it is only started when
        //  there is nothing to download, and never to finish an update cut short)
        if (builderZip == null) {
            if (builder.Length > 0 && File.Exists(builder) && !UpdateState.Unfinished(dir)) { RunBuilder(builder, tag); return; }
            OpenUrl(Fork.Page); return;
        }
        SetUpdate(Theme.Blue, "Getting the Willow Woods builder…", "", "Update", true, false);
        updProgress = 0;
        string url = builderZip; long size = builderZipSize;
        fetching = true;
        var t = new Thread(() => {
            string exe = null, error = null;
            try { exe = FetchBuilder(url, tag, size); } catch (Exception ex) { error = ex.Message; }
            try {
                BeginInvoke((Action)(() => {
                    updProgress = -1;
                    fetching = false;
                    if (exe != null) RunBuilder(exe, tag);
                    else SetUpdate(Theme.Red, "The update could not start", error ?? "the builder was not in the download", "Check again", false, true);
                }));
            } catch { }
        });
        t.IsBackground = true;
        t.Start();
    }

    string FetchBuilder(string url, string tag, long size) {
        string root = FetchedRoot();
        string safe = Regex.Replace(tag, "[^A-Za-z0-9._-]", "_");
        string target = Path.Combine(root, safe);
        string exe = FetchedBuilder(tag);
        if (File.Exists(exe)) return exe;
        Directory.CreateDirectory(root);
        string zip = Path.Combine(root, safe + ".zip");
        using (var c = Client()) {
            c.Headers[HttpRequestHeader.Accept] = "application/octet-stream";
            var done = new ManualResetEvent(false); Exception err = null;
            c.DownloadProgressChanged += (s, e) => {
                long total = e.TotalBytesToReceive > 0 ? e.TotalBytesToReceive : size;
                if (total > 0) {
                    float p = 0.9f * e.BytesReceived / total;
                    try { BeginInvoke((Action)(() => { updProgress = p; updLine = "Downloading  " + (e.BytesReceived >> 20) + " / " + (total >> 20) + " MB"; })); } catch { }
                }
            };
            c.DownloadFileCompleted += (s, e) => { err = e.Error; done.Set(); };
            c.DownloadFileAsync(new Uri(url), zip);
            done.WaitOne();
            if (err != null) throw err;
        }
        try { BeginInvoke((Action)(() => { updProgress = 0.92f; updLine = "Unpacking"; })); } catch { }
        string part = target + ".part";
        if (Directory.Exists(part)) Directory.Delete(part, true);
        System.IO.Compression.ZipFile.ExtractToDirectory(zip, part);
        if (Directory.Exists(target)) Directory.Delete(target, true);
        Directory.Move(part, target);
        try { File.Delete(zip); } catch { }
        return File.Exists(exe) ? exe : null;
    }

    void RunBuilder(string exe, string tag) {
        try {
            var psi = new ProcessStartInfo(exe, "--update \"" + dir + "\" --tag \"" + tag + "\"") { WorkingDirectory = Path.GetDirectoryName(exe), UseShellExecute = false };
            TrackerForm.CloseOthers();   // (the Tracker's window is this exe too: open, it would keep the builder from replacing it)
            Process.Start(psi);
            Close();   // (the builder rebuilds this folder, this launcher with it)
        } catch (Exception ex) {
            SetUpdate(Theme.Red, "The builder could not start", ex.Message, "Check again", false, true);
        }
    }

    // (host/hos_update.c install_patch: downloaded, checked, the old dll kept as hookshot_vk.prev.dll)
    string InstallPatch(string url, string tag, long size) {
        try {
            byte[] data = null;
            using (var c = Client()) {
                c.Headers[HttpRequestHeader.Accept] = "application/octet-stream";
                var done = new ManualResetEvent(false); Exception err = null;
                c.DownloadProgressChanged += (s, e) => {
                    long total = e.TotalBytesToReceive > 0 ? e.TotalBytesToReceive : size;
                    if (total > 0) { float p = (float)e.BytesReceived / total; try { BeginInvoke((Action)(() => { updProgress = p; updLine = (e.BytesReceived >> 20) + " / " + (total >> 20) + " MB"; })); } catch { } }
                };
                c.DownloadDataCompleted += (s, e) => { if (e.Error != null) err = e.Error; else data = e.Result; done.Set(); };
                c.DownloadDataAsync(new Uri(url));
                done.WaitOne();
                if (err != null) throw err;
            }
            if (data == null || data.Length < 4096 || data[0] != 'M' || data[1] != 'Z' || (size > 0 && data.Length != size)) return "the download is not right";
            string part = Path.Combine(dir, "hookshot_vk.dll.part"), cur = Path.Combine(dir, "hookshot_vk.dll"), prev = Path.Combine(dir, "hookshot_vk.prev.dll");
            File.WriteAllBytes(part, data);
            if (UpdateState.Unfinished(dir)) throw new Exception("an update of the game didn't finish: choose Check again");   // (since the look)
            if (File.Exists(cur)) {
                if (File.Exists(prev)) File.Delete(prev);
                File.Move(cur, prev);
            }
            try { File.Move(part, cur); } catch { if (File.Exists(prev)) File.Move(prev, cur); throw; }
            Directory.CreateDirectory(Path.Combine(dir, "user"));
            File.WriteAllText(Path.Combine(dir, "user", "hookshot_vk_version.txt"), "version=" + tag + "\n");
            return null;
        } catch (Exception ex) { return ex.Message; }
    }

    // ---- play and folders ----
    public static bool GameRunning() { return Process.GetProcessesByName(Path.GetFileNameWithoutExtension(Fork.GameExe)).Length > 0; }

    void OpenFolder(string path) {
        try {
            Directory.CreateDirectory(path);
            Process.Start("explorer.exe", "\"" + path + "\"");
        } catch (Exception ex) { MessageBox.Show(this, ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning); }
    }
    void OpenUrl(string url) { try { Process.Start(url); } catch { } }

    // ---- (Mako) the FSR tab ------------------------------------------------------------------------------------------------
    // AMD's FSR files (loader, FSR 4 upscaler, FSR frame generation) are AMD's: Mako never ships them. The button fetches the
    // signed ones from AMD's own repository (Fsr.Base), checks each is signed by AMD (Authenticode, Fsr.SignedByAmd) and puts
    // them beside the game, where the game looks for them (gpu/vk/vk_fsr4.cpp).

    // ---- (Mako) the Recommended tab ----
    PcInfo pc;
    Bitmap recPage; float recScroll, recHeight;
    List<RecRow> recGraphics, recFixes;
    List<string[]> recNotes;   // (heading, text)
    string recVerdict = "";

    string ItemOf(string key, int value) {
        foreach (var row in GraphicsRows)
            if ((string)row[0] == key) {
                var items = (string[])row[2]; var values = (int[])row[3];
                for (int i = 0; i < values.Length; i++) if (values[i] == value) return items[i];
            }
        foreach (var row in GameRows)
            if ((string)row[0] == key) {
                var items = (string[])row[2]; var values = (int[])row[3];
                for (int i = 0; i < values.Length; i++) if (values[i] == value) return items[i];
            }
        return value.ToString();
    }
    RecRow Opt(string what, string key, int value, string why) {
        var r = new RecRow(what, ItemOf(key, value), why) { Key = key, Set = value };
        recGraphics.Add(r);
        return r;
    }

    void BuildRecommendations() {
        pc = PcInfo.Read();
        recGraphics = new List<RecRow>(); recFixes = new List<RecRow>(); recNotes = new List<string[]>();
        int v = pc.VramGB, h = pc.ScreenH, hz = pc.Hz;
        bool knownVram = pc.VramMB > 0;
        bool low = pc.Integrated || (knownVram && v < 5);
        string card = pc.Gpu.Length > 0 ? pc.Gpu : "your graphics card";

        // (the verdict)
        if (pc.Integrated) recVerdict = "A graphics chip built into the processor: Willow Woods runs, at the lightest settings. Expect around 30 fps.";
        else if (!knownVram) recVerdict = "The graphics card's memory could not be read: these are middle settings. Lower the Quality preset if it stutters.";
        else if (v >= 14) recVerdict = "A strong PC for Willow Woods: high settings, with room for AMD FSR 4 and frame generation.";
        else if (v >= 13) recVerdict = "A good PC for Willow Woods: high settings at your screen's resolution.";
        else if (v >= 10) recVerdict = "A good PC for Willow Woods. With " + v + " GB of video memory the settings stay one step lighter: the game's textures fill it during long sessions.";
        else if (v >= 7) recVerdict = "A solid PC for Willow Woods: balanced settings. 8 GB of video memory is the limit to watch.";
        else recVerdict = "A light PC for Willow Woods: low settings keep it smooth. Video memory is the limit here.";

        // (Quality preset: from the video memory, as its own names say)
        int preset = low ? 1 : !knownVram ? 3 : v < 7 ? 2 : v <= 12 ? 3 : v < 14 ? 4 : 5;   // (12 GB or less: Balanced, a step lighter)
        Opt("Quality preset", "quality_preset", preset,
            knownVram ? "Your card has " + v + " GB of video memory. The preset fits the game's textures and effects to it; one step lower if the game stutters after a while."
                      : "Set from a middle guess. One step lower if the game stutters after a while.");

        // (Output resolution: the screen's, no higher than the memory allows)
        int cap = low ? 720 : !knownVram ? 1080 : v < 7 ? 1080 : v < 14 ? 1440 : 2160;
        int target = Math.Min(h > 0 ? h : 1080, cap);
        int[][] outs = { new[] { 2160, 2 }, new[] { 1440, 1 }, new[] { 1152, 0 }, new[] { 1080, 3 }, new[] { 900, 5 }, new[] { 720, 6 } };
        int outVal = 6;
        foreach (var o in outs) if (o[0] <= target) { outVal = o[1]; break; }
        Opt("Output resolution", "output_res", outVal,
            "Your screen is " + pc.ScreenW + " x " + pc.ScreenH + "." + (target < h ? " Higher would ask more video memory than your card has: the picture is fitted to your screen." : " The game draws at your screen's own size: the sharpest picture."));

        // (Upscaler)
        int up; string upWhy;
        if (pc.Tier == 2) { up = 4; upWhy = "Radeon RX 9000: AMD FSR 4 is the sharpest. It needs AMD's files: one click in More > AMD FSR. Native AA is sharper still but much heavier: only with 16 GB and power to spare."; }
        else if (pc.Tier == 1) { up = 3; upWhy = "Radeon RX 6000 / 7000: AMD FSR 3.1 is light and clean. FSR 4 also works on this card (More > AMD FSR), sharper but heavier: try it if you have fps to spare."; }
        else if (low) { up = 0; upWhy = "The game's own upscaler is the lightest: best for a graphics chip in the processor."; }
        else { up = 3; upWhy = "AMD FSR 3.1 works on every graphics card and is sharper than the game's own when the 3D is drawn smaller."; }
        Opt("Upscaler", "dlss", up, upWhy);

        Opt("3D resolution", "resolution", low ? 4 : 0,
            low ? "Half the output resolution: what keeps a built-in graphics chip near 30 fps." : "Auto lowers the 3D's sharpness only when the graphics card is busy, so the frame rate stays steady.");
        Opt("Screen filter", "upscaling", low ? 1 : 2, low ? "Catmull-Rom: sharp and light." : "Lanczos: the sharpest fit to your screen.");
        Opt("Sharpness", "sharpness", up == 4 ? 20 : 30, up == 4 ? "FSR 4 is sharp already: a little more is enough." : "A little sharpening; above 50% shows halos around edges.");

        // (Frame generation and the frame rate: the screen's refresh decides)
        bool fg = hz >= 100 && !low && (!knownVram || v >= 8);
        Opt("Frame generation", "frame_generation", fg ? 2 : 0,
            fg ? "Your screen shows " + hz + " Hz: 2x fills it with smoother motion. Made frames do not make the game react faster. 3x and more show more mistakes in the picture: not recommended."
               : hz < 100 ? "Your screen shows " + hz + " Hz: made frames would not be shown, so they only cost. Off."
                          : "Off: made frames need video memory and power this PC is better using for the game itself.");
        int[][] caps = { new[] { 240, 5 }, new[] { 165, 4 }, new[] { 144, 3 }, new[] { 120, 2 }, new[] { 90, 1 }, new[] { 0, 0 } };
        int capVal = 0;
        foreach (var c in caps) if (c[0] <= hz) { capVal = c[1]; break; }
        Opt("Frame rate cap", "frame_rate_cap", capVal, "Your screen's refresh (" + hz + " Hz): frames above it are never shown.");
        Opt("Frame pacing", "frame_pacing", 1, "Spaces the frames evenly: steadier motion on every PC.");
        Opt("VSync", "vsync", hz <= 75 ? 1 : 0,
            hz <= 75 ? "On a 60 Hz screen VSync stops the picture tearing." : "Off with frame pacing on: less delay. Turn it on if you see the picture tear (screens without FreeSync / G-Sync).");
        Opt("AMD Anti-Lag 2", "amd_anti-lag_2", pc.Amd && !pc.Integrated ? 1 : 0,
            pc.Amd && !pc.Integrated ? "Less delay between your button and the screen on AMD cards (no effect while frame generation is on)." : "AMD graphics cards only.");
        Opt("Display", "fullscreen", 1, "Fullscreen: the smoothest frame timing. Alt+Enter switches in game.");
        bool wide = pc.ScreenH > 0 && pc.ScreenW / (double)pc.ScreenH > 1.9;
        Opt("Screen shape", "ultrawide", wide ? 1 : 0, wide ? "Your screen is wider than 16:9: the camera widens to fill it." : "Your screen is 16:9 (or close): the game's own shape.");
        Opt("Handheld profile", "handheld_profile", low ? 1 : 0, low ? "The console's undocked mode: lighter on a built-in graphics chip." : "Off: the docked console's sharper picture.");
        Opt("Game speed", "game_speed", 1, "Real time keeps the game at its normal speed even when the frame rate drops.");
        {   // (Mako 4.1) the texture cap (Graphics tab, its slider): Apply sets it
            int recMb = RecommendedVramMB(pc.VramMB, pc.Integrated);
            if (recMb > 0)
                recGraphics.Add(new RecRow("Video memory for textures", "At most " + VramSlider.Gb(recMb),
                                           (pc.Integrated ? "Your graphics share the PC's memory: a small cap keeps the game from running out of it."
                                                          : "Leaves room on your " + v + " GB card for the rest of the game.") +
                                           " If the game stutters or freezes after a while, lower it (Graphics tab).") { Key = "__vram", Set = recMb });
        }

        // (the Fixes tab and the FSR tab: advice, the Apply button leaves them)
        recFixes.Add(new RecRow("No blue light flashes", "On", "Stops the one-frame blue light flashes in Hyrule Field. Costs a few fps, worth it."));
        recFixes.Add(new RecRow("Occlusion tests off", pc.Amd ? "On" : "Off", pc.Amd ? "Steadier sun glare on AMD cards, at a small cost." : "Only needed on AMD cards."));
        recFixes.Add(new RecRow("Basic controller mode", "Off", "Only if your controller is not detected, presses twice or has wrong buttons."));
        recFixes.Add(new RecRow("Quick first start", "Off", "Off, the game prepares every effect once after each update" + (pc.Threads < 8 ? " (longer on your " + pc.Threads + "-thread processor)" : "") +
                                ", then plays smoothly. On reaches the title sooner, but the preparation then runs during play for hours, with stutters and objects appearing late."));
        bool redstone = pc.Tier == 2 && (!knownVram || v > 12);
        recFixes.Add(new RecRow("Redstone frame gen.", redstone ? "On, with FSR 4 and 2x" : "Off",
                                pc.Tier == 2 ? (redstone ? "Your RX 9000 has the memory for it: AMD's frame generation, made by AI, gives cleaner motion and a steady HUD. Needs AMD's files (More > AMD FSR), the Upscaler on AMD FSR 4 and Frame generation on 2x."
                                                         : "Your RX 9000 has " + v + " GB: Redstone takes video memory the game needs. Keep it off, or try it with the Quality preset one step lower.")
                                             : "Made for Radeon RX 9000 cards only.") { Good = redstone });
        recFixes.Add(new RecRow("AMD FSR files", pc.Tier >= 1 ? "Download" : "Not needed",
                                pc.Tier >= 1 ? "One click, about 110 MB from AMD's own GitHub, checked as signed by AMD. Needed for FSR 4 and Redstone." : "FSR 4 needs a Radeon RX 6000 or newer; FSR 3.1 works without these files."));

        // (good to know: from this PC)
        if (pc.RamMB > 0 && pc.RamGB < 12) recNotes.Add(new[] { "Memory: " + pc.RamGB + " GB", "Below what the game likes (16 GB). Close the web browser and other large programs before playing; long sessions can freeze." });
        else if (pc.RamMB > 0 && pc.RamGB < 24) recNotes.Add(new[] { "Memory: " + pc.RamGB + " GB", "Enough. For long sessions, close large programs (web browser with many tabs, video editors) while you play." });
        else if (pc.RamMB > 0) recNotes.Add(new[] { "Memory: " + pc.RamGB + " GB", "Plenty: nothing to do." });
        if (pc.Threads > 0 && pc.Threads < 8) recNotes.Add(new[] { "Processor: " + pc.Threads + " threads", "The first start after each update takes longer here: let it finish once, the next starts are quick." });
        if (pc.Integrated) recNotes.Add(new[] { "Laptop or built-in graphics", "Keep it plugged in. If the PC also has a graphics card, in Windows Settings > System > Display > Graphics set hookshot.exe to High performance." });
        if (pc.Nvidia) recNotes.Add(new[] { "NVIDIA card", "Willow Woods is tuned and tested on AMD cards first. NVIDIA works; tell us on GitHub if something looks wrong." });
        if (knownVram && v <= 12) recNotes.Add(new[] { "Video memory: " + v + " GB", "The limit to watch: the settings here are a step lighter for it. If the game starts to stutter after a while, lower the Quality preset one more step. Leave Native AA and Redstone off." });
        recNotes.Add(new[] { "After every update", "The first start prepares the game's effects (up to about 40 minutes on AMD cards, once). Let it finish: the following starts are quick." });
        recNotes.Add(new[] { "Graphics driver", "Keep it up to date: AMD Software: Adrenalin Edition, the NVIDIA App or Intel Graphics Software." });
        recNotes.Add(new[] { "In game", "Insert opens the menu: the same settings, applied at once. The launcher's tabs change the same file." });
        recNotes.Add(new[] { "Troubleshooting", "Blue flashes: No blue light flashes (Fixes). Controller problems: Basic controller mode. Stutters for hours after an update: Quick first start off. " +
                                                       "Shaking HUD with frame generation: Redstone on an RX 9000, or Frame generation off. Too slow: Quality preset one step lower." });
        if (bench != null) FitToBench();
    }

    // ---- (Mako 4.0) Test my PC: the game run by itself on a copy of the player's last save, measured, the advice fitted ----
    static readonly int[] OutBySize = { 2, 1, 0, 3, 5, 6 };   // (output_res values, largest first)
    static readonly int[] CapFps = { 60, 90, 120, 144, 165, 240 };
    // (the frame_rate_cap value's frames per second: -1 is 30, 6 Uncapped, taken as 240 for the bench's aim)
    static int CapRate(int v) { return v < 0 ? 30 : CapFps[Math.Min(CapFps.Length - 1, v)]; }

    int Now(string key) { Selector s; return settings.TryGetValue(key, out s) ? s.Value : 0; }
    RecRow Row(string key) { return recGraphics.Find(r => r.Key == key); }
    void Change(string key, int value, string why) {
        var r = Row(key);
        if (r == null || r.Set == value) return;
        r.Set = value; r.Value = ItemOf(key, value); r.Why = "Test: " + why + " " + r.Why; r.Good = false;
    }

    void FitToBench() {
        var b = bench;
        if (b.Error != null) {
            recVerdict = "The test did not finish (" + b.Error + "). These settings come from your PC's parts alone.";
            return;
        }
        int v = pc.VramGB;
        int fg = Now("frame_generation"), cap = CapRate(Now("frame_rate_cap"));
        int target = Math.Max(30, Math.Min(60, fg >= 2 ? cap / fg : cap));   // (the game's own frames: 60 at most, as the console)
        double vramShare = b.VramTotal > 0 ? b.VramUsed / b.VramTotal : 0;
        bool full = vramShare >= 0.9, veryHeavy = b.Fps < target * 0.6, heavy = b.Fps < target * 0.8;
        bool stutter = b.SlowPct >= 2.0, room = b.Fps >= target * 0.97 && b.SlowPct < 0.5 && vramShare < 0.75 && !b.Exited && b.Crashes == 0;
        int presetNow = Now("quality_preset");
        var pr = Row("quality_preset"); var outRow = Row("output_res");
        int presetBase = presetNow > 0 ? Math.Min(pr.Set, presetNow) : pr.Set;
        int outBase = Math.Max(0, Array.IndexOf(OutBySize, outRow.Set));
        int outNow = Array.IndexOf(OutBySize, Now("output_res"));
        if (outNow > outBase) outBase = outNow;   // (the smaller of the two)
        string measured = Math.Round(b.Fps) + " fps where the game aims at " + target;
        string verdict;

        if (b.Exited || b.Crashes > 0 || b.DeviceLost) {
            verdict = "The game closed during the test" + (b.DeviceLost ? " (the graphics card stopped answering)" : "") + ": the settings below are lighter. Update the graphics driver, and tell us on GitHub if it happens again.";
            Change("quality_preset", Math.Max(1, presetBase - 1), "the game closed during the test: one step lighter.");
            Change("output_res", OutBySize[Math.Min(OutBySize.Length - 1, outBase + 1)], "the game closed during the test: one step smaller.");
        } else if (full || veryHeavy) {
            verdict = "Too heavy for this PC: " + measured + (full ? ", and the video memory full (" + b.VramUsed.ToString("0.0") + " of " + b.VramTotal.ToString("0.0") + " GB)" : "") + ". The settings below are lighter.";
            Change("quality_preset", Math.Max(1, presetBase - 1), full ? "the video memory was full: one step lighter." : "the game ran too slowly: one step lighter.");
            Change("output_res", OutBySize[Math.Min(OutBySize.Length - 1, outBase + 1)], "one step smaller, for " + (full ? "the video memory." : "speed."));
            Change("resolution", 0, "Auto draws the 3D smaller only when the card is busy.");
            if (Row("dlss").Set == 5 || Now("dlss") == 5) Change("dlss", 4, "Native AA was too heavy:");
        } else if (heavy) {
            verdict = "A little heavy: " + measured + ". The settings below are one step lighter.";
            Change("quality_preset", Math.Max(1, presetBase - 1), "the game was a little slow: one step lighter.");
            Change("resolution", 0, "Auto draws the 3D smaller only when the card is busy.");
            if (Row("dlss").Set == 5 || Now("dlss") == 5) Change("dlss", 4, "Native AA was too heavy:");
        } else if (room) {
            int top = v > 0 && v <= 12 ? 4 : 5;
            int up = Math.Min(top, Math.Max(pr.Set, presetNow) + 1);
            verdict = "Smooth, with room to spare: " + measured + ", " + b.SlowPct.ToString("0.0") + "% of frames late." + (up > pr.Set ? " The Quality preset can go one step higher." : "");
            if (up > pr.Set) Change("quality_preset", up, "smooth with room to spare: one step higher.");
        } else {
            verdict = "Smooth: " + measured + ". The settings below suit this PC.";
        }
        if (stutter) {
            verdict += " Some frames came late (" + b.SlowPct.ToString("0.0") + "% over 30 ms): frame pacing on, and Quick first start off.";
            Change("frame_pacing", 1, "frames came late during the test:");
        }
        recVerdict = verdict + (b.HadSave ? "" : " (No save yet: the test measured the start of a new game. Play a while, then test again for a truer measure.)");

        // (the Fixes switches the test sets too)
        foreach (var r in recFixes) {
            if (r.What.StartsWith("No blue")) { r.Env = "RX_VK_WAIT_GPU"; r.EnvOn = true; }
            else if (r.What.StartsWith("Occlusion")) { r.Env = "HOOKSHOT_OCCLUSION_OFF"; r.EnvOn = pc.Amd; }
            else if (r.What.StartsWith("Quick first")) { r.Env = "RX_VK_PREDICT_BG"; r.EnvOn = false; }
        }
        recNotes.Insert(0, new[] { "Test result", Math.Round(b.Fps) + " fps on average (lowest " + Math.Round(b.LowFps) + "), " + b.SlowPct.ToString("0.0") + "% of frames late (over 30 ms)" +
                                   (b.VramTotal > 0 ? ", video memory " + b.VramUsed.ToString("0.0") + " of " + b.VramTotal.ToString("0.0") + " GB" : "") +
                                   ". Measured with the settings you had; values in amber are what the test changed." });
    }

    static void CopyDir(string from, string to) {
        Directory.CreateDirectory(to);
        foreach (var f in Directory.GetFiles(from)) File.Copy(f, Path.Combine(to, Path.GetFileName(f)), true);
        foreach (var d in Directory.GetDirectories(from)) CopyDir(d, Path.Combine(to, Path.GetFileName(d)));
    }

    void OnBench() {
        if (benchBusy) return;
        if (StopForUpdate()) return;
        string exe = Path.Combine(dir, Fork.GameExe);
        if (!File.Exists(exe)) { MessageBox.Show(this, "The game is not in this folder:\n" + dir, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
        if (GameRunning()) { MessageBox.Show(this, "Close the game first: the test starts it itself.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
        if (MessageBox.Show(this, "Test my PC starts the game with your current settings, without sound, loads a copy of your last save and walks Link around by itself for about two minutes. " +
                            "Then it closes the game and fits the recommendations to what it measured.\n\n" +
                            "Your own saves are never touched.\nLeave the mouse, keyboard and controller alone until the game closes.\n" +
                            "(After an update the game first prepares its effects, once: that start takes longer.)\n\nStart the test?",
                            Fork.Name, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
        StartBench();
    }

    void StartBench() {
        if (StopForUpdate()) return;
        string exe = Path.Combine(dir, Fork.GameExe);
        string user = Path.Combine(dir, "user"), save = Path.Combine(user, SaveFolder()), copy = Path.Combine(user, "save_bench"), input = Path.Combine(user, "bench_input.txt");
        bool hadSave;
        try {
            if (Directory.Exists(copy)) Directory.Delete(copy, true);
            hadSave = Directory.Exists(save) && Directory.GetFiles(save, "*", SearchOption.AllDirectories).Length > 0;
            if (hadSave) CopyDir(save, copy);
            Directory.CreateDirectory(user);
            File.WriteAllText(input, "");
        } catch (Exception ex) {
            MessageBox.Show(this, "The test could not copy your saves:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }
        benchBusy = true; benchButton.Enabled = false; benchButton.Text = "Starting the game...";
        new Thread(() => RunBench(exe, input, hadSave)) { IsBackground = true }.Start();
    }

    void RunBench(string exe, string input, bool hadSave) {
        var lines = new List<string>();
        Process game = null;
        Bench b;
        Action<string> say = t => { try { BeginInvoke((Action)(() => { benchButton.Text = t; })); } catch { } };
        Action<string> press = t => { try { File.AppendAllText(input, t + "\n"); } catch { } };
        Func<int, bool> running = ms => !game.WaitForExit(ms);
        try {
            var psi = new ProcessStartInfo(exe) { WorkingDirectory = dir, UseShellExecute = false, RedirectStandardError = true };
            psi.EnvironmentVariables["HOS_BENCH"] = "1";                  // (host/master_quest.c: the saves' copy, user\save_bench)
            psi.EnvironmentVariables["HOS_AUDIO"] = "0";                  // (silent)
            psi.EnvironmentVariables["HOS_NO_SAVE_FOLDER"] = "1";
            psi.EnvironmentVariables["HOS_MASTER_QUEST"] = "0";
            psi.EnvironmentVariables["HOOKSHOT_NO_UPDATE_CHECK"] = "1";
            psi.EnvironmentVariables["HOS_INPUT_LIVE"] = input;           // (host/nn_hid.c: the presses below)
            game = new Process { StartInfo = psi };
            game.ErrorDataReceived += (s, e) => { if (e.Data != null) lock (lines) lines.Add(e.Data); };
            game.Start();
            game.BeginErrorReadLine();
            // (the time left, said all along: from the title screen the test takes AfterTitle seconds; before it, the game's own
            // "start-up: pipelines N of M" lines give the preparation's pace)
            const int secs = 92, AfterTitle = 12 + 27 + 20 + secs;
            Func<int, string> left = t => t >= 90 ? "about " + (t + 30) / 60 + " min left" : t >= 60 ? "about 1 min " + (t - 60) / 10 * 10 + " s left" : "about " + Math.Max(5, t / 5 * 5) + " s left";
            // (1) the title screen: the first frames counted
            var sw = Stopwatch.StartNew();
            Func<bool> atTitle = () => { lock (lines) return lines.Exists(l => l.Contains("frames presented")); };
            double prepT0 = -1; long prepN0 = 0;
            while (!atTitle()) {
                if (!running(1000)) throw new Exception("the game closed before its title screen");
                if (sw.Elapsed.TotalMinutes > 60) throw new Exception("no title screen after an hour");
                Match pm = null;
                lock (lines) for (int k = lines.Count - 1; k >= 0 && k >= lines.Count - 400; k--) {
                    var m = Regex.Match(lines[k], @"start-up: pipelines (\d+) of (\d+)");
                    if (m.Success) { pm = m; break; }
                }
                if (pm == null) { say(sw.Elapsed.TotalSeconds < 30 ? "Starting the game...  " + left(AfterTitle + 20) : "Starting the game..."); continue; }
                long n = long.Parse(pm.Groups[1].Value), all = Math.Max(1, long.Parse(pm.Groups[2].Value));
                double now = sw.Elapsed.TotalSeconds;
                if (prepT0 < 0) { prepT0 = now; prepN0 = n; }
                string eta = "";
                if (n > prepN0 && now - prepT0 >= 20) eta = "  ·  " + left((int)((all - n) * (now - prepT0) / (n - prepN0)) + AfterTitle);
                say("Preparing effects (once) " + (100 * n / all) + "%" + eta);
            }
            say("Title screen...  " + left(AfterTitle));
            if (!running(12000)) throw new Exception("the game closed at its title screen");
            // (2) Continue: the copy of the last save
            int rest = AfterTitle - 12;
            for (int i = 0; i < 6; i++) {
                say("Loading your save...  " + left(rest));
                press("0:A");
                int wait = i < 3 ? 4000 : 5000;
                if (!running(wait)) throw new Exception("the game closed while loading");
                rest -= wait / 1000;
            }
            say("Loading your save...  " + left(rest));
            if (!running(20000)) throw new Exception("the game closed while loading");
            // (3) walking around; measured after its first 12 seconds
            string[] moves = { "LUP/3000", "RLEFT/800", "LUP/2500", "LLEFT/1500", "LUP/3000", "RRIGHT/1200", "LDOWN/2000", "LRIGHT/1500", "LUP/3000", "RLEFT/1500" };
            int from = -1;
            bool exited = false;
            for (int t = 0, i = 0; t < secs; t += 4, i++) {
                if (t >= 12 && from < 0) lock (lines) from = lines.Count;
                press("0:" + moves[i % moves.Length]);
                say("Testing...  " + left(secs - t));
                if (!running(4000)) { exited = true; break; }
            }
            lock (lines) b = Bench.Read(new List<string>(lines), Math.Max(0, from));
            b.HadSave = hadSave; b.Exited = exited;
            if (exited) b.Error = null;
        } catch (Exception ex) {
            b = new Bench { Error = ex.Message };
        } finally {
            try { if (game != null && !game.HasExited) { game.Kill(); game.WaitForExit(10000); } } catch { }
        }
        try { File.Delete(input); } catch { }
        try {
            BeginInvoke((Action)(() => {
                bench = b; benchBusy = false;
                benchButton.Enabled = true; benchButton.Text = "Test again";
                BuildRecommendations(); recPage = null; recScroll = 0;
                ShowPage(0);
                Activate();
            }));
        } catch { }
    }

    float LayoutRec(Graphics g, float w, bool draw) {
        float y = 0, pad = 18;
        Func<string, Font, float, float> hgt = (s, f, ww) => g.MeasureString(s, f, (int)ww).Height;
        // (title and verdict)
        if (draw) Theme.Text_(g, "Recommended for this PC", Theme.Pick(22f, FontStyle.Bold, "Bahnschrift", "Segoe UI"), Color.White, new RectangleF(0, y, w, 30), StringAlignment.Near, StringAlignment.Near);
        y += 34;
        float vh = hgt(recVerdict, Theme.Body, w);
        if (draw) g.DrawString(recVerdict, Theme.Body, new SolidBrush(Theme.Cyan), new RectangleF(0, y, w, vh + 2));
        y += vh + 10;
        // (the PC card)
        string[][] facts = {
            new[] { "Graphics card", (pc.Gpu.Length > 0 ? pc.Gpu : "not found") + (pc.VramMB > 0 ? "  ·  " + pc.VramGB + " GB of video memory" : "") },
            new[] { "Processor", (pc.Cpu.Length > 0 ? pc.Cpu : "unknown") + "  ·  " + pc.Threads + " threads" },
            new[] { "Memory", pc.RamMB > 0 ? pc.RamGB + " GB" : "unknown" },
            new[] { "Screen", pc.ScreenW + " x " + pc.ScreenH + " at " + pc.Hz + " Hz" },
        };
        float cardH = 16 + facts.Length * 24 + 8;
        if (draw) {
            var r = new RectangleF(0, y, w, cardH);
            using (var p = Theme.Round(r, 12)) { using (var b = new SolidBrush(Theme.Card)) g.FillPath(b, p); using (var pen = new Pen(Theme.Line)) g.DrawPath(pen, p); }
            float fy = y + 12;
            foreach (var f in facts) {
                Theme.Text_(g, f[0].ToUpperInvariant(), Theme.Label, Theme.Dim, new RectangleF(pad, fy + 2, 130, 20), StringAlignment.Near, StringAlignment.Near);
                Theme.Text_(g, f[1], Theme.Body, Theme.Text, new RectangleF(pad + 130, fy, w - pad * 2 - 130, 22), StringAlignment.Near, StringAlignment.Near);
                fy += 24;
            }
        }
        y += cardH + 18;
        // (the sections)
        y = RecSection(g, w, y, draw, "GRAPHICS  ·  the Apply button sets these", recGraphics);
        y = RecSection(g, w, y, draw, "MORE > FIXES AND AMD FSR  ·  set them yourself", recFixes);
        if (draw) Theme.Text_(g, "GOOD TO KNOW", Theme.Label, Theme.Cyan, new RectangleF(0, y, w, 18), StringAlignment.Near, StringAlignment.Near);
        y += 24;
        foreach (var n in recNotes) {
            float th = hgt(n[1], Theme.Small, w - 190);
            if (draw) {
                Theme.Text_(g, n[0], Theme.Strong, Theme.Text, new RectangleF(0, y, 180, 22), StringAlignment.Near, StringAlignment.Near);
                g.DrawString(n[1], Theme.Small, new SolidBrush(Theme.Dim), new RectangleF(190, y + 2, w - 190, th + 2));
            }
            y += Math.Max(24, th + 4) + 10;
        }
        return y + 10;
    }

    float RecSection(Graphics g, float w, float y, bool draw, string title, List<RecRow> rows) {
        if (draw) Theme.Text_(g, title, Theme.Label, Theme.Cyan, new RectangleF(0, y, w, 18), StringAlignment.Near, StringAlignment.Near);
        y += 24;
        foreach (var r in rows) {
            float th = g.MeasureString(r.Why, Theme.Small, (int)(w - 190)).Height;
            if (draw) {
                Theme.Text_(g, r.What, Theme.Small, Theme.Dim, new RectangleF(0, y + 3, 180, 20), StringAlignment.Near, StringAlignment.Near);
                Theme.Text_(g, r.Value, Theme.Strong, r.Good ? Color.White : Theme.Amber, new RectangleF(190, y, w - 190, 22), StringAlignment.Near, StringAlignment.Near);
                g.DrawString(r.Why, Theme.Small, new SolidBrush(Theme.Dim), new RectangleF(190, y + 23, w - 190, th + 2));
            }
            y += 23 + th + 10;
            if (draw) using (var pen = new Pen(Theme.A(Theme.Line, 140))) g.DrawLine(pen, 0, y - 5, w, y - 5);
        }
        return y + 12;
    }

    void PaintRecommended(Graphics g, float x) {
        float w = W - LeftW - 72;
        var area = new RectangleF(x, 150, w + 14, 450);   // (Willow Woods: under More's row of pages)
        if (recPage == null) {
            using (var probe = new Bitmap(1, 1)) using (var pg = Graphics.FromImage(probe)) {
                pg.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
                recHeight = LayoutRec(pg, w - 12, false);
            }
            recPage = new Bitmap((int)w, (int)Math.Ceiling(recHeight) + 4);
            using (var pg = Graphics.FromImage(recPage)) {
                pg.SmoothingMode = SmoothingMode.AntiAlias; pg.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
                LayoutRec(pg, w - 12, true);
            }
        }
        recScroll = Math.Max(0, Math.Min(recScroll, Math.Max(0, recHeight - area.Height + 8)));
        var state = g.Save();
        g.SetClip(area);
        g.DrawImageUnscaled(recPage, (int)x, (int)(area.Y + 8 - recScroll));
        g.Restore(state);
        // (scroll bar, and a fade at the bottom while there is more)
        if (recHeight > area.Height) {
            float track = area.Height - 16, bar = Math.Max(30, track * area.Height / recHeight);
            float by = area.Y + 8 + (track - bar) * recScroll / Math.Max(1, recHeight - area.Height + 8);
            using (var p = Theme.Round(new RectangleF(x + w + 6, by, 4, bar), 2)) using (var b = new SolidBrush(Theme.A(Theme.Cyan, 120))) g.FillPath(b, p);
            if (recScroll < recHeight - area.Height)
                using (var b = new LinearGradientBrush(new RectangleF(x, area.Bottom - 40, w, 41), Theme.A(Theme.Bg1, 0), Theme.A(Theme.Bg1, 230), LinearGradientMode.Vertical))
                    g.FillRectangle(b, x, area.Bottom - 40, w, 40);
            Theme.Text_(g, "Scroll for more", Theme.Small, Theme.Faint, new RectangleF(x, area.Bottom - 2, w, 16), StringAlignment.Center, StringAlignment.Near);
        }
    }

    protected override void OnMouseWheel(MouseEventArgs e) {
        base.OnMouseWheel(e);
        if (PageNow == 7) {
            float total = ModItems.Count * (ModListW.RowH + ModListW.Gap) - ModListW.Gap;
            ModScroll = Math.Max(0, Math.Min(ModScroll - e.Delta * 0.5f, Math.Max(0, total - 370)));
        }
        if (PageNow == 0) recScroll = Math.Max(0, Math.Min(recScroll - e.Delta * 0.6f, Math.Max(0, recHeight - 442)));
        if (PageNow == RandoPage) ScrollRando(-e.Delta * 47f / 120);   // (a notch of the wheel: a line of the list)
        if (PageNow == CosmeticPage) ScrollCosmetics(-e.Delta * 47f / 120);
    }

    void OnApplyRecommended() {
        bool envToo = recFixes.Exists(r => r.Env != null);
        if (MessageBox.Show(this, "This sets the Graphics tab to the values shown here. Your current graphics settings are replaced.\n" +
                            (envToo ? "(The test also sets the switches it named in More > Fixes; AMD FSR is left as it is.)" : "(More > Fixes and AMD FSR are left as they are.)") +
                            "\n\nApply?", Fork.Name, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
        loading = true;
        bool vramToo = false;
        foreach (var r in recGraphics) {
            if (r.Key == "__vram") { if (vramSlider != null) { vramSlider.ValueMB = r.Set; vramToo = true; } }
            else if (r.Key != null) SetSetting(r.Key, r.Set);
        }
        foreach (var r in recFixes) {
            Toggle t;
            if (r.Env != null && fixes.TryGetValue(r.Env, out t)) { t.On = r.EnvOn; t.Snap(); }
        }
        loading = false;
        SaveOptions();
        if (envToo || vramToo) SaveEnv();
        MessageBox.Show(this, "Done: the recommended settings are saved. You can still change any of them in the Graphics tab.", Fork.Name,
                        MessageBoxButtons.OK, MessageBoxIcon.Information);
    }

    void PaintFsr(Graphics g, float x) {
        var r = new RectangleF(x, 150, W - LeftW - 72, 340);
        using (var p = Theme.Round(r, 14)) {
            using (var b = new SolidBrush(Theme.Card)) g.FillPath(b, p);
            using (var pen = new Pen(Theme.Line)) g.DrawPath(pen, p);
        }
        Theme.Text_(g, "AMD FSR", Theme.Pick(22f, FontStyle.Bold, "Bahnschrift", "Segoe UI"), Color.White, new RectangleF(r.X + 24, r.Y + 16, 400, 30), StringAlignment.Near, StringAlignment.Near);
        string gpu = Fsr.Gpu();
        int tier = Fsr.Tier(gpu);
        string what = tier == 2 ? "FSR 4 upscaling and FSR Redstone frame generation are made for this card."
                    : tier == 1 ? "FSR 4 upscaling works on this card. FSR frame generation needs a Radeon RX 9000."
                    : "FSR 4 needs an AMD Radeon RX 6000 or newer. FSR 3.1 works on every card without these files.";
        Theme.Text_(g, "Graphics card: " + (gpu.Length > 0 ? gpu : "unknown"), Theme.Body, Theme.Cyan, new RectangleF(r.X + 24, r.Y + 52, r.Width - 48, 22), StringAlignment.Near, StringAlignment.Near);
        Theme.Text_(g, what, Theme.Body, Theme.Text, new RectangleF(r.X + 24, r.Y + 76, r.Width - 48, 22), StringAlignment.Near, StringAlignment.Near);
        float y = r.Y + 116;
        foreach (var f in Fsr.Files) {
            string path = Path.Combine(dir, f[0]);
            bool have = File.Exists(path);
            string ver = "";
            if (have) try { ver = FileVersionInfo.GetVersionInfo(path).FileVersion ?? ""; } catch { }
            using (var b = new SolidBrush(have ? Theme.Green : Theme.Amber)) g.FillEllipse(b, r.X + 26, y + 6, 9, 9);
            Theme.Text_(g, f[1] + (have ? "  ·  installed" + (ver.Length > 0 ? " (" + ver.Trim() + ")" : "") : "  ·  missing"), Theme.Body,
                        have ? Theme.Text : Theme.Dim, new RectangleF(r.X + 44, y, r.Width - 68, 22), StringAlignment.Near, StringAlignment.Near);
            y += 28;
        }
        Theme.Text_(g, "One click: the files are downloaded from AMD's official GitHub (about 110 MB), checked (signed by AMD) and put in " +
                    "the game folder. Then choose AMD FSR 4 as the Upscaler (Graphics tab, or in game with Insert).",
                    Theme.Small, Theme.Dim, new RectangleF(r.X + 24, y + 10, r.Width - 48, 40), StringAlignment.Near, StringAlignment.Near);
        Theme.Text_(g, fsrLine, Theme.Small, fsrLineColor, new RectangleF(r.X + 24, r.Bottom - 34, r.Width - 48, 22), StringAlignment.Near, StringAlignment.Near);
    }

    void OnFsrDownload() {
        if (fsrBusy) return;
        foreach (var pr in Process.GetProcessesByName(Path.GetFileNameWithoutExtension(Fork.GameExe))) {
            string exe = "";
            try { exe = pr.MainModule.FileName; } catch { }
            if (exe.Length > 0 && string.Equals(Path.GetDirectoryName(exe), dir, StringComparison.OrdinalIgnoreCase)) {
                fsrLine = "Close the game first: its files are in use."; fsrLineColor = Theme.Amber; return;
            }
        }
        fsrBusy = true; fsrButton.Enabled = false;
        fsrLine = "Downloading..."; fsrLineColor = Theme.Cyan;
        new Thread(() => {
            string done;
            Color col;
            try {
                long all = 0;
                foreach (var f in Fsr.Files) all += long.Parse(f[2]);
                long got = 0;
                var tmp = new List<string>();
                foreach (var f in Fsr.Files) {
                    string part = Path.Combine(dir, f[0] + ".download");
                    tmp.Add(part);
                    using (var c = new WebClient()) {
                        c.Headers[HttpRequestHeader.UserAgent] = "WillowWoods-launcher";
                        long before = got;
                        var ev = new ManualResetEvent(false); Exception err = null;
                        c.DownloadProgressChanged += (s, e) => {
                            long now = before + e.BytesReceived;
                            try { BeginInvoke((Action)(() => { fsrLine = "Downloading  " + (now >> 20) + " / " + (all >> 20) + " MB"; })); } catch { }
                        };
                        c.DownloadFileCompleted += (s, e) => { err = e.Error; ev.Set(); };
                        c.DownloadFileAsync(new Uri(Fsr.Base + f[0]), part);
                        ev.WaitOne();
                        if (err != null) throw err;
                    }
                    got += new FileInfo(part).Length;
                    if (!Fsr.SignedByAmd(part)) throw new Exception(f[0] + " is not signed by AMD: not installed");
                }
                for (int i = 0; i < Fsr.Files.Length; i++) {
                    string target = Path.Combine(dir, Fsr.Files[i][0]);
                    if (File.Exists(target)) File.Delete(target);
                    File.Move(tmp[i], target);
                }
                done = "Done: AMD FSR is installed. Choose AMD FSR 4 as the Upscaler."; col = Theme.Green;
            } catch (Exception ex) {
                foreach (var f in Fsr.Files) try { File.Delete(Path.Combine(dir, f[0] + ".download")); } catch { }
                done = "Could not install AMD FSR: " + ex.Message; col = Theme.Red;
            }
            try { BeginInvoke((Action)(() => { fsrLine = done; fsrLineColor = col; fsrBusy = false; fsrButton.Enabled = true; })); } catch { }
        }) { IsBackground = true }.Start();
    }

    void OnImport() {
        OpenFolder(Path.Combine(dir, "SAVE FOLDER"));
        MessageBox.Show(this, "Put saves from another emulator here (the folder holding slot_00, slot_01… or a folder above it).\n" +
                        "They are copied into the game at the next start, and the saves you had are kept in a backup folder.\n\n" +
                        "They become the normal game's save, not the randomizer's: to play them, Choose game and save > Normal game.",
                        "Import saves", MessageBoxButtons.OK, MessageBoxIcon.Information);
    }

    // ---- (Mako 4.0) Send logs: the player's words and the game's last logs, to the Mako server's private reports channel ----
    // (the Discord webhook is launcher\report_webhook.txt, embedded at build time and kept out of the public source)
    static string ReportHook() {
        try {
            using (var st = typeof(LauncherForm).Assembly.GetManifestResourceStream("report_webhook.txt"))
                if (st != null) using (var r = new StreamReader(st)) return r.ReadToEnd().Trim();
        } catch { }
        return "";
    }

    // (the Windows account's name appears in the logs' paths: replaced before anything leaves the PC)
    static string Scrub(string text) {
        string name = Environment.UserName ?? "";
        string home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile) ?? "";
        if (home.Length > 3) text = Regex.Replace(text, Regex.Escape(home), @"C:\Users\<user>", RegexOptions.IgnoreCase);
        if (name.Length >= 3) text = Regex.Replace(text, @"(?<![A-Za-z0-9])" + Regex.Escape(name) + @"(?![A-Za-z0-9])", "<user>", RegexOptions.IgnoreCase);
        return text;
    }

    void OnSendLogs() {
        string hook = ReportHook();
        if (hook.Length == 0) {
            MessageBox.Show(this, "Sending logs is not set up in this build. Open the game folder and send logs\\hookshot_log.txt on the Willow Woods Discord.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }
        string stamp = Path.Combine(dir, "user", "report_last.txt");
        try {
            if (File.Exists(stamp) && (DateTime.UtcNow - File.GetLastWriteTimeUtc(stamp)).TotalMinutes < 5) {
                MessageBox.Show(this, "A report was sent a moment ago. Wait a few minutes before sending another.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
        } catch { }
        var logs = new List<string>();
        // (Mako 4.1.1: the game writes its logs in logs\ since the Longshot merge; a game from before, beside it)
        foreach (var n in new[] { "hookshot_log.txt", "hookshot_log.1.txt" }) {
            string inLogs = Path.Combine("logs", n);
            if (File.Exists(Path.Combine(dir, inLogs))) logs.Add(inLogs);
            else if (File.Exists(Path.Combine(dir, n))) logs.Add(n);
        }
        if (logs.Count == 0) {
            MessageBox.Show(this, "There is no game log yet: start the game once, then send.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }

        using (var f = new Form()) {
            f.Text = "Send logs"; f.FormBorderStyle = FormBorderStyle.FixedDialog; f.MaximizeBox = false; f.MinimizeBox = false;
            f.StartPosition = FormStartPosition.CenterParent; f.ClientSize = new Size(520, 330); f.BackColor = Theme.Bg1; f.ForeColor = Theme.Text;
            f.Font = new Font("Segoe UI", 9.5f);
            var head = new Label { Text = "What went wrong? Where were you in the game, and what happened?", AutoSize = false, Bounds = new Rectangle(16, 14, 488, 22) };
            var box = new TextBox { Multiline = true, ScrollBars = ScrollBars.Vertical, MaxLength = 1500, Bounds = new Rectangle(16, 40, 488, 150),
                                    BackColor = Theme.Card, ForeColor = Theme.Text, BorderStyle = BorderStyle.FixedSingle };
            var what = new Label { AutoSize = false, Bounds = new Rectangle(16, 198, 488, 74), ForeColor = Theme.Dim,
                                   Text = "Sent to the Willow Woods team's private channel: your text, the game's last logs (" + string.Join(", ", logs) + "), " +
                                          "your graphics card, processor, memory, Windows and driver versions, Willow Woods version and settings. Your Windows account name is removed from the logs. " +
                                          "Nothing else: no saves, no game files." };
            var send = new Button { Text = "Send", Bounds = new Rectangle(300, 284, 100, 32), FlatStyle = FlatStyle.Flat, BackColor = Theme.Blue, ForeColor = Color.White };
            var cancel = new Button { Text = "Cancel", Bounds = new Rectangle(404, 284, 100, 32), FlatStyle = FlatStyle.Flat, BackColor = Theme.Card, ForeColor = Theme.Text, DialogResult = DialogResult.Cancel };
            send.Click += (s, e) => {
                if (box.Text.Trim().Length < 5) { MessageBox.Show(f, "Describe the problem in a few words first.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
                f.DialogResult = DialogResult.OK;
            };
            f.Controls.AddRange(new Control[] { head, box, what, send, cancel });
            f.AcceptButton = null; f.CancelButton = cancel;
            if (f.ShowDialog(this) != DialogResult.OK) return;
            string problem = box.Text.Trim();
            string err = SendReport(hook, problem, logs);
            if (err == null) {
                try { Directory.CreateDirectory(Path.Combine(dir, "user")); File.WriteAllText(stamp, DateTime.UtcNow.ToString("o")); } catch { }
                MessageBox.Show(this, "Sent. Thank you: the Willow Woods team will read it.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
            } else
                MessageBox.Show(this, "The report could not be sent:\n" + err + "\n\nYou can send logs\\hookshot_log.txt (game folder) on the Willow Woods Discord instead.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    string SendReport(string hook, string problem, List<string> logs) {
        try {
            var pc = PcInfo.Read();
            string ver = Installed();   // (as the update check: a patch's tag older than this launcher's release is left over from before a rebuild)
            // (the logs, zipped: a log is under 1 MB, about 100 KB zipped)
            byte[] zip;
            using (var ms = new MemoryStream()) {
                using (var za = new System.IO.Compression.ZipArchive(ms, System.IO.Compression.ZipArchiveMode.Create, true)) {
                    // (Mako 4.1.1) a summary first: the PC, the settings and what the logs say, read in seconds (ReportSummary)
                    try {
                        var se = za.CreateEntry("summary.txt", System.IO.Compression.CompressionLevel.Optimal);
                        using (var w = new StreamWriter(se.Open(), new UTF8Encoding(false))) w.Write(Scrub(ReportSummary.Build(dir, pc, ver, problem, logs)));
                    } catch { }
                    foreach (var n in logs) {
                        string text;
                        using (var fs = new FileStream(Path.Combine(dir, n), FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                        using (var r = new StreamReader(fs, Encoding.UTF8)) text = r.ReadToEnd();
                        var e = za.CreateEntry(Path.GetFileName(n), System.IO.Compression.CompressionLevel.Optimal);
                        using (var w = new StreamWriter(e.Open(), new UTF8Encoding(false))) w.Write(Scrub(text));
                    }
                }
                zip = ms.ToArray();
            }
            string clean = Scrub(problem).Replace("```", "` ` `");
            string content = "**Report** · Willow Woods " + ver + (Fork.Label.Length > 0 ? " (launcher " + Fork.Label + ")" : "") + "\n" +
                             "GPU: " + (pc.Gpu.Length > 0 ? pc.Gpu : "?") + (pc.VramMB > 0 ? " (" + pc.VramGB + " GB)" : "") +
                             " · CPU: " + (pc.Cpu.Length > 0 ? pc.Cpu : "?") + " (" + pc.Threads + " threads) · RAM: " + pc.RamGB + " GB · Screen: " +
                             pc.ScreenW + "x" + pc.ScreenH + " " + pc.Hz + " Hz\n```\n" + clean + "\n```";
            if (content.Length > 1990) content = content.Substring(0, 1986) + "\n```";
            string json = "{\"content\":" + JsonString(content) + ",\"allowed_mentions\":{\"parse\":[]}}";
            string boundary = "----mako" + Guid.NewGuid().ToString("N");
            byte[] body;
            using (var ms = new MemoryStream()) {
                Action<string> put = t => { var b = Encoding.UTF8.GetBytes(t); ms.Write(b, 0, b.Length); };
                put("--" + boundary + "\r\nContent-Disposition: form-data; name=\"payload_json\"\r\nContent-Type: application/json\r\n\r\n" + json + "\r\n");
                put("--" + boundary + "\r\nContent-Disposition: form-data; name=\"files[0]\"; filename=\"mako-logs.zip\"\r\nContent-Type: application/zip\r\n\r\n");
                ms.Write(zip, 0, zip.Length);
                put("\r\n--" + boundary + "--\r\n");
                body = ms.ToArray();
            }
            var req = (HttpWebRequest)WebRequest.Create(hook);
            req.Method = "POST"; req.ContentType = "multipart/form-data; boundary=" + boundary; req.UserAgent = "WillowWoods-launcher"; req.Timeout = 30000;
            req.ContentLength = body.Length;
            using (var rs = req.GetRequestStream()) rs.Write(body, 0, body.Length);
            using (var resp = (HttpWebResponse)req.GetResponse()) { }
            return null;
        } catch (WebException we) {
            var hr = we.Response as HttpWebResponse;
            return hr != null ? "the server answered " + (int)hr.StatusCode : we.Message;
        } catch (Exception ex) { return ex.Message; }
    }

    static string JsonString(string t) {
        var sb = new StringBuilder("\"");
        foreach (char c in t) {
            if (c == '"') sb.Append("\\\"");
            else if (c == '\\') sb.Append("\\\\");
            else if (c == '\n') sb.Append("\\n");
            else if (c == '\r') { }
            else if (c == '\t') sb.Append("\\t");
            else if (c < 0x20) sb.Append("\\u").Append(((int)c).ToString("x4"));
            else sb.Append(c);
        }
        return sb.Append('"').ToString();
    }

    // (a game folder copied to a PC with another CPU: the game is built for the CPU of the PC that built it (nx2/build.py,
    // -march=native), and on a CPU without one of its instructions it stopped at once with no word of why. The build notes
    // what it was built for beside the game (nx2/host_cpu.py write_cpu_record, hookshot_cpu.txt); a folder without the note
    // (built before it) is played as before. builder/setup/setup.c asks the same when the folder's hookshot.exe starts the game)
    [DllImport("kernel32.dll")] static extern bool IsProcessorFeaturePresent(int feature);
    const int PfAvx2 = 40;   // (PF_AVX2_INSTRUCTIONS_AVAILABLE: x86-64-v3, as nx2/host_cpu.py host_march asks)

    // What to say before Play when the game in dir was built for another CPU than thisCpu (its name as Windows gives it), or
    // null. avx2: this CPU has x86-64-v3's instructions
    public static string CopiedGame(string dir, string thisCpu, bool avx2) {
        string note = null;
        foreach (string at in new[] { Path.Combine(dir, "bin", "hookshot_cpu.txt"), Path.Combine(dir, "hookshot_cpu.txt") })
            if (File.Exists(at)) { try { note = File.ReadAllText(at, Encoding.UTF8); } catch { } break; }
        if (note == null) return null;
        string builtFor = "", cpu = "";
        foreach (string raw in note.Split('\n')) {
            string line = raw.Trim();
            if (line.StartsWith("built_for=")) builtFor = line.Substring(10).Trim();
            else if (line.StartsWith("cpu=")) cpu = Regex.Replace(line.Substring(4), @"\s+", " ").Trim();
        }
        string here = Regex.Replace(thisCpu ?? "", @"\s+", " ").Trim();
        bool other = builtFor == "native" ? cpu.Length > 0 && here.Length > 0 && !string.Equals(cpu, here, StringComparison.OrdinalIgnoreCase)
                   : builtFor == "x86-64-v3" && !avx2;
        if (!other) return null;
        return "This game was built on another PC" + (cpu.Length > 0 ? " (its processor: " + cpu + ")" : "") + ", and it is made for " +
               "that PC's processor. On this PC" + (here.Length > 0 ? " (" + here + ")" : "") + " it may close or crash as it starts.\n\n" +
               "To fix it, build the game again on this PC with the Willow Woods Builder (it needs your game file). Your saves " +
               "and settings stay.\n\nStart it anyway?";
    }

    static string ThisCpu() {
        try {
            using (var c = Microsoft.Win32.Registry.LocalMachine.OpenSubKey(@"HARDWARE\DESCRIPTION\System\CentralProcessor\0"))
                if (c != null) return (c.GetValue("ProcessorNameString") as string) ?? "";
        } catch { }
        return "";
    }

    static bool HasAvx2() { try { return IsProcessorFeaturePresent(PfAvx2); } catch { return true; } }

    void OnPlay() { OnPlay(mqMode); }
    void OnPlay(bool masterQuest) {
        if (StopForUpdate()) return;
        string exe = Path.Combine(dir, Fork.GameExe);
        if (!File.Exists(exe)) {
            MessageBox.Show(this, "The game is not in this folder:\n" + dir + "\n\nThe launcher must sit beside it.", Fork.Name,
                            MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }
        if (GameRunning()) { MessageBox.Show(this, "The game is already running.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
        string copied = CopiedGame(dir, ThisCpu(), HasAvx2());
        if (copied != null && MessageBox.Show(this, copied, Fork.Name, MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) != DialogResult.Yes)
            return;
        if (SaveBackup.Found(dir) == null && !BackupMade()) return;   // (its drive can be gone)
        if (!Recovered()) return;
        string twice = SaveSlots.Twice(dir, masterQuest ? "save_mq" : settings.ContainsKey("rando_on") && settings["rando_on"].Value != 0 ? "save_rando" : "save");
        if (twice != null) {
            MessageBox.Show(this, twice, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }
        bool rando = !masterQuest && settings.ContainsKey("rando_on") && settings["rando_on"].Value != 0;
        if (rando) {   // (a save's own seed is never changed or lost without an answer: SaveSlots.PlaySeed)
            // (a seed tool still running, left by a launcher closed by force, has ended before PlaySeed copies the seed there
            //  is. What it says, or a failure, changes nothing: as before there was a wait)
            RunAtPlay("rando_seed.py", "rando-seed", true, null, "--wait",
                      "An earlier seed is still being finished. Play goes on when it is done.");
            bool start;
            try {
                start = SaveSlots.PlaySeed(dir, AskSeed, delegate(string words) {
                    LoadAll(); Invalidate();
                    MessageBox.Show(this, words, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                }, RunRandomizer);
            } catch (Exception ex) {   // (not started: the seed there may not be the save's)
                start = false;
                MessageBox.Show(this, "The game was not started:\n\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            LoadAll(); Invalidate();
            if (!start) return;
        }
        if (!RunCosmetics()) return;
        if (!masterQuest && !CoopBeforePlay()) return;
        if (!masterQuest && !RunCoop()) return;
        if (StopForUpdate()) return;   // (and once more)
        if (!masterQuest && !CoopStartServer()) return;
        try { Directory.CreateDirectory(Path.GetDirectoryName(PlayedFile)); File.WriteAllText(PlayedFile, PlayStamp()); } catch { }   // (what Continue compares with: PlayStamp)
        try {
            var psi = new ProcessStartInfo(exe) { WorkingDirectory = dir, UseShellExecute = false };
            psi.EnvironmentVariables["HOOKSHOT_NO_UPDATE_CHECK"] = "1";   // (the launcher did it)
            psi.EnvironmentVariables["HOS_MASTER_QUEST"] = masterQuest ? "1" : "0";   // (Mako: host/master_quest.c, its own saves)
            Process.Start(psi);
            Close();
        } catch (Exception ex) { MessageBox.Show(this, "The game could not start:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Error); }
    }

    // (the randomizer: a seed's chests are placed by <game folder>\rando\rando_seed.py (tools/rando in the source: the build puts
    // it there), run with the player's Python before the game starts. It writes mods\rando-seed, does nothing when that is
    // already this seed's. With the randomizer off it is not run. What it said is kept in rando\last_run.txt.
    // What went wrong, or null: OnPlay asks, once the save's own seed is back)
    string RunRandomizer() {
        bool on = settings.ContainsKey("rando_on") && settings["rando_on"].Value != 0;
        // (off: the seed is left where it is and the game leaves it out, host/mods.c, so that going from the normal game to
        // the randomizer and back makes no seed again. Master Quest leaves it out too)
        if (!on || mqMode) return null;
        return RunAtPlay("rando_seed.py", "rando-seed", on, "last_run.txt");
    }

    // (cosmetics: the tunics' colours are written by <game folder>\rando\rando_cosmetics.py (tools/rando in the source), as the
    // seed is: mods\cosmetics, nothing done when it is already these colours', taken away when every colour is the game's own.
    // What it said is kept in rando\last_cosmetics.txt)
    bool RunCosmetics() {
        bool on = false;
        foreach (var s in cosmetics.Values) on |= s.Value != 0;
        string problem = RunAtPlay("rando_cosmetics.py", "cosmetics", on, "last_cosmetics.txt");
        return problem == null || Anyway("The cosmetic colours could not be written", problem);
    }

    // (co-op, Squadala!'s module (hookshot_coop.dll beside the game, https://github.com/daurosk/oot-remake-multiplayer by daurosk and
    // others): <game folder>\rando\coop_prepare.py (tools/coop in the source) names the seed for the co-op's seed gate and joins the
    // co-op pack's rows into the seed's tables, after the seed and the cosmetics are written. Without the module it is not run.
    // What it said is kept in rando\last_coop.txt)
    bool RunCoop() {
        if (!File.Exists(Path.Combine(dir, "hookshot_coop.dll"))) return true;
        // (co-op Off, the Co-op page's default: nothing of co-op runs at Play. The co-op module ships in every game folder since
        // co-op came in the release, and a player alone gets the seed as the randomizer made it)
        if (coop == null || coop.Mode == "off") return true;
        string problem = RunAtPlay("coop_prepare.py", "rando-seed", true, "last_coop.txt", "");
        return problem == null || Anyway("The game could not be made ready for co-op (the other players may show as fairies, or a join be refused)", problem);
    }

    // (PlaySeed's questions: the answer, "" for none. A default that changes nothing)
    string AskSeed(string what, string words, string save) {
        LoadAll(); Invalidate();   // (its settings can have been put back)
        if (what == "seed")
            using (var ask = new SeedDiffForm(save, SaveSlots.SeedChanges(dir, save))) {
                ask.ShowDialog(this);
                return ask.Answer == 0 ? "own" : ask.Answer == 1 ? "new" : "";
            }
        if (what == "keep")
            return MessageBox.Show(this, words, Fork.Name, MessageBoxButtons.RetryCancel, MessageBoxIcon.Error) == DialogResult.Retry ? "again" : "";
        if (what == "moved") words = "Your items have moved:\n\n" + words + "\n\nStart the game anyway?";
        if (what == "failed" && words.Contains("or leave Archipelago (rando_seed.py --ap-leave")) {   // (rando_seed.py ap_gives: its message's end, RunAtPlay keeps the last 900 letters)
            MessageBox.Show(this, "Your Archipelago game was made with other Randomizer settings than the ones set now, so its seed can't be built.\n\n" +
                            "Put the settings back as they were when your list for Archipelago was made, or press Leave on the Archipelago bar " +
                            "(Randomizer page) to play without it.\n\nThe game was not started.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return "";
        }
        if (what == "failed") words = "The randomizer seed could not be made:\n\n" + words + "\n\nStart the game anyway?";
        return MessageBox.Show(this, words, Fork.Name, MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) == DialogResult.Yes ? "yes" : "";
    }
    // (what failed and why: false, the player chose not to start the game)
    bool Anyway(string failed, string problem) {
        return MessageBox.Show(this, failed + ":\n\n" + problem + "\n\nStart the game anyway?", Fork.Name,
                               MessageBoxButtons.YesNo, MessageBoxIcon.Warning) == DialogResult.Yes;
    }

    // ---- the Co-op page (Willow Woods, asked 2026-12-05): CoopSetup holds its choices and files ----
    bool CoopHere { get { return File.Exists(Path.Combine(dir, "hookshot_coop.dll")); } }
    CoopSetup.State coop;
    Selector coopMode;
    Btn coopPuppetBtn;
    const float CoopHostY = 188, CoopJoinY = 306, CoopPuppetY = 424, CoopCardH = 108;
    void BuildCoopPage(float cx, float cw, float colW) {
        coop = CoopSetup.Load(dir);
        coopMode = new Selector { Key = "coop_mode", Label = "Co-op", Items = new[] { "Off", "Host", "Join" }, Values = new[] { 0, 1, 2 }, Page = CoopPage,
                                  Index = coop.Mode == "host" ? 1 : coop.Mode == "join" ? 2 : 0,
                                  HelpText = "Off: Play starts the game alone. Host: Play starts the co-op server on this PC, then the game, and the others join it. Join: Play starts the game and joins the host of the invite you pasted.",
                                  R = new RectangleF(cx, 112, colW, 62) };
        coopMode.Changed = s => { coop.Mode = s.Value == 1 ? "host" : s.Value == 2 ? "join" : "off"; CoopSave(); };
        widgets.Add(coopMode);
        widgets.Add(new CoopCard { Title = "Your name", Page = CoopPage, R = new RectangleF(cx + colW + 14, 112, colW, 62), Lines = () => new[] { coop.Name } });
        widgets.Add(new CoopCard { Title = "Host", Page = CoopPage, R = new RectangleF(cx, CoopHostY, cw, CoopCardH), Lit = () => coop.Mode == "host", Lines = CoopHostLines });
        widgets.Add(new CoopCard { Title = "Join", Page = CoopPage, R = new RectangleF(cx, CoopJoinY, cw, CoopCardH), Lit = () => coop.Mode == "join", Lines = CoopJoinLines });
        widgets.Add(new CoopCard { Title = "Other players' Link", Page = CoopPage, R = new RectangleF(cx, CoopPuppetY, cw, CoopCardH), Lines = CoopPuppetLines });
        widgets.Add(new Btn { Text = "Change...", R = new RectangleF(cx + colW + 14 + colW - 104, 125, 92, 36), Page = CoopPage, Font = Theme.Label, Click = OnCoopName });
        widgets.Add(new Btn { Text = "Copy invite", Style = Btn.Kind.Primary, R = new RectangleF(cx + cw - 180, CoopHostY + 58, 166, 38), Page = CoopPage, Click = OnCoopCopyInvite });
        widgets.Add(new Btn { Text = "Paste invite", Style = Btn.Kind.Primary, R = new RectangleF(cx + cw - 180, CoopJoinY + 58, 166, 38), Page = CoopPage, Click = OnCoopPasteInvite });
        coopPuppetBtn = new Btn { Text = "Make", R = new RectangleF(cx + cw - 180, CoopPuppetY + 58, 166, 38), Page = CoopPage, Click = () => CoopMakePuppet(true) };
        widgets.Add(coopPuppetBtn);
        widgets.Add(new Btn { Text = "Co-op is Squadala! by daurosk and contributors (GPL-3.0)", Style = Btn.Kind.Link, R = new RectangleF(cx, 548, 420, 22), Page = CoopPage,
                              Click = () => OpenUrl("https://github.com/daurosk/oot-remake-multiplayer") });
        CoopSyncPuppetBtn();
    }
    void CoopSave() {
        try { CoopSetup.Save(dir, coop); } catch (Exception ex) { MessageBox.Show(this, "The co-op choices could not be saved:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning); }
        Invalidate();
    }
    void CoopSyncPuppetBtn() {
        if (coopPuppetBtn != null) coopPuppetBtn.Text = CoopSetup.PuppetState(dir) == CoopSetup.Puppet.None ? "Make" : "Make again";
    }
    string CoopSeedId() { return settings.ContainsKey("rando_on") && settings["rando_on"].Value != 0 && randoSeed != 0 ? SeedId() : ""; }
    string coopAddr, coopVpn; DateTime coopAddrAt;   // (this PC's addresses, looked up at most every 5 s: the page paints often)
    void CoopLookUp() {
        if (coopAddr != null && (DateTime.Now - coopAddrAt).TotalSeconds <= 5) return;
        coopAddr = CoopSetup.LanAddress() ?? ""; coopVpn = CoopSetup.VpnAddress(); coopAddrAt = DateTime.Now;
    }
    string[] CoopHostLines() {
        CoopLookUp();
        string seed = CoopSeedId();
        return new[] { (coopAddr.Length > 0 ? coopAddr : "No home network found") + ":" + coop.Port + "   ·   " +
                           (coopVpn != null ? CoopSetup.VpnName(coopVpn) + " " + coopVpn + "   ·   " : "") + (seed.Length > 0 ? "seed " + seed : "Randomizer off"),
                       "Copy invite opens the co-op server's window and copies an invite that works from anywhere.",
                       "Leave that window open while you play: a player's answer code is pasted there." };
    }
    string[] CoopJoinLines() {
        CoopLookUp();
        string vpn = CoopSetup.VpnServer(coop.JoinServer, coopVpn);
        return new[] { vpn != null ? "Joining the host through " + CoopSetup.VpnName(vpn.Substring(0, vpn.LastIndexOf(':'))) + " (" + vpn + ")" :
                           coop.JoinCode.Length > 0 ? "Joining the host of your invite (over the internet, or in your home)" :
                           coop.JoinServer.Length > 0 ? "Joining " + CoopSetup.HomeServer(coop.JoinServer) : "No invite pasted yet",
                       "Paste invite takes the host's address, password, Randomizer settings and seed.",
                       "If your game shows an answer code, send it to the host: it is copied for you." };
    }
    string[] CoopPuppetLines() {
        var ps = CoopSetup.PuppetState(dir);
        bool tool = File.Exists(CoopSetup.PuppetTool(dir));
        return new[] { ps == CoopSetup.Puppet.Ready ? "Ready" : ps == CoopSetup.Puppet.Old ? "Made with an older tool: made again at the next co-op Play" :
                           tool ? "Not made yet: made at the first co-op Play, or now" : "Its tool is not in this game folder (coop\\puppet_pack)",
                       "Made once from your own game's files, in a few minutes.",
                       "Without it the other players show as fairies." };
    }
    void OnCoopName() {
        string n = TextAsk.Ask(this, "Co-op", "Your name in co-op (1 to 16 characters):", coop.Name, "OK");
        if (n == null) return;
        if (!CoopSetup.ValidName(n)) { MessageBox.Show(this, "A name has 1 to 16 characters.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
        coop.Name = n.Trim();
        CoopSave();
    }
    // (the invite: the server's window is started first when it is not up (its invite code needs the running server: this
    //  PC's internet address as the router shows the server's port), then the code it wrote is waited for, a few seconds)
    void OnCoopCopyInvite() {
        if (coop.Mode != "host") { coop.Mode = "host"; coopMode.Set(1, false); }
        CoopSave();
        bool running = CoopServerRunning();
        if (!running) {
            try { File.Delete(CoopSetup.InviteFile(dir)); } catch { }
            if (!CoopStartServer() || !CoopServerRunning()) return;
        }
        string code = "", why = "";
        bool known = false;
        Cursor = Cursors.WaitCursor;
        try {
            var until = DateTime.Now.AddSeconds(running ? 1 : 20);
            while (!(known = CoopSetup.ReadInviteFile(dir, out code, out why)) && DateTime.Now < until && CoopServerRunning()) {
                Application.DoEvents(); System.Threading.Thread.Sleep(100);
            }
        } finally { Cursor = Cursors.Default; }
        string addr = CoopSetup.LanAddress(), vpn = CoopSetup.VpnAddress();
        if (code.Length == 0 && addr == null && vpn == null) {
            MessageBox.Show(this, "No invite could be made: this PC is on no network that the others could join" + (why.Length > 0 ? " (" + why + ")" : "") +
                            ". Connect it to the internet or your home network, close the co-op server's window and press Copy invite again.",
                            Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }
        string invite = CoopSetup.MakeInvite(code, addr, coop.Port, coop.HostPassword, CoopSeedId(), vpn);
        try { Clipboard.SetText(invite); } catch (Exception ex) { MessageBox.Show(this, "The invite could not be copied:\n" + ex.Message, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
        string reach = code.Length > 0
            ? "It works from anywhere: players over the internet and players in your home. It stops working when the co-op server's window closes; " +
              "if you start it again, press Copy invite again and send the new invite."
            : "It works only for players in your home (or on a VPN with you)" +
              (known ? ": your internet address could not be learned" + (why.Length > 0 ? " (" + why + ")" : "") + "." : ": the co-op server's window gave no internet invite.");
        MessageBox.Show(this, "The invite is copied:\n\n" + invite + "\n\n" + reach + "\n\n" +
                        "Send it to the other players in a private message. On their PC: the launcher's Co-op page, Paste invite, then Play once your game is in play.\n\n" +
                        "If a player's game shows an ANSWER CODE (their router or yours blocked the way in), they send it to you: paste it into the co-op server's window " +
                        "(right-click) and press Enter.\n\n" +
                        "If a player still can't connect (their game says it found no way in), some internet connections block every way in. " +
                        "Then you both install the same free VPN, Radmin VPN or Tailscale, and join the same network in it. Press Copy invite again " +
                        "and send the new invite: it holds your VPN address too, and their game goes through the VPN by itself.\n\n" +
                        "If Windows asks whether coop_server may use the network, tick Private networks, then Allow (if Windows calls your home network Public, tick Public too).\n\n" +
                        "Keep the invite among your players: it holds your internet address, and its password lets them in.",
                        Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
    }
    void OnCoopPasteInvite() {
        string text = "";
        try { text = Clipboard.ContainsText() ? Clipboard.GetText() : ""; } catch { }
        string server, code, password, seedId;
        string bad = CoopSetup.ReadInvite(text, out server, out code, out password, out seedId);
        int seed = 0; int[] v = null;
        if (bad == null && seedId.Length > 0) {
            var counts = new int[RandoRows.Length - 1];
            for (int i = 1; i < RandoRows.Length; i++) counts[i - 1] = ((string[])RandoRows[i][2]).Length;
            string why = RandoId.Read(seedId, counts, out seed, out v);
            if (why != null) bad = "its seed ID is not one: " + why + " (an invite from an older or newer launcher?)";
        }
        if (bad != null) { MessageBox.Show(this, "That is not a co-op invite: " + bad + ".", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
        string mine = CoopSeedId();
        bool change = seedId.Length > 0 ? seedId != mine : settings.ContainsKey("rando_on") && settings["rando_on"].Value != 0;
        if (change && MessageBox.Show(this, (code.Length > 0 ? "Join the host of this invite?" : "Join " + server + "?") + "\n\n" +
                (seedId.Length > 0 ? "Your Randomizer settings and seed become the host's (seed " + seedId + "): both games must have the same seed. Your own settings are replaced; copy your seed ID first if you want them back later."
                                   : "The host plays without the randomizer: the Randomizer is turned off here.") +
                "\n\nA save made with another seed asks before Play changes its seed.",
                Fork.Name, MessageBoxButtons.OKCancel, MessageBoxIcon.Question) != DialogResult.OK) return;
        if (seedId.Length > 0) { if (seedId != mine) ApplySeedId(seed, v); }
        else if (change) { SetSetting("rando_on", 0); SaveOptions(); }
        coop.JoinServer = server; coop.JoinCode = code; coop.JoinPassword = password; coop.Mode = "join";
        coopMode.Set(2, false);
        CoopSave();
        LoadAll(); Invalidate();
    }
    // (the puppet pack: Squadala!'s tool run with the player's Python on this folder's romfs. asked: the button; else at a co-op
    //  Play when it is missing or made with another tool. False: not made, and the player chose not to go on)
    bool CoopMakePuppet(bool asked) {
        string tool = CoopSetup.PuppetTool(dir), romfs = Path.Combine(dir, "romfs");
        if (!File.Exists(tool) || !Directory.Exists(romfs)) {
            string why = !File.Exists(tool) ? "Its tool is not in this game folder (coop\\puppet_pack\\build.py)." : "This game folder has no romfs folder to make it from.";
            if (asked) { MessageBox.Show(this, "The other players' Link can't be made here: " + why, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning); return false; }
            return Anyway("The other players' Link can't be made", why + " The others will show as fairies.");
        }
        string said = "", problem = null;
        Cursor = Cursors.WaitCursor;
        bool enabledBefore = Enabled;
        Enabled = false; atPlay = true;
        busyLine = "Making the other players' Link from your game's files: a few minutes...";
        Invalidate();
        try {
            foreach (string python in Pythons()) {
                try {
                    var psi = new ProcessStartInfo(python, "-I -X utf8 \"" +tool + "\" --romfs \"" + romfs + "\" --mod-dir \"" + CoopSetup.PuppetDir(dir) + "\"") {
                        WorkingDirectory = dir, UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true,
                        StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8 };   // (and -X utf8: a path with Ł or テ stopped the tool under the code page)
                    var output = new StringBuilder();
                    using (var p = new Process { StartInfo = psi }) {
                        p.OutputDataReceived += (s, e) => { if (e.Data != null) lock (output) output.AppendLine(e.Data); };
                        p.ErrorDataReceived += (s, e) => { if (e.Data != null) lock (output) output.AppendLine(e.Data); };
                        p.Start(); p.BeginOutputReadLine(); p.BeginErrorReadLine();
                        while (!p.WaitForExit(50)) Application.DoEvents();
                        p.WaitForExit();
                        lock (output) said = output.ToString();
                        problem = p.ExitCode == 0 ? null : said.Trim();
                        if (p.ExitCode == StorePython) { problem = NoPython; continue; }   // (Windows' Store shortcut: the next one)
                    }
                    break;
                } catch (System.ComponentModel.Win32Exception) {
                    problem = NoPython;
                }
            }
        } catch (Exception ex) { problem = ex.Message; }
        finally { busyLine = null; atPlay = false; Enabled = enabledBefore; Cursor = Cursors.Default; }
        try { Directory.CreateDirectory(Path.Combine(dir, "rando")); File.WriteAllText(Path.Combine(dir, "rando", "last_coop_puppet.txt"), said); } catch { }
        if (problem == null) CoopSetup.StampPuppet(dir);
        CoopSyncPuppetBtn(); Invalidate();
        if (problem != null && problem.Length > 900) problem = problem.Substring(problem.Length - 900);
        if (asked) {
            if (problem == null) MessageBox.Show(this, "The other players' Link is ready.", Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
            else MessageBox.Show(this, "The other players' Link could not be made:\n\n" + problem, Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return problem == null;
        }
        return problem == null || Anyway("The other players' Link could not be made (they will show as fairies)", problem);
    }
    // (at Play, before the co-op step: coop.ini from the page, and the puppet pack when co-op is on and it is missing or old)
    bool CoopBeforePlay() {
        if (!CoopHere || coop == null) return true;
        if (coop.Mode == "join" && coop.JoinServer.Length == 0 && coop.JoinCode.Length == 0) {
            MessageBox.Show(this, "Co-op is set to Join, but no invite was pasted: the Co-op page's Paste invite, with the host's invite in the clipboard.",
                            Fork.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
            ShowPage(CoopPage);
            return false;
        }
        try { CoopSetup.WriteIni(dir, coop); }
        catch (Exception ex) { return Anyway("coop.ini could not be written", ex.Message); }
        if (coop.Mode != "off" && CoopSetup.PuppetState(dir) != CoopSetup.Puppet.Ready) return CoopMakePuppet(false);
        return true;
    }
    // (Host: the co-op server, unless one runs already. Its join password goes in its environment, never on its command line)
    //  The server runs in its own window, coop\coop_host.py with the player's Python: --upnp (the router is asked to forward its
    //  port while it runs) and --invite (this PC's internet address from a public STUN server, in an invite code; answer codes
    //  pasted into the window). A game folder without that script starts the server alone, with the same two)
    bool CoopServerRunning() {
        try { return Process.GetProcessesByName("coop_server").Length > 0; } catch { return false; }
    }
    bool CoopStartServer() {
        if (!CoopHere || coop == null || coop.Mode != "host") return true;
        if (CoopServerRunning()) return true;
        string server = CoopSetup.ServerExe(dir), window = CoopSetup.HostWindow(dir);
        if (!File.Exists(server)) return Anyway("The co-op server is not in this game folder (coop\\coop_server.exe)", "Without it nobody can join this game.");
        string home = CoopSetup.LanAddress(), vpnAt = CoopSetup.VpnAddress();
        string lan = home != null && vpnAt != null && vpnAt != home ? home + ":" + coop.Port + "," + vpnAt : home ?? vpnAt;   // (its invite's addresses: MakeInvite)
        string problem = null;
        if (File.Exists(window)) {
            foreach (string python in Pythons()) {
                try {
                    var psi = new ProcessStartInfo(python, "-I -X utf8 \"" + window + "\" --server \"" + server + "\" --port " + coop.Port +
                                                   (lan != null ? " --lan " + lan + ":" + coop.Port : "") + (CoopSeedId().Length > 0 ? " --seed " + CoopSeedId() : "")) {
                        WorkingDirectory = Path.GetDirectoryName(server), UseShellExecute = false };
                    psi.EnvironmentVariables["COOP_PW"] = coop.HostPassword;
                    var p = Process.Start(psi);
                    // (its server is up within a moment; a Python that ended at once (Windows' Store shortcut) is not one)
                    var until = DateTime.Now.AddSeconds(5);
                    while (!p.HasExited && !CoopServerRunning() && DateTime.Now < until) { Application.DoEvents(); System.Threading.Thread.Sleep(50); }
                    if (p.HasExited) { problem = p.ExitCode == StorePython ? NoPython : "the co-op server's window closed at once (" + p.ExitCode + ")"; continue; }
                    return true;
                } catch (System.ComponentModel.Win32Exception) { problem = NoPython; }
                catch (Exception ex) { problem = ex.Message; break; }
            }
        }
        try {   // (no window script, or no Python: the server alone, its own window)
            var psi = new ProcessStartInfo(server, "--port " + coop.Port + " --password-env COOP_PW --upnp --invite") { WorkingDirectory = Path.GetDirectoryName(server), UseShellExecute = false };
            psi.EnvironmentVariables["COOP_PW"] = coop.HostPassword;
            Process.Start(psi);
            return true;
        } catch (Exception ex) { return Anyway("The co-op server could not start", (problem != null ? problem + "\n" : "") + ex.Message); }
    }

    // (a script of <game folder>\\rando run with the player's Python before the game starts: it makes mods\\<mod> when `on`, and
    // takes it away when not. What went wrong, its last 900 letters, or null)
    string RunAtPlay(string name, string mod, bool on, string log, string args = "--if-changed", string waitLine = null) {
        string script = Path.Combine(dir, "rando", name), romfs = Path.Combine(dir, "romfs");
        if (!File.Exists(script) || !Directory.Exists(romfs)) return null;   // (a game folder without it: as before)
        if (!on && !Directory.Exists(Path.Combine(dir, "mods", mod))) return null;   // (nothing to place, nothing to take away)
        string said = "", problem = null;
        Cursor = Cursors.WaitCursor;
        bool enabledBefore = Enabled;
        Enabled = false; atPlay = true;   // (nothing in the window can be pressed, and it can't be closed, while the tool works)
        try {
            foreach (string python in Pythons()) {
                try {
                    var psi = new ProcessStartInfo(python, "-I -X utf8 \"" +script + "\" \"" + romfs + "\" " + args) {
                        WorkingDirectory = dir, UseShellExecute = false, CreateNoWindow = true,
                        RedirectStandardOutput = true, RedirectStandardError = true,
                        StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8 };   // (and -X utf8: a path with Ł or テ stopped the tool under the code page)
                    var errors = new System.Text.StringBuilder();
                    using (var p = new Process { StartInfo = psi }) {
                        var output = new System.Text.StringBuilder();
                        p.OutputDataReceived += (s, e) => { if (e.Data != null) lock (output) output.AppendLine(e.Data); };
                        p.ErrorDataReceived += (s, e) => { if (e.Data != null) lock (errors) errors.AppendLine(e.Data); };
                        p.Start();
                        p.BeginOutputReadLine();
                        p.BeginErrorReadLine();
                        // (the window goes on answering Windows while the tool works, about a minute: it was called "not
                        //  responding", and a player may close such a window by force)
                        while (!p.WaitForExit(50)) {
                            // (--wait says a line only when it waits: then the window says why Play takes long)
                            if (waitLine != null && busyLine == null) lock (output) if (output.Length > 0) busyLine = waitLine;
                            Application.DoEvents();
                        }
                        p.WaitForExit();   // (and all it said is read)
                        lock (output) said = output.ToString();
                        lock (errors) said += errors.ToString();
                        problem = p.ExitCode == 0 ? null : said.Trim();
                        if (p.ExitCode == StorePython) { problem = NoPython; continue; }   // (Windows' Store shortcut: the next one)
                    }
                    break;   // (it ran: what it said is the answer, whichever Python it was)
                } catch (System.ComponentModel.Win32Exception) {
                    problem = NoPython;
                }
            }
        } catch (Exception ex) { problem = ex.Message; }
        finally { busyLine = null; atPlay = false; Enabled = enabledBefore; Cursor = Cursors.Default; }
        if (log != null) try { File.WriteAllText(Path.Combine(dir, "rando", log), said); } catch { }   // (the wait keeps none)
        return problem != null && problem.Length > 900 ? problem.Substring(problem.Length - 900) : problem;
    }

    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int how);
    // (a name for the folder that a mutex's name can hold: no backslash, the same however the path's letters are cased)
    public static string OnceName(string dir) {
        uint h = 0x811c9dc5u;
        unchecked { foreach (char c in dir.TrimEnd('\\').ToLowerInvariant()) h = (h ^ c) * 0x01000193u; }
        return h.ToString("x8");
    }
    // (on Main itself: it had come to stand on the import above, which left the launcher's thread without it, and
    //  Mako 4.1's drop of a mod on the window, AllowDrop, then stopped the launcher as it opened)
    [STAThread]
    static void Main(string[] args) {
        if (args.Length == 2 && args[0] == "--coop-invite") {   // (tests/test_coop_launcher.py: what Paste invite reads, "server|password|seed|code" or "bad: why")
            string server, code, password, seedId;
            string bad = CoopSetup.ReadInvite(args[1], out server, out code, out password, out seedId);
            Console.Out.WriteLine(bad != null ? "bad: " + bad : server + "|" + password + "|" + seedId + "|" + code);
            return;
        }
        if ((args.Length == 6 || args.Length == 7) && args[0] == "--coop-make-invite") {   // (tests/test_coop_launcher.py: Copy invite's line from code, address, port, password, seed[, VPN address])
            Console.Out.WriteLine(CoopSetup.MakeInvite(args[1], args[2] == "-" ? null : args[2], int.Parse(args[3]), args[4], args[5],
                                                       args.Length == 7 && args[6] != "-" ? args[6] : null));
            return;
        }
        if ((args.Length == 2 || args.Length == 3) && args[0] == "--coop-ini") {   // (tests/test_coop_launcher.py: coop.ini as Play writes it from <folder>'s page[, as if this PC's VPN address were that ("-" none)])
            var st = CoopSetup.Load(args[1]);
            if (args.Length == 3) CoopSetup.WriteIni(args[1], st, args[2] == "-" ? null : args[2]);
            else CoopSetup.WriteIni(args[1], st);
            return;
        }
        if (args.Length == 3 && args[0] == "--seed-id") {   // (tests/test_rando_settings.py: the ID of a seed and its choices, "3,0,0,...")
            var parts = args[2].Length == 0 ? new string[0] : args[2].Split(',');
            Console.Out.WriteLine(RandoId.Make(int.Parse(args[1]), Array.ConvertAll(parts, int.Parse)));
            return;
        }
        // (the Tracker's window alone, for a shortcut of its own: "--tracker <game folder>". And for tests/test_tracker_window.py,
        //  "--tracker-rows <game folder> <view> [area]": the rows a view lists, a line each, "<mark>|<left>|<right>")
        if (args.Length == 2 && args[0] == "--tracker") {
            bool alone;
            var one = new Mutex(true, "WillowWoodsTracker", out alone);
            if (!alone) {   // (one such window: the first to the front)
                TrackerForm.Others(h => { ShowWindow(h, 9); SetForegroundWindow(h); });
                return;
            }
            Application.EnableVisualStyles();
            Application.Run(new TrackerForm(Path.GetFullPath(args[1])));
            GC.KeepAlive(one);
            return;
        }
        if (args.Length >= 3 && args[0] == "--tracker-rows") {
            using (var f = new TrackerForm(Path.GetFullPath(args[1])))
            using (var o = Console.OpenStandardOutput()) {   // (UTF-8 bytes: a window's program has no console to set an encoding on)
                var bytes = Encoding.UTF8.GetBytes(f.Rows(int.Parse(args[2]), args.Length > 3 ? args[3] : null));
                o.Write(bytes, 0, bytes.Length);
            }
            return;
        }
        // ("--tracker-map <game folder> <area, or ""> <a check's place, or -1> [convert]": what the wide window's map shows with
        //  that open and that check clicked, TrackerForm.MapWords; convert: the pictures the game handed over made .png first)
        if (args.Length >= 4 && args[0] == "--tracker-map") {
            string folder = Path.GetFullPath(args[1]);
            if (args.Length > 4 && args[4] == "convert")
                try { foreach (var raw in Directory.GetFiles(Path.Combine(folder, "maps", "view"), "*.raw")) TrackerForm.RawToPng(raw); } catch { }
            using (var f = new TrackerForm(folder))
            using (var o = Console.OpenStandardOutput()) {
                f.Rows(-1, args[2].Length > 0 ? args[2] : null);
                var bytes = Encoding.UTF8.GetBytes(f.MapWords(int.Parse(args[3])) + "\n");
                o.Write(bytes, 0, bytes.Length);
            }
            return;
        }
        if (args.Length >= 4 && args[0] == "--tracker-shot") {   // (and the window as a picture: <game folder> <png> <view> [area])
            Application.EnableVisualStyles();
            using (var f = new TrackerForm(Path.GetFullPath(args[1]))) {
                int which = int.Parse(args[3]);
                f.Show(); Application.DoEvents();
                if (which >= 0) f.ClientSize = new Size(430, 640);   // (a view: the window narrow; -1: wide, its three lists)
                f.Rows(which, args.Length > 4 && args[4].Length > 0 ? args[4] : null);
                if (args.Length > 5) f.Pick(int.Parse(args[5]));   // (and a check clicked: its place in the seed's checks)
                Application.DoEvents();
                using (var bmp = new Bitmap(f.Width, f.Height)) { f.DrawToBitmap(bmp, new Rectangle(0, 0, f.Width, f.Height)); bmp.Save(args[2]); }
            }
            return;
        }
        if (args.Length >= 4 && args[0] == "--page-shot") {   // (a page as a picture, for a look at a change: <game folder> <png> <page> [scroll] [key=choice...]; nothing is saved)
            Application.EnableVisualStyles();
            using (var f = new LauncherForm(Path.GetFullPath(args[1]))) {
                f.Show(); Application.DoEvents();
                f.PageShot(int.Parse(args[3]), args.Length > 4 ? float.Parse(args[4], System.Globalization.CultureInfo.InvariantCulture) : 0, args.Length > 5 ? new List<string>(args).GetRange(5, args.Length - 5).ToArray() : new string[0]);
                for (int i = 0; i < 40; i++) { Application.DoEvents(); Thread.Sleep(25); }   // (the page's fade)
                using (var bmp = new Bitmap(f.Width, f.Height)) { f.DrawToBitmap(bmp, new Rectangle(0, 0, f.Width, f.Height)); bmp.Save(args[2]); }
            }
            return;
        }
        ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072;   // (TLS 1.2: GitHub)
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        string dir = args.Length > 0 && Directory.Exists(args[0]) ? Path.GetFullPath(args[0]) : AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
        // (one launcher a game folder: each keeps the settings it read and writes the whole options file when one changes,
        // so of two open the last to save put back what the other had changed. Seen: the Randomizer found Off, and with it
        // the Saves and Save copies buttons showing the normal game's folder, its list of copies empty. A second start
        // brings the first one's window to the front and ends)
        bool first;
        // (Willow Woods: one launcher window at all, whatever its folder: a second start brings the first to the front)
        var once = new Mutex(true, "WillowWoodsLauncher", out first);
        if (!first) {
            try {
                int me = Process.GetCurrentProcess().Id;
                foreach (var other in Process.GetProcessesByName(Process.GetCurrentProcess().ProcessName))
                    if (other.Id != me && other.MainWindowHandle != IntPtr.Zero) {
                        ShowWindow(other.MainWindowHandle, 9);   // (9: restored, if it was minimized)
                        SetForegroundWindow(other.MainWindowHandle);
                    }
            } catch { }
            return;
        }
        Application.Run(new LauncherForm(dir));
        GC.KeepAlive(once);
    }
}
