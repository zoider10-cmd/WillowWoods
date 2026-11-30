// The launcher's real SaveSlots on the shared cases (Cases.cs, from tests/seed_cases.py) and some of its own, with made-up files.
// tests/test_launcher_seeds.py compiles it with the launcher. args: an empty folder
using System; using System.Collections.Generic; using System.IO; using System.Text;
class SeedAt { public string At, Body, Wrong; public int Number; public string[] Items; }
class Case {
    public string Name, Options, Do, Tool, Live, Started; public bool On, Progress, Same, HasLive;
    public string[] Answers, MayGo, Settings, Kept, Aside; public SeedAt[] Seeds;
}
static class Seeds {
    static string top, dir; static int made = 0, wrong = 0, ran = 0;
    static bool open = false;
    static string P(string rel) { return Path.Combine(dir, rel.Replace('/', '\\')); }
    static void Put(string rel, string text) { Directory.CreateDirectory(Path.GetDirectoryName(P(rel))); File.WriteAllText(P(rel), text, new UTF8Encoding(false)); }
    static void Seed(SeedAt s) {
        Put(s.At + "/romfs/a.bin", s.Body); Put(s.At + "/romfs/b.bin", s.Body); Put(s.At + "/rando_manifest.txt", "romfs/a.bin\nromfs/b.bin\n");
        string words = s.Wrong.StartsWith("stamp ") ? " " + s.Wrong.Substring(6) : "";
        Put(s.At + "/rando_stamp.txt", "placement 51 seed " + s.Number + " chests 3 keys 0" + words + "\nfixes 110\n");
        var checks = new StringBuilder();
        for (int i = 0; i < s.Items.Length; i++) checks.Append("F|C" + i + "|F|CA|1 2 3|-|" + i.ToString("x16") + "|" + s.Items[i] + "\n");
        Put(s.At + "/checks.txt", checks.ToString());
        if (s.Wrong.Contains("no b")) File.Delete(P(s.At + "/romfs/b.bin"));
        if (s.Wrong.Contains("no stamp")) File.Delete(P(s.At + "/rando_stamp.txt"));
        if (s.Wrong.Contains("no checks")) File.Delete(P(s.At + "/checks.txt"));
        if (s.Wrong.Contains("no list")) File.Delete(P(s.At + "/rando_manifest.txt"));
    }
    static void Make(Case c) {
        dir = Path.Combine(top, (++made).ToString());
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        open = false;
        Put("hookshot_options.ini", "dlss=3\nrando_on=" + (c.On ? 1 : 0) + "\n" + c.Options + "pad_a=1\n");
        Put("user/save_slots/save_rando.txt", "A\n1|A\n2|B\n");
        Directory.CreateDirectory(P("user/save_rando"));
        if (c.Progress) Put("user/save_rando/x/progress.sav", "A's");
        Put("rando/collected.txt", "A's record");
        Put("user/save_slots/save_rando/B/x/progress.sav", "B's"); Put("user/save_slots/save_rando/B.collected.txt", "B's record");
        for (int i = 0; i < c.Settings.Length; i += 2) Put("user/save_slots/seeds/" + c.Settings[i] + ".txt", c.Settings[i + 1]);
        foreach (var s in c.Seeds) Seed(s);
    }
    static SortedDictionary<string, string> Tree() {
        var t = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (string f in Directory.GetFiles(dir, "*", SearchOption.AllDirectories)) t[f.Substring(dir.Length)] = Convert.ToBase64String(File.ReadAllBytes(f));
        return t;
    }
    static bool SameTree(SortedDictionary<string, string> a, SortedDictionary<string, string> b) {
        if (a.Count != b.Count) return false;
        foreach (var e in a) { string v; if (!b.TryGetValue(e.Key, out v) || v != e.Value) return false; }
        return true;
    }
    static bool Filled(string path) { return File.Exists(path) && new FileInfo(path).Length > 0; }
    // (by this check's own look, never the launcher's)
    static List<string> Bodies(bool whole, bool unusedOnly) {
        var found = new List<string>();
        var used = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { P("mods/rando-seed"), P("user/save_slots/seeds/A"), P("user/save_slots/seeds/B") };
        foreach (string a in Directory.GetFiles(dir, "a.bin", SearchOption.AllDirectories)) {
            string romfs = Path.GetDirectoryName(a), at = Path.GetDirectoryName(romfs), b = Path.Combine(romfs, "b.bin");
            if (whole && !(Filled(b) && File.ReadAllText(a) == File.ReadAllText(b) && Filled(Path.Combine(at, "rando_stamp.txt")) &&
                           Filled(Path.Combine(at, "rando_manifest.txt")) && Filled(Path.Combine(at, "checks.txt")))) continue;
            if (!unusedOnly || !used.Contains(at)) found.Add(File.ReadAllText(a));
        }
        found.Sort(StringComparer.Ordinal);
        return found;
    }
    static string Body(string at) { return File.Exists(P(at + "/romfs/a.bin")) ? File.ReadAllText(P(at + "/romfs/a.bin")) : null; }
    static string Told = "";
    static List<string> Asked = new List<string>();
    static Func<string, string, string, string> Ask(string[] answers, bool opens) {
        var left = new Queue<string>(answers);
        return delegate(string what, string words, string save) {
            Asked.Add(what);
            if (opens) { open = true; atQuestion = Tree(); }
            return left.Count > 0 ? left.Dequeue() : "";
        };
    }
    static SortedDictionary<string, string> atQuestion; static int toolRuns;
    static Func<string> Tool(string does) {
        return delegate {
            toolRuns++;
            if (does == "nothing") return null;
            if (does == "fails") return "no zstandard";
            int number = 0;
            foreach (string l in File.ReadAllLines(P("hookshot_options.ini"))) if (l.StartsWith("rando_seed=")) number = int.Parse(l.Substring(11));
            if (Directory.Exists(P("mods/rando-seed"))) Directory.Delete(P("mods/rando-seed"), true);
            if (does == "none" || does == "gone") return does == "none" ? null : "it was killed";
            Seed(new SeedAt { At = "mods/rando-seed", Number = number, Body = "MADE " + number, Wrong = does == "half" ? "no b, no stamp" : "",
                              Items = does == "again" ? new[] { "Bow", "Nut", "Bomb", "Key" } : new[] { "Other", "Other", "Other", "Other" } });
            return does == "half" ? "it was killed" : null;
        };
    }
    static void Say(string what, List<string> bad) {
        ran++;
        if (bad.Count > 0) wrong++;
        Console.WriteLine((bad.Count == 0 ? "RIGHT  " : "WRONG  ") + what + (bad.Count == 0 ? "" : "\n         " + string.Join("\n         ", bad.ToArray())));
    }
    static string S(IEnumerable<string> l) { return "[" + string.Join(", ", new List<string>(l).ToArray()) + "]"; }
    static void Lost(List<string> before, string[] mayGo, List<string> bad) {
        var now = Bodies(true, false);
        foreach (string b in before) if (!now.Contains(b) && Array.IndexOf(mayGo, b) < 0) bad.Add("a whole seed was lost: " + b);
    }
    static string Do(Case c, bool opens) {
        Asked.Clear(); Told = "";
        if (c.Do == "switch") { string no = SaveSlots.Select(dir, "save_rando", "B"); return no == null ? "switched" : "refused: " + no.Split('\n')[0]; }
        return SaveSlots.PlaySeed(dir, Ask(c.Answers, opens), delegate(string t) { Told = t; }, Tool(c.Tool)).ToString();
    }
    static Case Named(string name) { foreach (var c in Cases.All) if (c.Name == name) return c; throw new Exception("no case " + name); }
    static int Main(string[] args) {
        top = Path.Combine(args[0], "seeds");
        SaveSlots.GameOpen = delegate { return open; };
        Console.WriteLine("== the shared cases");
        foreach (var c in Cases.All) {
            var bad = new List<string>();
            Make(c);
            var before = Tree(); var whole = Bodies(true, false);
            string did;
            try { did = Do(c, false); } catch (Exception ex) { did = "error"; bad.Add("threw " + ex.GetType().Name + ": " + ex.Message); }
            Lost(whole, c.MayGo, bad);
            if (c.Do == "switch" && did != "switched") bad.Add(did);
            if (c.Started != null && did != c.Started) bad.Add("started " + did + ", not " + c.Started + " | asked " + S(Asked) + " | told " + Told.Split('\n')[0]);
            if (c.Same && !SameTree(before, Tree())) bad.Add("files changed");
            if (c.HasLive && Body("mods/rando-seed") != c.Live) bad.Add("live is " + Body("mods/rando-seed") + ", not " + c.Live);
            for (int i = 0; i < c.Kept.Length; i += 2)
                if (Body("user/save_slots/seeds/" + c.Kept[i]) != c.Kept[i + 1]) bad.Add("kept " + c.Kept[i] + " is " + Body("user/save_slots/seeds/" + c.Kept[i]));
            if (c.Aside != null && S(c.Aside) != S(Bodies(false, true))) bad.Add("aside " + S(Bodies(false, true)) + ", not " + S(c.Aside));
            Say(c.Name, bad);
        }
        Console.WriteLine("== played again three times: nothing more is set aside");
        foreach (var c in Cases.All) {
            if (c.Do != "play" || c.Started != "True") continue;
            var bad = new List<string>();
            Make(c);
            try {
                Do(c, false);
                string once = S(Bodies(false, true));
                for (int i = 0; i < 3; i++) SaveSlots.PlaySeed(dir, Ask(new[] { "yes", "yes" }, false), delegate { }, Tool(c.Tool));
                if (once != S(Bodies(false, true))) bad.Add(once + " became " + S(Bodies(false, true)));
            } catch (Exception ex) { bad.Add("threw " + ex.Message); }
            Say(c.Name, bad);
        }
        Console.WriteLine("== the game opened during the first question");
        foreach (var c in Cases.All) {
            if (c.Answers.Length == 0 || c.Started != "True") continue;
            var bad = new List<string>();
            Make(c);
            string said = "";
            atQuestion = null;
            try { if (Do(c, true) == "True") bad.Add("it was started"); } catch (SaveSlots.NotNow ex) { said = ex.Message; }
            if (!said.Contains("is open")) bad.Add("it didn't say so: " + said);
            if (atQuestion == null || !SameTree(atQuestion, Tree())) bad.Add("files changed after it was opened");
            Say(c.Name, bad);
        }
        Console.WriteLine("== the launcher's own");
        {   // only looking
            var bad = new List<string>();
            Make(Named("a healthy change of save"));
            Directory.Move(P("user/save_slots/seeds/A"), P("user/save_slots/seeds/A.old"));
            File.Move(P("user/save_slots/seeds/B.txt"), P("user/save_slots/seeds/B.txt.was"));
            var before = Tree();
            foreach (string n in new[] { "A", "B" }) {
                if (!SaveSlots.SeedKept(dir, n)) bad.Add(n + " isn't seen as kept");
                SaveSlots.SeedDiffers(dir, n); SaveSlots.SeedState(dir, n); SaveSlots.SeedOf(dir, n); SaveSlots.SeedTag(dir, n);
            }
            if (!SameTree(before, Tree())) bad.Add("looking changed files");
            Say("looking changes nothing", bad);
        }
        {   // the live seed under its waiting name
            foreach (var c in Cases.All) {
                SeedAt live = Array.Find(c.Seeds, s => s.At == "mods/rando-seed");
                if (live == null || live.Wrong != "" || Array.Exists(c.Seeds, s => s.At == "mods/.o")) continue;
                var bad = new List<string>();
                Make(c);
                Directory.Move(P("mods/rando-seed"), P("mods/.o"));
                var before = Tree(); var whole = Bodies(true, false);
                try { Do(c, false); } catch (Exception ex) { bad.Add("threw " + ex.Message); }
                Lost(whole, c.MayGo, bad);
                if (c.Same && !SameTree(before, Tree())) bad.Add("files changed");
                if (!c.Same && c.HasLive && Body("mods/rando-seed") != c.Live) bad.Add("live is " + Body("mods/rando-seed"));
                Say("under its waiting name: " + c.Name, bad);
            }
        }
        {   // nothing changed: nothing is written
            var bad = new List<string>();
            var c = Named("a healthy Play");
            Make(c); Do(c, false);
            var stamp = new Dictionary<string, DateTime>();
            foreach (string f in Directory.GetFiles(dir, "*", SearchOption.AllDirectories)) { File.SetLastWriteTimeUtc(f, new DateTime(2001, 1, 1)); }
            Do(c, false);
            foreach (string f in Directory.GetFiles(dir, "*", SearchOption.AllDirectories)) if (File.GetLastWriteTimeUtc(f).Year != 2001) bad.Add("written again: " + f);
            Say("a Play with nothing changed writes nothing", bad);
        }
        {   // half a seed, or one of another number, is never kept
            foreach (string how in new[] { "no b", "no stamp", "no list", "other number" }) {
                var bad = new List<string>();
                Make(Named("a healthy Play"));
                if (how == "other number") Seed(new SeedAt { At = "mods/rando-seed", Number = 6, Body = "SIX", Items = new[] { "Bow" }, Wrong = "" });
                else Seed(new SeedAt { At = "mods/rando-seed", Number = 5, Body = "HALF", Items = new[] { "Bow" }, Wrong = how });
                var before = Tree();
                try { SaveSlots.SeedKeep(dir, "A"); } catch (Exception ex) { bad.Add("threw " + ex.Message); }
                if (!SameTree(before, Tree())) bad.Add("files changed");
                Say("never kept: " + how, bad);
            }
        }
        {   // settings that can't be written (a folder is in their .part's way)
            var bad = new List<string>();
            Make(Named("own: another save's seed is kept already"));
            Directory.CreateDirectory(P("hookshot_options.ini.part"));
            var before = Tree();
            try { SaveSlots.SeedOwn(dir, "A"); bad.Add("no error"); } catch (Exception) { }
            if (!SameTree(before, Tree())) bad.Add("not all is back");
            Say("settings that can't be written bring the seed back", bad);
        }
        {   // it can't be set aside (a file is in the folder's place)
            foreach (var c in Cases.All) {
                if (c.Aside == null || c.Aside.Length == 0 || c.Name.Contains("left by") || c.Name.StartsWith("keep:")) continue;
                var bad = new List<string>();
                Make(c);
                Put("user/willow_seeds_set_aside", "a file");
                string live = Body("mods/rando-seed"), did = "";
                toolRuns = 0;
                try { did = Do(c, false); } catch (Exception) { did = "error"; }
                if (did == "True" || did == "switched") bad.Add("it went on");
                if (Body("mods/rando-seed") != live) bad.Add("the seed there was is gone");
                if (toolRuns > 0) bad.Add("the tool ran");
                if (File.Exists(P("user/willow_switching.txt"))) bad.Add("it is locked");
                Say("can't be set aside: " + c.Name, bad);
            }
        }
        {   // new seed for a save with progress, then back out
            var bad = new List<string>();
            Make(Named("a healthy Play"));
            var whole = Bodies(true, false);
            string no = SaveSlots.SeedSet(dir, "A", new List<string> { "rando_chests=3", "rando_seed=8" });
            if (no != null) bad.Add(no);
            Lost(whole, new string[0], bad);
            Say("New seed for a save with progress costs no seed", bad);
        }
        {   // New seed, with a file of the old one held by another program as that is cleaned up (readable, but not to be deleted)
            var bad = new List<string>();
            Make(Named("a healthy Play"));
            string no;
            using (new FileStream(P("user/save_slots/seeds/A/romfs/b.bin"), FileMode.Open, FileAccess.Read, FileShare.Read))
                no = SaveSlots.SeedSet(dir, "A", new List<string> { "rando_chests=3", "rando_seed=8" });
            bool eight = Array.IndexOf(File.ReadAllLines(P("hookshot_options.ini")), "rando_seed=8") >= 0;
            // (Windows may refuse the move of a folder with an open file: then all is as it was. Either way, never one's files with the other's settings)
            // (its first files are deleted before the held one is reached, so any part of it counts)
            if (no == null && (!eight || Directory.Exists(P("mods/rando-seed")))) bad.Add("settings of 8: " + eight + ", and there is a live seed, or part of one");
            if (no != null && (eight || Body("mods/rando-seed") != "FIVE" || Body("user/save_slots/seeds/A") != "FIVE" || SaveSlots.SeedState(dir, "A") != "whole"))
                bad.Add("it failed (" + no + ") and isn't as it was");
            if (!Bodies(true, false).Contains("FIVE")) bad.Add("FIVE is lost");
            try { SaveSlots.SeedIn(dir, "A"); } catch (Exception ex) { bad.Add("threw " + ex.Message); }
            if (no == null ? Directory.Exists(P("mods/rando-seed")) : Body("mods/rando-seed") != "FIVE") bad.Add("put in again, the live one isn't right");
            Say("New seed with a file of the old one held", bad);
        }
        foreach (string how in new[] { "fits", "other number", "no b", "no stamp" }) {   // what a stop in New seed leaves
            var bad = new List<string>();
            Make(Named("a healthy Play"));
            Directory.Delete(P("user/save_slots/seeds/A"), true);
            Put("user/save_slots/seeds/A.txt", "rando_seed=8\nrando_chests=3\n");
            Seed(new SeedAt { At = "user/save_slots/.g/A", Number = how == "other number" ? 7 : 8, Body = "WAITS", Items = new[] { "Bow" }, Wrong = how.StartsWith("no") ? how : "" });
            if ((SaveSlots.SeedState(dir, "A") == "whole") != (how == "fits")) bad.Add("it is " + SaveSlots.SeedState(dir, "A"));
            SaveSlots.SeedIn(dir, "A");
            if (how == "fits" ? Body("mods/rando-seed") != "WAITS" : Directory.Exists(P("mods/rando-seed"))) bad.Add("live is " + Body("mods/rando-seed"));
            if (Body("user/save_slots/.g/A") == null && Body("user/save_slots/seeds/A") == null) bad.Add("it was thrown away");
            if (how == "other number") {   // (and the next New seed sets it aside, and clears its place)
                string no = SaveSlots.SeedSet(dir, "A", new List<string> { "rando_chests=3", "rando_seed=9" });
                if (no != null || !Bodies(true, true).Contains("WAITS") || Directory.Exists(P("user/save_slots/.g/A"))) bad.Add("the next one: " + no);
            }
            Say("New seed's old files: " + how, bad);
        }
        foreach (string what in new[] { "delete", "copy" }) {
            var bad = new List<string>();
            Make(Named("a healthy change of save"));
            Seed(new SeedAt { At = "user/save_slots/.g/" + (what == "copy" ? "New" : "B"), Number = 6, Body = "WAITS", Items = new[] { "Bow" }, Wrong = "" });
            string no = what == "copy" ? SaveSlots.Copy(dir, "save_rando", "A", "New") : SaveSlots.Delete(dir, "save_rando", "B");
            if (no != null) bad.Add(no);
            if (what == "copy" && (!Bodies(true, true).Contains("WAITS") || Body("user/save_slots/seeds/New") != "FIVE")) bad.Add("the copy has " + Body("user/save_slots/seeds/New"));
            if (Directory.Exists(P("user/save_slots/.g/" + (what == "copy" ? "New" : "B")))) bad.Add("it is still there");
            Say("New seed's old files, then " + what, bad);
        }
        // a new seed confirmed for a save that is started over: its progress goes first, and is never left on another seed
        for (int at = 0; at <= 5; at++)
            foreach (string what in new[] { "game", "held", "settings", "options" }) {
                if (what != "game" && at > 0) continue;
                var bad = new List<string>();
                Make(Named("a healthy Play"));
                int looks = 0, stop = at;
                if (what == "game" && at > 0) SaveSlots.GameOpen = delegate { return ++looks >= stop; };
                if (what == "settings") Directory.CreateDirectory(P("user/save_slots/seeds/A.txt.part"));
                if (what == "options") Directory.CreateDirectory(P("hookshot_options.ini.part"));
                FileStream held = what == "held" ? new FileStream(P("user/save_rando/x/progress.sav"), FileMode.Open, FileAccess.Read, FileShare.Read) : null;
                string no = SaveSlots.SetNewSeed(dir, "A", new List<string> { "rando_chests=3", "rando_seed=8" }, true);
                if (held != null) held.Close();
                SaveSlots.GameOpen = delegate { return open; };
                bool fine = what == "game" && at == 0, progress = File.Exists(P("user/save_rando/x/progress.sav"));
                bool eight = Array.IndexOf(File.ReadAllLines(P("hookshot_options.ini")), "rando_seed=8") >= 0;
                if ((no == null) != fine) bad.Add("it said " + no);
                if (progress && (eight || Body("mods/rando-seed") != "FIVE" || SaveSlots.SeedState(dir, "A") != "whole" || SaveSlots.SeedDiffers(dir, "A")))
                    bad.Add("there is progress, and its seed isn't as it was: " + SaveSlots.SeedState(dir, "A"));
                if (what == "game" && at == 1 && !progress) bad.Add("the game was open first, and the progress is gone");
                if (what == "held" && !progress) bad.Add("the progress is gone");
                if (fine && (progress || !eight || Body("mods/rando-seed") != null)) bad.Add("done, but progress " + progress + ", live " + Body("mods/rando-seed"));
                if (!progress && !fine && (eight || Body("mods/rando-seed") != "FIVE")) bad.Add("the old seed isn't the one it has: " + Body("mods/rando-seed"));
                if (!Bodies(true, false).Contains("FIVE")) bad.Add("FIVE is lost");
                Say("started over on a new seed: " + what + " " + at, bad);
            }
        // a seed whose list or stamp can't be read (held by another program) is never taken away as a damaged one
        foreach (string file in new[] { "rando_manifest.txt", "rando_stamp.txt" })
            foreach (string what in new[] { "another seed", "Chests off", "Chests off, chosen", "the tool", "own", "New seed", "a change of save", "copy over an old one" }) {
                var bad = new List<string>();
                string off = "rando_seed=5\nrando_chests=0\n", on5 = "rando_seed=5\nrando_chests=3\n", at = "user/save_slots/seeds/A";
                Make(Named("a healthy change of save"));
                Action<string> options = delegate(string lines) { Put("hookshot_options.ini", "dlss=3\nrando_on=1\n" + lines + "pad_a=1\n"); };
                Put("user/save_slots/seeds/A.txt", on5);
                if (what == "another seed" || what == "Chests off") { Directory.Delete(P("user/save_rando"), true); Directory.CreateDirectory(P("user/save_rando")); }
                if (what == "another seed" || what.StartsWith("Chests")) Directory.Delete(P("mods/rando-seed"), true);
                if (what.StartsWith("Chests")) options(off);
                if (what == "another seed") options("rando_seed=9\nrando_chests=3\n");
                if (what == "copy over an old one") {
                    at = "user/save_slots/seeds/New";
                    Directory.Move(P("user/save_slots/seeds/B"), P("user/save_slots/seeds/B2"));
                    Seed(new SeedAt { At = at, Number = 5, Body = "ONLY", Items = new[] { "Bow", "Bow", "Bow", "Bow" }, Wrong = "" });
                } else if (what == "the tool" || what == "own" || what == "a change of save") {
                    at = "mods/rando-seed";
                    Seed(new SeedAt { At = at, Number = 5, Body = "ONLY", Items = new[] { "Bow", "Bow", "Bow", "Bow" }, Wrong = "" });
                    if (what == "own") {
                        Put("user/save_slots/seeds/A.txt", "rando_seed=9\nrando_chests=3\n");
                        Seed(new SeedAt { At = "user/save_slots/seeds/A", Number = 9, Body = "KEPT", Items = new[] { "Nut" }, Wrong = "" });
                    }
                } else Seed(new SeedAt { At = at, Number = 5, Body = "ONLY", Items = new[] { "Bow", "Bow", "Bow", "Bow" }, Wrong = "" });
                bool went = false;
                toolRuns = 0;
                using (new FileStream(P(at + "/" + file), FileMode.Open, FileAccess.ReadWrite, FileShare.None)) {
                    try {
                        if (what == "New seed") went = SaveSlots.SeedSet(dir, "A", new List<string> { "rando_chests=3", "rando_seed=8" }) == null;
                        else if (what == "a change of save") went = SaveSlots.Select(dir, "save_rando", "B") == null;
                        else if (what == "copy over an old one") went = SaveSlots.Copy(dir, "save_rando", "A", "New") == null;
                        else went = SaveSlots.PlaySeed(dir, Ask(what == "own" ? new[] { "own", "no" } : what.EndsWith("chosen") ? new[] { "new", "no", "no" } : new[] { "no" }, false),
                                                       delegate { }, Tool(what.StartsWith("Chests") ? "none" : what == "another seed" ? "other" : "again"));
                    } catch (IOException) { } catch (UnauthorizedAccessException) { }
                }
                if (went) bad.Add("it went on");
                if (what == "the tool" && toolRuns > 0) bad.Add("the tool ran");
                if (Body(at) != "ONLY" || !Bodies(true, false).Contains("ONLY")) bad.Add("the only copy is gone: " + Body(at));
                if (File.Exists(P("user/willow_switching.txt"))) bad.Add("it is locked");
                Say("can't be read (" + file + "): " + what, bad);
            }
        foreach (string how in new[] { "no list", "no stamp", "no b" }) {   // (one that is damaged but can be read stops nothing)
            var bad = new List<string>();
            Make(Named("keep: an empty save's whole seed is set aside before another's takes its place"));
            Seed(new SeedAt { At = "user/save_slots/seeds/A", Number = 5, Body = "HALF", Items = new[] { "Bow" }, Wrong = how });
            try { if (!SaveSlots.PlaySeed(dir, Ask(new string[0], false), delegate { }, Tool("other"))) bad.Add("it stopped"); } catch (Exception ex) { bad.Add("threw " + ex.Message); }
            if (Body("user/save_slots/seeds/A") != "MADE 9") bad.Add("kept is " + Body("user/save_slots/seeds/A"));
            string no = SaveSlots.SeedSet(dir, "A", new List<string> { "rando_chests=3", "rando_seed=8" });
            if (no != null) bad.Add("New seed: " + no);
            Say("damaged, but it can be read: " + how, bad);
        }
        {   // Copy save keeps a save's progress, its seed and its record, for when it is started over
            var bad = new List<string>();
            Make(Named("a healthy Play"));
            string no = SaveSlots.Copy(dir, "save_rando", "A", "Kept") ?? SaveSlots.SetNewSeed(dir, "A", new List<string> { "rando_chests=3", "rando_seed=8" }, true) ??
                        SaveSlots.Select(dir, "save_rando", "Kept");
            if (no != null) bad.Add(no);
            if (!File.Exists(P("user/save_rando/x/progress.sav")) || File.ReadAllText(P("user/save_rando/x/progress.sav")) != "A's") bad.Add("its progress isn't there");
            if (Body("mods/rando-seed") != "FIVE" || Array.IndexOf(File.ReadAllLines(P("hookshot_options.ini")), "rando_seed=5") < 0) bad.Add("its seed is " + Body("mods/rando-seed"));
            if (File.ReadAllText(P("rando/collected.txt")) != "A's record") bad.Add("its record isn't there");
            Say("Copy save, then started over: the copy has its progress and its seed", bad);
        }
        foreach (bool both in new[] { false, true })   // (where a stop left a kept seed: the newest place first)
            foreach (string place in new[] { ".o/A", "seeds/A.old" }) {
                if (both && place != ".o/A") continue;
                var bad = new List<string>();
                Make(Named("a healthy Play"));
                Directory.Delete(P("user/save_slots/seeds/A"), true);
                Seed(new SeedAt { At = "user/save_slots/" + place, Number = 5, Body = "WAITS", Items = new[] { "Bow" }, Wrong = "" });
                if (both) Seed(new SeedAt { At = "user/save_slots/seeds/A.old", Number = 5, Body = "OLDER", Items = new[] { "Nut" }, Wrong = "" });
                if (SaveSlots.SeedState(dir, "A") != "whole") bad.Add("it is " + SaveSlots.SeedState(dir, "A"));
                SaveSlots.SeedIn(dir, "A");
                if (Body("mods/rando-seed") != "WAITS" || Body("user/save_slots/seeds/A") != "WAITS") bad.Add("live is " + Body("mods/rando-seed"));
                Say("found where a stop left it: " + place + (both ? ", with an older one" : ""), bad);
            }
        foreach (var c in Cases.All) {   // a kept seed that can't be set aside (a file is in the folder's place) is never replaced
            if (!c.Name.StartsWith("keep:") || c.Aside == null || Array.IndexOf(c.Aside, "FIVE") < 0 || Array.Exists(c.Seeds, x => x.At.Contains(".o"))) continue;
            var bad = new List<string>();
            Make(c);
            Put("user/willow_seeds_set_aside", "a file");
            try { if (SaveSlots.PlaySeed(dir, Ask(new[] { "no" }, false), delegate { }, Tool(c.Tool))) bad.Add("it was started"); } catch (Exception ex) { bad.Add("threw " + ex.Message); }
            if (Body("user/save_slots/seeds/A") != "FIVE") bad.Add("kept is " + Body("user/save_slots/seeds/A"));
            Say("never replaced when it can't be set aside: " + c.Name, bad);
        }
        {   // an old seed in mods\.o is set aside and taken away before the tool runs
            var bad = new List<string>();
            var c = Array.Find(Cases.All, x => x.Name.StartsWith("an old seed that waits in mods never"));
            Make(c);
            bool waits = true;
            var tool = Tool(c.Tool);
            SaveSlots.PlaySeed(dir, Ask(c.Answers, false), delegate { }, delegate { waits = Directory.Exists(P("mods/.o")); return tool(); });
            if (waits || Directory.Exists(P("mods/.o"))) bad.Add("it is still there" + (waits ? " as the tool runs" : ""));
            if (!Bodies(true, true).Contains("STALE")) bad.Add("it is lost");
            Say("an old seed in mods is gone before the tool runs", bad);
        }
        // a save named as a copy of another's once waited: never taken, replaced or deleted with it
        foreach (string end in new[] { ".old", ".new", ".gone" })
            foreach (string what in new[] { "delete", "new seed", "start over", "copy", "rename", "look" }) {
                var bad = new List<string>();
                string n = "Run" + end;
                Make(Named("a healthy Play"));
                Put("user/save_slots/save_rando.txt", "A\n1|A\n2|B\nRun\n" + n + "\n");
                Put("user/save_slots/seeds/" + n + ".txt", "rando_seed=7\nrando_chests=3\n");
                Seed(new SeedAt { At = "user/save_slots/seeds/" + n, Number = 7, Body = "SEVEN", Items = new[] { "Bow" }, Wrong = "" });
                string no = null;
                if (what == "delete") no = SaveSlots.Delete(dir, "save_rando", "Run");
                if (what == "new seed") no = SaveSlots.SeedSet(dir, "Run", new List<string> { "rando_chests=3", "rando_seed=8" });
                if (what == "start over") no = SaveSlots.StartOver(dir, "save_rando", "Run");
                if (what == "copy") { SaveSlots.Delete(dir, "save_rando", "Run"); no = SaveSlots.Copy(dir, "save_rando", "A", "Run"); }
                if (what == "rename") { SaveSlots.Delete(dir, "save_rando", "Run"); no = SaveSlots.Rename(dir, "save_rando", "B", "Run"); }
                if (what == "look") { SaveSlots.SeedIn(dir, "Run"); if (SaveSlots.SeedKept(dir, "Run") || SaveSlots.SeedState(dir, "Run") == "whole") bad.Add("Run has its seed"); }
                if (no != null) bad.Add(no);
                if (Body("user/save_slots/seeds/" + n) != "SEVEN" || SaveSlots.SeedState(dir, n) != "whole") bad.Add(n + "'s seed is " + Body("user/save_slots/seeds/" + n));
                Say(what + ": Run beside " + n, bad);
            }
        foreach (string what in new[] { "left", "its settings", "its other settings", "the list", "other letters", "the first line", "its saves" }) {
            var bad = new List<string>();
            Make(Named("a healthy Play"));
            Directory.Move(P("user/save_slots/seeds/A"), P("user/save_slots/seeds/A.old"));
            if (what == "its settings") Put("user/save_slots/seeds/A.old.txt", "rando_seed=5\n");
            if (what == "its other settings") Put("user/save_slots/seeds/A.old.txt.was", "rando_seed=5\n");
            if (what == "the list") Put("user/save_slots/save_rando.txt", "A\n1|A\n2|B\nA.old\n");
            if (what == "other letters") Put("user/save_slots/save_rando.txt", "A\n1|A\n2|B\na.OLD\n");
            if (what == "the first line") Put("user/save_slots/save_rando.txt", "A.old\n1|A\n2|B\n");
            if (what == "its saves") Put("user/save_slots/save_rando/A.old/x/progress.sav", "A.old's");
            if ((SaveSlots.SeedState(dir, "A") == "whole") != (what == "left")) bad.Add("A's seed is " + SaveSlots.SeedState(dir, "A"));
            Say("told from what a stop left: " + what, bad);
        }
        {   // New seed for an empty save: its whole seed is set aside
            var bad = new List<string>();
            var c = Named("keep: an empty save's whole seed is set aside before another's takes its place");
            Make(c);
            string no = SaveSlots.SeedSet(dir, "A", new List<string> { "rando_chests=3", "rando_seed=8" });
            if (no != null) bad.Add(no);
            if (S(Bodies(false, true)) != "[FIVE]") bad.Add("aside " + S(Bodies(false, true)));
            Say("New seed for an empty save costs no seed", bad);
        }
        // the game opened while the question was asked: nothing is changed
        foreach (string what in new[] { "start over", "start over, not played", "delete", "copies: restore", "copies: restore, kept first", "copies: update" }) {
            var bad = new List<string>();
            Make(Named("a healthy change of save"));
            Put("user/save_copies/save_rando/one/x/progress.sav", "an older one");
            var before = Tree();
            open = true;
            string no = "";
            try {
                no = what == "start over" ? SaveSlots.StartOver(dir, "save_rando", "A") : what.StartsWith("start") ? SaveSlots.StartOver(dir, "save_rando", "B") :
                     what == "delete" ? SaveSlots.Delete(dir, "save_rando", "B") : what == "copies: update" ? SaveCopies.Update(dir, "save_rando", "one") :
                     SaveCopies.Restore(dir, "save_rando", "one", DateTime.Now, what.EndsWith("first"));
            } catch (Exception ex) { bad.Add("threw " + ex.GetType().Name); }
            if (no == null || !no.Contains("is open")) bad.Add("it said " + no);
            if (!SameTree(before, Tree())) bad.Add("files changed");
            open = false;
            Say("the game is open: " + what, bad);
        }
        {   // a read-only file in the seed
            var bad = new List<string>();
            Make(Named("own: the only copy of the seed there is, is set aside"));
            File.SetAttributes(P("mods/rando-seed/romfs/a.bin"), FileAttributes.ReadOnly);
            File.SetAttributes(P("user/save_slots/seeds/A/romfs/a.bin"), FileAttributes.ReadOnly);
            try { string no = SaveSlots.SeedOwn(dir, "A"); if (no != null) bad.Add(no); } catch (Exception ex) { bad.Add("threw " + ex.Message); }
            if (Body("mods/rando-seed") != "FIVE" || S(Bodies(false, true)) != "[NINE]") bad.Add("live " + Body("mods/rando-seed") + ", aside " + S(Bodies(false, true)));
            Say("read-only files are no dead end", bad);
            foreach (string f in Directory.GetFiles(dir, "*", SearchOption.AllDirectories)) File.SetAttributes(f, FileAttributes.Normal);
        }
        {   // what counts as moved: a seed written again against the one kept (bug 166)
            string c = "# the checks\nForest|Chest|F|CA|1 2 3|-|00000000000000aa|Bow|1 2 4\nForest|Pot|F|CA|5 2 3|-|00000000000000bb|Nut\nMarket|Shelf 1|M|CA|7 8 9|BM|-|Bomb\n",
                   d = "Forest|Fire|The Forest|The Fire\n", b = "Gohma|Dodongo|a|b\n", pot = "# the checks\nForest|Pot|F|CA|5 2 3|-|00000000000000bb|Nut\n";
            var moved = typeof(SaveSlots).GetMethod("Moved", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static);
            Action<string, bool, string[], string[]> one = delegate(string what, bool want, string[] kept, string[] live) {
                var bad = new List<string>();
                dir = Path.Combine(top, (++made).ToString());
                for (int i = 0; i < 3; i++) {
                    string name = new[] { "checks.txt", "entrances.txt", "boss_doors.txt" }[i];
                    Directory.CreateDirectory(P("kept")); Directory.CreateDirectory(P("live"));
                    if (kept[i] != null) Put("kept/" + name, kept[i]);
                    if (live[i] != null) Put("live/" + name, live[i]);
                }
                if ((bool)moved.Invoke(null, new object[] { P("kept"), P("live") }) != want) bad.Add("it says " + !want);
                Say("moved or not: " + what, bad);
            };
            var all = new[] { c, d, b };
            one("nothing kept", false, new string[] { null, null, null }, all);
            one("the same", false, all, all);
            one("other line ends", false, all, new[] { c.Replace("\n", "\r\n"), d.Replace("\n", "\r\n"), b.Replace("\n", "\r\n") });
            one("other words", false, all, new[] { c.Replace("Chest", "Big chest").Replace("Shelf 1", "The first shelf").Replace("|-|0", "|ZL|0"), "Forest|Fire|Another word|For it\n", b });
            one("one check more", false, all, new[] { c + "New|Check|N|CA|1 1 1|-|00000000000000cc|Boomerang\n", d, b });
            one("an item", true, all, new[] { c.Replace("aa|Bow", "aa|Nut"), d, b });
            one("a shelf's item", true, all, new[] { c.Replace("-|Bomb", "-|Bow"), d, b });
            one("a door", true, all, new[] { c, d.Replace("|Fire|", "|Water|"), b });
            one("no doors", true, all, new[] { c, null, b });
            one("a boss", true, all, new[] { c, d, b.Replace("|Dodongo|", "|Barinade|") });
            one("no bosses", true, all, new[] { c, d, null });
            one("no checks", true, all, new[] { null, d, b });
            one("fewer than half", true, all, new[] { pot, d, b });
            one("bosses now", true, new[] { c, d, null }, all);
        }
        // (bug 167) after a tool that failed or moved something, the save's settings are back with its seed, and no other setting is touched
        foreach (string does in new[] { "again", "other", "fails", "half", "gone" }) {
            var bad = new List<string>();
            Make(Named("a seed the tool moves, put back, is never piled up"));
            string text = "rando_seed=5\nrando_chests=3\nrando_fast_push=1\n", ini = P("hookshot_options.ini");
            Put("user/save_slots/seeds/A.txt", text);
            File.WriteAllText(ini, File.ReadAllText(ini).Replace("pad_a=1", "rando_fast_push=0\npad_a=1"));
            SaveSlots.PlaySeed(dir, Ask(new string[0], false), delegate(string t) { }, Tool(does));
            var now = new List<string>(File.ReadAllLines(ini));
            string push = does == "again" ? "rando_fast_push=0" : "rando_fast_push=1";
            if (!now.Contains(push) || !now.Contains("rando_seed=5") || !now.Contains("dlss=3") || !now.Contains("pad_a=1") || !now.Contains("rando_on=1"))
                bad.Add("the settings are " + S(now));
            if (does != "again" && !new List<string>(File.ReadAllLines(P("user/save_slots/seeds/A.txt"))).Contains(push)) bad.Add("the save's own settings changed");
            if (does != "again" && (Body("mods/rando-seed") != "FIVE" || Body("user/save_slots/seeds/A") != "FIVE")) bad.Add("its seed isn't back");
            Say("the settings after the tool: " + does, bad);
        }
        // the copy that isn't whole gets its files from the seed there is, only when that is surely the same one; its settings stay
        foreach (string how in new[] { "same", "number", "chests", "keys", "items", "no stamp", "empty file" }) {
            var bad = new List<string>();
            Make(Named("repaired with the same list and stamp"));
            string stamp = "placement 51 seed 5 chests 3 keys 0\n", text = File.ReadAllText(P("user/save_slots/seeds/A.txt"));
            if (how == "number") stamp = stamp.Replace("seed 5", "seed 6");
            if (how == "chests") stamp = stamp.Replace("chests 3", "chests 1");
            if (how == "keys") stamp = stamp.Replace("keys 0", "keys 2");
            Put("mods/rando-seed/rando_stamp.txt", stamp);
            if (how != "same" && how != "items") File.Delete(P("user/save_slots/seeds/A/rando_stamp.txt"));   // (so that each rule alone decides)
            if (how == "items") Put("mods/rando-seed/checks.txt", File.ReadAllText(P("mods/rando-seed/checks.txt")).Replace("|Bow", "|Nut"));
            if (how == "empty file") Put("user/save_slots/seeds/A/romfs/b.bin", "");
            bool want = how == "same" || how == "no stamp" || how == "empty file";
            if (SaveSlots.SeedRepair(dir, "A") != want) bad.Add("it says " + !want);
            if ((Body("user/save_slots/seeds/A") == "FIVE") != want) bad.Add("its files are " + Body("user/save_slots/seeds/A"));
            if (File.ReadAllText(P("user/save_slots/seeds/A.txt")) != text) bad.Add("its settings changed");
            Say("repaired or not: " + how, bad);
        }
        Console.WriteLine(ran + " ran, " + wrong + " wrong: " + (wrong == 0 ? "ALL RIGHT" : "NOT ALL RIGHT"));
        return wrong == 0 ? 0 : 1;
    }
}
