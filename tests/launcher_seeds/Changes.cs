// The launcher's real change of save and its undo (SavePlan) on made-up files, stopped at each step. tests/test_launcher_seeds.py
// compiles it with the launcher. args: an empty folder, and anything more for the quick way
using System; using System.Collections.Generic; using System.IO; using System.Text;
static class Changes {
    class Killed : Exception { }
    static string top, dir; static int made = 0, ran = 0, wrong = 0; static bool open = false;
    static string P(string rel) { return Path.Combine(dir, rel.Replace('/', '\\')); }
    static void Put(string rel, string text) { Directory.CreateDirectory(Path.GetDirectoryName(P(rel))); File.WriteAllText(P(rel), text, new UTF8Encoding(false)); }
    static void Seed(string at, int number, string body) {
        Put(at + "/romfs/a.bin", body); Put(at + "/rando_manifest.txt", "romfs/a.bin\n");
        Put(at + "/rando_stamp.txt", "placement 51 seed " + number + " chests 3 keys 0\nfixes 110\n"); Put(at + "/checks.txt", "F|C|F|CA|1 2 3|-|00aa|" + body + "\n");
    }
    const int All = 255;
    // v's bits: A has progress, B has a folder, A a record, B one, A an old one, there is a seed, B has one kept, there is a list
    static void Make(int v, string name = null) {
        SavePlan.At = delegate { };
        open = false;
        dir = Path.Combine(top, name ?? (++made).ToString(), "game");
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        bool live = (v & 32) != 0;
        Put("hookshot_options.ini", "dlss=3\nrando_on=1\nrando_seed=5\nrando_chests=" + (live ? 3 : 0) + "\npad_a=1\n");
        if ((v & 128) != 0) Put("user/save_slots/save_rando.txt", "Save 1\r\n1|Save 1\r\n2|Save 2\r\n");
        Directory.CreateDirectory(P("user/save_rando")); Directory.CreateDirectory(P("rando"));
        if ((v & 1) != 0) Put("user/save_rando/x/p.sav", "A");
        if ((v & 2) != 0) Put("user/save_slots/save_rando/Save 2/x/p.sav", "B");
        if ((v & 4) != 0) Put("rando/collected.txt", "A's record");
        if ((v & 8) != 0) Put("user/save_slots/save_rando/Save 2.collected.txt", "B's record");
        if ((v & 16) != 0) Put("user/save_slots/save_rando/Save 1.collected.txt", "A's old record");
        Put("user/save_slots/seeds/Save 1.txt", "rando_seed=5\nrando_chests=" + (live ? 3 : 0) + "\n");
        if (live) { Seed("mods/rando-seed", 5, "five"); Seed("user/save_slots/seeds/Save 1", 5, "five"); }
        if ((v & 64) != 0) { Put("user/save_slots/seeds/Save 2.txt", "rando_seed=7\nrando_chests=3\n"); Seed("user/save_slots/seeds/Save 2", 7, "seven"); }
    }
    static SortedDictionary<string, string> Tree(bool all) {
        var t = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (string f in Directory.GetFiles(dir, "*", SearchOption.AllDirectories)) {
            string rel = f.Substring(dir.Length + 1);
            if (all || !rel.Contains("willow_") && !rel.EndsWith(".wnew") && !rel.EndsWith(".wold") && !rel.EndsWith(".part") && !rel.Contains("\\.n\\") && !rel.Contains("\\.d\\")) t[rel] = File.ReadAllText(f);
        }
        return t;
    }
    static string Diff(SortedDictionary<string, string> a, SortedDictionary<string, string> b) {
        foreach (var e in a) { string v; if (!b.TryGetValue(e.Key, out v)) return "gone: " + e.Key; if (v != e.Value) return "changed: " + e.Key; }
        foreach (var e in b) if (!a.ContainsKey(e.Key)) return "new: " + e.Key;
        return null;
    }
    static bool There() { return File.Exists(SaveSlots.Switching(dir)); }
    static string Switch() { return SaveSlots.Select(dir, "save_rando", "Save 2"); }
    static int Point(SavePlan.Plan p) { return SavePlan.Where(dir, p); }
    // the work ended for good at its nth step (nothing after it). true: it was
    static bool Stop(Action work, int at) {
        int n = 0;
        SavePlan.At = delegate { if (++n >= at) throw new Killed(); };
        try { work(); return false; } catch (Killed) { return true; } finally { SavePlan.At = delegate { }; }
    }
    static void Say(string what, List<string> bad) {
        ran++;
        if (bad.Count > 0) wrong++;
        Console.WriteLine((bad.Count == 0 ? "RIGHT  " : "WRONG  ") + what + (bad.Count == 0 ? "" : ": " + bad.Count + " such as " + bad[0]));
    }
    static int asked; static string told;
    static bool Recover(bool answer, Action closed = null) {
        asked = 0; told = "";
        return SavePlan.Recover(dir, delegate { asked++; return answer; }, t => told = t, closed ?? (Action)delegate { });
    }
    static SavePlan.Plan CutAt(int point) {   // (cut short with that many moves made)
        for (int at = 1; at < 200; at++) {
            Make(All);
            if (!Stop(() => Switch(), at)) throw new Exception("never there: " + point);
            if (There()) { var p = SavePlan.Read(dir); if (Point(p) == (point < 0 ? p.Moves.Count : point)) return p; }
        }
        throw new Exception("never there");
    }
    static int Main(string[] args) {
        top = Path.Combine(args[0], "changes");
        bool quick = args.Length > 1;   // (fewer of the same, for the mistakes made on purpose)
        SaveSlots.GameOpen = delegate { return open; };
        var bad = new List<string>();
        Make(All);
        var start = Tree(false);
        string no = Switch();
        if (no != null) bad.Add(no);
        if (File.ReadAllText(P("user/save_rando/x/p.sav")) != "B" || File.ReadAllText(P("rando/collected.txt")) != "B's record" || File.ReadAllText(P("mods/rando-seed/romfs/a.bin")) != "seven" ||
            !File.ReadAllText(P("hookshot_options.ini")).Contains("rando_seed=7") || There()) bad.Add("not all of B came");
        no = SaveSlots.Select(dir, "save_rando", "Save 1");
        var back = Tree(false);
        if (no != null) bad.Add(no);
        foreach (string f in new[] { "user\\save_slots\\save_rando.txt", "hookshot_options.ini" }) { start[f] = start[f].Replace("\r\n", "\n"); back[f] = back[f].Replace("\r\n", "\n"); }
        start["user\\save_slots\\save_rando\\Save 1.collected.txt"] = ""; back["user\\save_slots\\save_rando\\Save 1.collected.txt"] = "";
        if (Diff(start, back) != null) bad.Add("there and back " + Diff(start, back));
        if (Directory.GetFileSystemEntries(P("mods")).Length != 1) bad.Add("something is left in mods");
        Say("there and back", bad);

        bad = new List<string>();
        int stops = 0, undone = 0, done = 0, again = 0;
        for (int v = All; v > 0; v -= quick ? All : v == All ? 4 : 12) {
            if ((v & 66) == 0) continue;
            for (int at = 1; at < 200; at++) {
                Make(v);
                var before = Tree(false);
                if (!Stop(() => Switch(), at)) break;
                stops++;
                string where = "v " + v + " stop " + at + ": ";
                if (There()) {
                    var p = SavePlan.Read(dir);
                    int k = Point(p);
                    if (k == p.Moves.Count) {
                        done++;
                        if (!Recover(false) || asked != 0 || There()) bad.Add(where + "a done one isn't finished, or is asked about");
                    } else {
                        undone++;
                        var mid = Tree(true);
                        if (Recover(false) || asked != 1 || Diff(mid, Tree(true)) != null) bad.Add(where + "No changed something, or it wasn't asked");
                        if (k > 0 && Stop(() => SavePlan.Undo(dir, p, delegate { }), 1 + at % k) && There()) again++;   // (the undo cut short in its turn)
                        if (There() && !Recover(true)) bad.Add(where + "not undone: " + told);
                        if (Diff(before, Tree(false)) != null) bad.Add(where + Diff(before, Tree(false)));
                        if (There()) bad.Add(where + "still locked");
                    }
                }
                // (and saves can be changed, with nothing set aside that is kept already)
                foreach (string name in new[] { "Save 2", "Save 1", "Save 2" }) { string e = SaveSlots.Select(dir, "save_rando", name); if (e != null) bad.Add(where + e.Split('\n')[0]); }
                if (Directory.Exists(SaveSlots.AsideRoot(dir))) bad.Add(where + "something was set aside");
            }
        }
        if (Math.Min(undone, Math.Min(done, again)) < (quick ? 1 : 15)) bad.Add("too few");
        Say("cut short anywhere (" + stops + " stops: " + undone + " undone, " + done + " done, " + again + " undos cut short too)", bad);

        bad = new List<string>();
        int count = CutAt(0).Moves.Count, tried = 0;
        for (int k = 0; k <= count; k += quick ? 5 : 1)
            foreach (var place in SavePlan.Places(CutAt(k == count ? -1 : k), k)) {
                CutAt(k == count ? -1 : k);
                string path = P(place.Key);
                if (place.Value == null) Put(place.Key.StartsWith("mods/") ? place.Key + "/x" : place.Key, "new");
                else if (Directory.Exists(path)) Put(place.Key + "/new.sav", "played since");
                else File.AppendAllText(path, "x");
                var before = Tree(true);
                tried++;
                bool over = Recover(true);
                if (over || asked != 0 || !told.Contains("issues") || Diff(before, Tree(true)) != null) bad.Add(k + " " + place.Key);
                if (SaveSlots.Select(dir, "save_rando", "Save 1") == null) bad.Add(k + " " + place.Key + ": saves can be changed");
            }
        Say("whatever else changed, it stays locked and as it is (" + tried + ")", bad);

        bad = new List<string>();
        CutAt(3);
        string text = File.ReadAllText(SaveSlots.Switching(dir));
        string[] lines = text.Split('\n');
        foreach (string broken in new[] { "", "from=Save 1\r\nto=Save 2\r\n", text.Substring(0, text.Length - 3), string.Join("\n", lines, 0, lines.Length - 2) + "\n", text.Replace("willow-switch 1", "willow-switch 2"),
                                          text.Replace("move user/save_rando|", "move ../elsewhere|"), text.Replace("mods/.s", "C:/.s"), text.Replace("rando/collected.txt", "rando\\collected.txt") }) {
            CutAt(3);
            File.WriteAllText(SaveSlots.Switching(dir), broken, new UTF8Encoding(false));
            var before = Tree(true);
            if (Recover(true) || asked != 0 || told == "" || Diff(before, Tree(true)) != null) bad.Add(broken.Substring(0, Math.Min(30, broken.Length)));
        }
        Say("a plan that isn't whole, or an old mark, is never guessed at", bad);

        bad = new List<string>();
        for (int k = 1; k < count; k++) {
            Make(All);
            var before = Tree(false);
            int moved = 0;
            SavePlan.At = delegate(string what) { if (There() && what.StartsWith("move ")) { moved++; if (moved == k) open = true; } };
            string said = Switch();
            if (said == null || !said.Contains("stopped part way")) bad.Add(k + ": " + (said ?? "it went on").Split('\n')[0]);
            if (moved != k || Point(SavePlan.Read(dir)) != k) bad.Add(k + ": it moved on or back (" + moved + ")");
            if (Recover(true, delegate { SaveSlots.CheckClosed(dir); }) || !There()) bad.Add(k + ": undone under the game");
            open = false;
            SavePlan.At = delegate { };
            if (!Recover(true, delegate { SaveSlots.CheckClosed(dir); }) || Diff(before, Tree(false)) != null) bad.Add(k + ": not undone later");
        }
        for (int k = 1; k < 5; k++) {   // (and opened part way through the undo)
            Make(All);
            var before = Tree(false);
            CutAt(5);
            int backs = 0;
            SavePlan.At = delegate(string what) { if (what.StartsWith("move ") && ++backs == k) open = true; };
            if (Recover(true, delegate { SaveSlots.CheckClosed(dir); }) || !There() || backs != k || Point(SavePlan.Read(dir)) != 5 - k) bad.Add("the undo went on under the game: " + backs + " not " + k);
            open = false;
            SavePlan.At = delegate { };
            if (!Recover(true) || Diff(before, Tree(false)) != null) bad.Add("that undo can't go on");
        }
        Say("the game opened part way stops it there, and it is undone later", bad);

        bad = new List<string>();
        for (int fail = 1; fail <= count; fail++)
            for (int also = 0; also < (quick ? Math.Min(fail, 2) : fail); also++) {
                Make(All);
                var before = Tree(false);
                int moved = 0, undoing = 0;
                SavePlan.At = delegate(string what) {
                    if (!There() || !what.StartsWith("move ")) return;
                    if (moved == fail) { if (++undoing == also) throw new IOException("a fault"); }
                    else if (++moved == fail) throw new IOException("There is not enough space on the disk.");
                };
                string said = Switch();
                SavePlan.At = delegate { };
                if (said == null) bad.Add(fail + " " + also + ": no error was said");
                if (also == 0 ? There() : !There() || !said.Contains("next time")) bad.Add(fail + " " + also + ": " + (said ?? "").Split('\n')[0]);
                if (There() && !Recover(true)) bad.Add(fail + " " + also + ": not undone at the next start: " + told);
                if (Diff(before, Tree(false)) != null) bad.Add(fail + " " + also + ": " + Diff(before, Tree(false)));
            }
        Say("an error is undone at once, and one in the undo at the next start", bad);

        bad = new List<string>();
        foreach (string full in new[] { "write ", "copy", "plan " })
            for (int nth = 1; nth < 4; nth++) {
                Make(All);
                var before = Tree(true);
                int n = 0;
                SavePlan.At = delegate(string what) { if (what.StartsWith(full) && ++n == nth) throw new IOException("There is not enough space on the disk."); };
                string said = Switch();
                SavePlan.At = delegate { };
                if (n < nth) break;
                if (said == null || There() || Diff(before, Tree(true)) != null || Directory.Exists(SaveSlots.Stage(dir))) bad.Add(full + nth + ": " + Diff(before, Tree(true)));
            }
        Say("a full drive before the first move changes nothing", bad);

        bad = new List<string>();
        foreach (string mode in new[] { "save", "save_mq" }) {
            Make(All);
            Put("user/" + mode + "/x/p.sav", "one"); Put("user/save_slots/" + mode + "/Save 2/x/p.sav", "two");
            var before = Tree(true);
            string e = SaveSlots.Select(dir, mode, "Save 2");
            if (e != null || File.ReadAllText(P("user/" + mode + "/x/p.sav")) != "two" || File.ReadAllText(P("rando/collected.txt")) != "A's record") bad.Add(mode + ": " + e);
            e = SaveSlots.Select(dir, mode, "Save 1");
            var now = Tree(true);
            foreach (string f in new List<string>(now.Keys)) if (!before.ContainsKey(f) && !f.EndsWith(mode + ".txt")) bad.Add("new: " + f);
            if (e != null || File.ReadAllText(P("user/" + mode + "/x/p.sav")) != "one") bad.Add(mode + " back: " + e);
        }
        Say("the normal game's and Master Quest's saves too, without the randomizer's record", bad);

        bad = new List<string>();
        foreach (bool played in new[] { false, true }) {
            Make(All);
            Directory.Move(P("user/save_rando"), P("user/save_slots/save_rando/save 1"));
            if (played) Put("user/save_rando/x/p.sav", "a new game"); else Directory.CreateDirectory(P("user/save_rando"));
            var before = Tree(true);
            string words = "";
            if (SaveSlots.PlaySeed(dir, delegate { bad.Add("asked"); return ""; }, t => words = t, delegate { bad.Add("the tool ran"); return null; })) bad.Add("it was played");
            if (!words.Contains("save_slots\\save_rando\\save 1") || !words.Contains("user\\save_rando") || Diff(before, Tree(true)) != null) bad.Add("said: " + words.Split('\n')[0]);
        }
        Make(All);
        Directory.CreateDirectory(P("user/save_slots/save_rando/Save 1"));
        if (SaveSlots.Twice(dir, "save_rando") != null) bad.Add("an empty folder counts");
        Say("a save that also waits under its own name isn't played (v0.1.10's, cut short)", bad);

        bad = new List<string>();
        Make(All);
        File.SetAttributes(P("hookshot_options.ini"), FileAttributes.ReadOnly); File.SetAttributes(P("user/save_slots/save_rando.txt"), FileAttributes.ReadOnly); File.SetAttributes(P("rando/collected.txt"), FileAttributes.ReadOnly);
        for (int n = 0; n < 2; n++) { string e = SaveSlots.Select(dir, "save_rando", n == 0 ? "Save 2" : "Save 1"); if (e != null || There()) bad.Add("" + e); }
        Say("read-only files are no dead end", bad);

        // ---- each system undoes the other's ----
        bad = new List<string>();
        if (!quick) for (int k = 0; k <= count; k++) {   // (left for Linux: held.py's sister plans.py)
            SavePlan.Plan p = null;
            for (int at = 1; p == null; at++) { Make(All, "windows-" + k); Stop(() => Switch(), at); if (There()) { var q = SavePlan.Read(dir); if (Point(q) == k) p = q; } }
        }
        for (int k = 0; Directory.Exists(Path.Combine(top, "linux-" + k)); k++) {
            dir = Path.Combine(top, "linux-" + k, "game");
            try {
                var p = SavePlan.Read(dir);
                if (Point(p) != k) bad.Add("Linux's " + k + " is seen as " + Point(p));
                if (!Recover(true) || There()) bad.Add("Linux's " + k + ": " + told);
            } catch (Exception ex) { bad.Add("Linux's " + k + ": " + ex.Message); }
        }
        if (Directory.Exists(Path.Combine(top, "linux-0"))) Say("Linux's changes, cut short at each point, are put right here", bad);
        Console.WriteLine(ran + " ran, " + wrong + " wrong: " + (wrong == 0 ? "ALL RIGHT" : "NOT ALL RIGHT"));
        return wrong == 0 ? 0 : 1;
    }
}
