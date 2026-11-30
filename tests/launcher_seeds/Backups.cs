// The launcher's real SaveBackup on made-up files (Held.cs, from tests/test_willow_backup.py). tests/test_launcher_seeds.py
// compiles it with the launcher. args: an empty folder
using System; using System.Collections.Generic; using System.IO; using System.Text;
static class Backups {
    class Killed : Exception { }
    static string top, dir; static int made = 0, ran = 0, wrong = 0;
    static string P(string rel) { return Path.Combine(dir, rel.Replace('/', '\\')); }
    static void Put(string rel, string text) { Directory.CreateDirectory(Path.GetDirectoryName(P(rel))); File.WriteAllText(P(rel), text, new UTF8Encoding(false)); }
    static void Make() { Make((++made).ToString()); }
    static void Make(string name) {
        SaveBackup.At = delegate { };
        SaveBackup.Free = delegate { return 1L << 40; };
        asked.Clear(); lasts.Clear(); said.Clear();
        dir = Path.Combine(top, name, "game");
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        foreach (string f in Held.Files) Put(f, "this is " + f);
        foreach (string f in Held.Not) Put(f, "this is " + f);
        Directory.CreateDirectory(P("user/save_slots/save_rando/Empty"));
    }
    static SortedDictionary<string, string> Tree() {
        var t = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (string f in Directory.GetFiles(dir, "*", SearchOption.AllDirectories)) {
            string rel = f.Substring(dir.Length + 1);
            if (!rel.StartsWith("backups\\")) t[rel] = File.ReadAllText(f);
        }
        return t;
    }
    static bool Same(SortedDictionary<string, string> a, SortedDictionary<string, string> b) {
        if (a.Count != b.Count) return false;
        foreach (var e in a) { string v; if (!b.TryGetValue(e.Key, out v) || v != e.Value) return false; }
        return true;
    }
    static string Made() {
        var l = new List<string>();
        if (Directory.Exists(P("backups"))) foreach (string e in Directory.GetFileSystemEntries(P("backups"))) l.Add(Path.GetFileName(e));
        l.Sort(StringComparer.Ordinal);
        return string.Join(",", l.ToArray());
    }
    static List<string> asked = new List<string>(), said = new List<string>(); static List<bool> lasts = new List<bool>();
    static bool Go(string folder, Action closed, params string[] answers) {
        var left = new Queue<string>(answers);
        return SaveBackup.Ensure(dir, delegate(string words, bool last) { asked.Add(words); lasts.Add(last); return left.Count > 0 ? left.Dequeue() : "close"; },
            delegate { return folder; }, said.Add, closed ?? (Action)delegate { }, work => work(delegate { }));
    }
    static void Say(string what, params object[] checks) {   // (what is wrong, then whether it is right, in pairs)
        ran++;
        var bad = new List<string>();
        for (int i = 0; i < checks.Length; i += 2) if (!(bool)checks[i + 1]) bad.Add((string)checks[i]);
        if (bad.Count > 0) wrong++;
        Console.WriteLine((bad.Count == 0 ? "RIGHT  " : "WRONG  ") + what + (bad.Count == 0 ? "" : ": " + string.Join("; ", bad.ToArray())));
    }
    static int Main(string[] args) {
        top = Path.Combine(args[0], "backups");
        SaveSlots.GameOpen = delegate { return false; };
        Make("from-windows");
        var before = Tree();
        bool ok = Go(null, null);
        Say("a whole one, and nothing else changes", "made", ok, "found", SaveBackup.Found(dir) == "whole", "each file's SHA-256", SaveBackup.Right(P("backups/01")),
            "nothing else", Same(before, Tree()), "one folder", Made() == "01", "nothing asked", asked.Count == 0, "no mark left", !File.Exists(P("backups/01/unfinished.txt")));
        string listed = File.ReadAllText(P("backups/01/backup.txt"));
        Put("rando/collected.txt", "later");
        Say("once, and never changed", "again", Go(null, null), "one", Made() == "01", "the same", File.ReadAllText(P("backups/01/backup.txt")) == listed);
        Put("rando/collected.txt", "this is rando/collected.txt");

        foreach (string harm in new[] { "file gone", "size", "list cut", "list gone" }) {
            Make(); Go(null, null);
            string list = P("backups/01/backup.txt"), one = P("backups/01/o/rando/collected.txt");
            if (harm == "file gone") File.Delete(one);
            if (harm == "size") File.WriteAllText(one, "x");
            if (harm == "list cut") { string t = File.ReadAllText(list); File.WriteAllText(list, t.Substring(0, t.LastIndexOf('\n', t.Length - 2) + 1)); }
            if (harm == "list gone") File.Delete(list);
            string now = SaveBackup.Found(dir);
            bool again = Go(null, null);
            Say("one that is wrong doesn't count and is left: " + harm, "it counted", now == null, "a new one", again && Made() == "01,02" && SaveBackup.Found(dir) == "whole",
                "said to be today's", said.Count == 1 && said[0].Contains("as things are now"));
        }

        int steps = 0;
        Make(); SaveBackup.At = delegate { steps++; }; Go(null, null);
        int tried = 0; var bad = new List<string>();
        foreach (bool kill in new[] { true, false })
            for (int fail = 1; fail <= steps; fail += 5) {
                Make();
                before = Tree();
                int n = 0; string at = "";
                SaveBackup.At = delegate(string what) {
                    n++;
                    if (n == fail) at = what;
                    if (kill && n >= fail) throw new Killed();
                    if (!kill && n == fail) throw new IOException("There is not enough space on the disk.");
                };
                bool gave = false;
                try { gave = Go(null, null); } catch (Killed) { }
                SaveBackup.At = delegate { };
                string where = (kill ? "killed at " : "error at ") + at.Substring(0, Math.Min(60, at.Length));
                tried++;
                if (!Same(before, Tree())) bad.Add(where + ": something else changed");
                string found = SaveBackup.Found(dir);
                if (gave && found == null || found != null && !SaveBackup.Right(P("backups/01"))) bad.Add(where + ": it counts, and isn't whole");
                if (!kill && found == null && Made() != "") bad.Add(where + ": left " + Made());
                if (!Go(null, null) || SaveBackup.Found(dir) != "whole" || Made().Contains("n")) bad.Add(where + ": no way on (" + Made() + ")" + (asked.Count > 0 ? " " + asked[asked.Count - 1] : ""));
            }
        Say("a stop or an error at " + tried + " of " + 2 * steps + " steps never leaves one that counts, or no way on", bad.Count == 0 ? "" : bad.Count + " such as " + bad[0], bad.Count == 0);

        foreach (int times in new[] { 1, 99 }) {
            Make();
            int left = times, done = 0;
            SaveBackup.At = delegate(string what) { if (what == "copied rando/collected.txt" && left-- > 0) Put("rando/collected.txt", "changed " + (done++) + new string('x', done)); };
            bool gave = Go(null, null);
            Say("a file that changes as it is copied, " + times + " times", "the answer", gave == (times == 1), "its content", times > 1 || File.ReadAllText(P("backups/01/o/rando/collected.txt")) == "changed 0x",
                "said", times == 1 || asked[0].Contains("changed while"), "nothing left", times == 1 || Made() == "");
        }
        Make();
        bool added = false;
        SaveBackup.At = delegate(string what) { if (!added && what == "flush") { added = true; Put("user/save_rando/new/progress.sav", "new"); } };
        Say("a file that comes as it is made is in it", "made", Go(null, null), "there", File.Exists(P("backups/01/o/user/save_rando/new/progress.sav")));
        Make();
        SaveBackup.At = delegate(string what) { if (what == "flush") File.WriteAllText(P("backups/n/o/rando/collected.txt"), "that is rando/collected.txt"); };
        Say("each copy is read again", "refused", !Go(null, null), "it says which", asked.Count > 0 && asked[0].Contains("rando/collected.txt"), "none counts", SaveBackup.Found(dir) == null);

        Make();
        SaveBackup.Free = delegate { return 1000; };
        Say("too little room is seen first", "refused", !Go(null, null, "again", "close"), "said", asked[0].Contains("MB free"), "nothing made", Made() == "", "no last choice yet", !lasts.Contains(true));
        string other = Path.Combine(Path.GetDirectoryName(dir), "another drive");
        Directory.CreateDirectory(other);
        Make(); other = Path.Combine(Path.GetDirectoryName(dir), "another drive"); Directory.CreateDirectory(other);
        SaveBackup.Free = folder => folder.StartsWith(dir, StringComparison.OrdinalIgnoreCase) ? 1000 : 1L << 40;
        bool went = Go(other, null, "folder");
        string was = SaveBackup.Found(dir);
        Directory.Move(other, other + " away");
        string gone = SaveBackup.Found(dir);
        asked.Clear();
        bool without = Go(null, null);
        bool told = asked.Count > 0 && asked[0].Contains(other);
        Directory.Move(other + " away", other);
        Say("another folder holds it, and counts only while it is there", "made", went, "found", was == "whole", "gone", gone == null, "not without it", !without, "where it was", told, "back", SaveBackup.Found(dir) == "whole", "only the pointer here", Made() == "elsewhere.txt");
        foreach (string inside in new[] { "", "user", "mods/rando-seed" }) {
            Make(); SaveBackup.Free = delegate { return 1000; };
            Say("a folder of the game's is refused: " + inside, "refused", !Go(P(inside), null, "folder"), "said", asked[asked.Count - 1].Contains("can't be used"), "nothing there", Directory.GetDirectories(dir, "Willow Woods backups", SearchOption.AllDirectories).Length == 0);
        }

        Make(); other = Path.Combine(Path.GetDirectoryName(dir), "another drive"); Directory.CreateDirectory(other);
        string held = "user/save_slots/save_rando/B/a/progress.sav";
        bool first, second, third;
        using (new FileStream(P(held), FileMode.Open, FileAccess.ReadWrite, FileShare.None)) {
            first = Go(other, null, "again", "folder", "close");
            bool order = lasts.Count == 3 && !lasts[0] && !lasts[1] && lasts[2];
            string none = SaveBackup.Found(dir);
            second = Go(other, null, "folder", "without");
            asked.Clear();
            third = Go(null, null);
            Say("the last choice comes after both failed, and is remembered (a held file)", "not at first", !first, "only then", order, "none before", none == null, "goes on", second, "never whole", SaveBackup.Found(dir) == "incomplete",
                "remembered", third && asked.Count == 0);
        }
        string text = File.Exists(P("backups/01/backup.txt")) ? File.ReadAllText(P("backups/01/backup.txt")) : "";
        Say("it lists what is missing", "not whole", text.Contains("\nwhole no\n"), "named", text.Contains("\nmissing " + held + "|"), "the rest is right", SaveBackup.Right(P("backups/01")));
        Make(); other = Path.Combine(Path.GetDirectoryName(dir), "another drive"); Directory.CreateDirectory(other);
        Put("user/save_slots/seeds/A/romfs/big.bin", new string('x', 40 << 20));
        SaveBackup.Free = delegate { return 20 << 20; };
        went = Go(other, null, "folder", "without");
        text = File.Exists(P("backups/01/backup.txt")) ? File.ReadAllText(P("backups/01/backup.txt")) : "";
        Say("with room for the saves alone, the seeds are left out and listed", "goes on", went, "never whole", SaveBackup.Found(dir) == "incomplete", "the seed is named", text.Contains("\nmissing user/save_slots/seeds/A/romfs/big.bin|there was no room for it\n"),
            "the save is there", File.Exists(P("backups/01/o/user/save_rando/a/progress.sav")), "no seed is", !Directory.Exists(P("backups/01/m")));

        foreach (string at in new[] { "seeds/A", ".n", ".o/A", ".g/A", ".d" }) {
            Make(); other = Path.Combine(Path.GetDirectoryName(dir), "another drive"); Directory.CreateDirectory(other);
            string big = "user/save_slots/" + at + "/romfs/big.bin";
            Put(big, new string('x', 40 << 20));
            SaveBackup.Free = delegate { return 20 << 20; };
            went = Go(other, null, "folder", "without");
            text = File.Exists(P("backups/01/backup.txt")) ? File.ReadAllText(P("backups/01/backup.txt")) : "";
            Say("a seed that waits never stops an incomplete one: " + at, "it stopped", went, "it isn't named", text.Contains("\nmissing " + big + "|there was no room for it\n"));
            File.Delete(P(big));
        }
        Make(); Go(null, null);
        string lacks = "";
        foreach (string l in File.ReadAllLines(P("backups/01/backup.txt"))) if (l.StartsWith("dir ")) {
            string rel = l.Substring(4), at = "o/" + rel;   // (by the areas' own table, as how to restore.txt says)
            foreach (string h in File.ReadAllLines(P("backups/01/how to restore.txt"))) {
                int arrow = h.IndexOf("  ->  ");
                if (arrow < 0 || h.Trim().StartsWith("o ")) continue;
                string name = h.Substring(0, arrow).Trim(), to = h.Substring(arrow + 6).Trim().Replace('\\', '/');
                if (rel == to || rel.StartsWith(to + "/")) at = name + rel.Substring(to.Length);
            }
            if (!Directory.Exists(P("backups/01/" + at))) lacks = rel;
        }
        Say("a whole one has each folder, the empty ones too", "it has no " + lacks, lacks == "");

        Make(); other = Path.Combine(Path.GetDirectoryName(dir), "another drive"); Directory.CreateDirectory(other);
        Put("backups/elsewhere.txt.part/x", "in the way");   // (so that where it is can't be written, and the game's own drive is full)
        SaveBackup.Free = delegate(string at) { return at.StartsWith(dir) ? 0 : 1L << 40; };
        went = Go(other, null, "folder", "again", "again", "close");
        Say("none is left uncounted when where it is can't be written", "it went on", !went, "some are left", Directory.GetFiles(other, "*", SearchOption.AllDirectories).Length == 0);
        Directory.Delete(P("backups/elsewhere.txt.part"), true);
        said.Clear();
        went = Go(other, null, "folder");
        Say("then it is made once", "made", went && SaveBackup.Found(dir) == "whole", "one", Directory.GetDirectories(Path.Combine(other, "Willow Woods backups")).Length == 1, "nothing said of an older one", said.Count == 0);

        Make(); other = Path.Combine(Path.GetDirectoryName(dir), "another drive"); Directory.CreateDirectory(other);
        SaveBackup.Free = delegate(string at) { return at.StartsWith(dir) ? 0 : 1L << 40; };
        SaveBackup.At = delegate(string what) { if (what.StartsWith("name ")) throw new IOException("it failed"); };
        went = Go(other, null, "folder", "close");
        Say("one whose last step fails is not said to have been there", "it went on", !went, "its place is still written down", File.ReadAllText(P("backups/elsewhere.txt")).Trim() == "",
            "it is said", !asked[asked.Count - 1].Contains("The one made before"));

        Make();
        File.WriteAllText(P("backups"), "a player's own file");
        went = Go(null, null, "again", "close");
        Say("a file where the backups go is told", "it went on", !went, "said", asked.Count == 2 && asked[0].Contains("Move or rename it"), "it stays", File.ReadAllText(P("backups")) == "a player's own file");
        File.Move(P("backups"), P("my own file"));
        Say("and once it is moved, there is a way on", "made", Go(null, null));

        foreach (string mark in new[] { "none", "other", "ours", "begun" }) {
            Make();
            Put("backups/n/theirs.txt", "theirs");
            if (mark == "other") Put("backups/n/unfinished.txt", "something else\n");
            if (mark == "ours") Put("backups/n/unfinished.txt", SaveBackup.Unfinished + "\n" + dir + "\n");
            if (mark == "begun") { File.Delete(P("backups/n/theirs.txt")); Put("backups/n/unfinished.txt", SaveBackup.Unfinished.Substring(0, 10)); }
            bool mine = mark == "ours" || mark == "begun", gave = Go(null, null);
            Say("an unfinished one is replaced only when it is ours: " + mark, "the answer", gave == mine, "theirs stays", mine || File.ReadAllText(P("backups/n/theirs.txt")) == "theirs", "ours goes", !mine || Made() == "01");
        }
        {   // stopped as an old unfinished one is taken away: what is left is still ours
            var stuck = new List<string>();
            for (int fail = 1; fail <= 9; fail++) {
                Make();
                Put("backups/n/o/rando/collected.txt", "half"); Put("backups/n/z.txt", "half"); Put("backups/n/a.txt", "half");
                Put("backups/n/unfinished.txt", SaveBackup.Unfinished + "\n" + dir + "\n");
                int n = 0;
                SaveBackup.At = delegate(string what) { if (++n >= fail) throw new Killed(); };
                try { Go(null, null); } catch (Killed) { }
                SaveBackup.At = delegate { };
                if (!Go(null, null) || Made() != "01") stuck.Add("stop " + fail + ": " + Made());
            }
            Say("a stop as an old unfinished one is cleared leaves a way on", stuck.Count == 0 ? "" : stuck[0], stuck.Count == 0);
        }
        foreach (int when in new[] { 1, 2, 3, 4 }) foreach (bool cancel in new[] { false, true }) {
            Make(); before = Tree();
            int n = 0; string got = "";
            try { Go(null, delegate { if (++n == when) { if (cancel) throw new SaveBackup.Cancelled(); throw new SaveSlots.NotNow("it is open"); } }); }
            catch (SaveSlots.NotNow) { got = "NotNow"; } catch (SaveBackup.Cancelled) { got = "Cancelled"; }
            Say((cancel ? "Cancel" : "the game opened") + " at look " + when + " changes nothing", "stopped (" + n + " looks)", got == (cancel ? "Cancelled" : "NotNow"), "nothing left", Made() == "", "nothing changed", Same(before, Tree()));
        }
        Make();
        File.SetAttributes(P("rando/collected.txt"), FileAttributes.ReadOnly);
        Say("a read-only file is no dead end", "made", Go(null, null) && SaveBackup.Found(dir) == "whole", "its source is as it was", (File.GetAttributes(P("rando/collected.txt")) & FileAttributes.ReadOnly) != 0);
        File.SetAttributes(P("rando/collected.txt"), FileAttributes.Normal);
        dir = Path.Combine(top, "from-linux", "game");
        if (Directory.Exists(dir)) Say("one that Linux made counts here", "found", SaveBackup.Found(dir) == "whole", "each file's SHA-256", SaveBackup.Right(P("backups/01")));
        Console.WriteLine(ran + " ran, " + wrong + " wrong: " + (wrong == 0 ? "ALL RIGHT" : "NOT ALL RIGHT"));
        return wrong == 0 ? 0 : 1;
    }
}
