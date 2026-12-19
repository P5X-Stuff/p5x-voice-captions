using System;
using System.IO;
using System.Text.Json;
using System.Collections.Generic;
using P5XVoiceCaptions;

// Run at the repository root. Generate the same Lua data used by the plugin.
var directory = Path.Combine("tests", "obj", Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(directory);
var warnings = new List<string>();
var logs = new List<string>();
string Load() => CaptionCatalog.Load(directory, warnings.Add, logs.Add);
void Check(bool ok) { if (!ok) throw new Exception("Catalog test failed"); }

// Compare equal character counts with very different rendered widths.
var wide = new string('W', 24) + " " + new string('W', 25);
var narrow = wide.Replace('W', 'i');
Check(CaptionLayout.Format(wide[..49], 2) == wide[..49]);
Check(CaptionLayout.Format(wide, 2) == wide.Replace(' ', '\n'));
Check(CaptionLayout.Format(narrow, 2) == narrow);
Check(CaptionLayout.Format(wide, 1) == wide);
Check(CaptionLayout.Format(wide.Replace(" ", "\r\n"), 1) == wide);
Check(CaptionLayout.Format(wide.Replace(" ", "   "), 2) == wide.Replace(' ', '\n'));
Check(CaptionLayout.Format(new string('W', 60), 2) == new string('W', 60));
Check(CaptionLayout.Format("<b>" + wide + "</b>", 2) == "<b>" + wide + "</b>");
var sentence = "I have a feeling this is it. Let's give it everything we've got!";
Check(CaptionLayout.Format(sentence, 2) == sentence.Replace(". ", ".\n"));

var wind = "This power is proof of how much my heart has grown. I’m sure I’ve come this far thanks to you.";
Check(CaptionLayout.Format(wind, 2) == wind.Replace(". ", ".\n"));

int total = 0, wrapped = 0;
foreach (var path in Directory.GetFiles("src/Captions", "*.json"))
{
    using var file = JsonDocument.Parse(File.ReadAllText(path));
    foreach (var caption in file.RootElement.GetProperty("captions").EnumerateObject())
    {
        var plain = caption.Value.GetString()!;
        Check(!plain.Contains('\n') && !plain.Contains('\r'));
        Check(CaptionLayout.Format(plain, 1) == plain);
        var formatted = CaptionLayout.Format(plain, 2);
        var lines = formatted.Split('\n');
        Check(lines.Length <= 2 && formatted.Replace('\n', ' ') == plain);
        Check(lines.Length == 1 || (plain.Length >= 50 && !lines[0].EndsWith(' ') && !lines[1].StartsWith(' ')));
        if (lines.Length == 2) wrapped++;
        total++;
    }
}
Console.WriteLine($"Checked {total} captions, {wrapped} use two lines.");

Check(Load() == "" && warnings.Count == 0);
File.Copy("src/Captions/1021.json", Path.Combine(directory, "1021.json"));
var first = Load();
Check(first.Contains("[1021]") && !first.Contains("[9001]") && warnings.Count == 0);
var sharedKey = "VO_Sys_GrowUp_Mona_01";
var text = "Other \"title\" \\\n3 — 日本語\"}; error('unexpected code') --";
var second = new { character = "Fixture", thiefSn = 9001,
    captions = new Dictionary<string, string> { [sharedKey] = text, ["layout"] = sentence } };
File.WriteAllText(Path.Combine(directory, "9001.json"), JsonSerializer.Serialize(second));
File.WriteAllText(Path.Combine(directory, "999.json"), JsonSerializer.Serialize(second));
File.WriteAllText(Path.Combine(directory, "bad.json"), "{");
File.WriteAllText(Path.Combine(directory, "10.json"), "{\"thiefSn\":10,\"captions\":{\"a\":\"1\",\"a\":\"2\"}}");
File.WriteAllText(Path.Combine(directory, "11.json"), "{\"thiefSn\":11,\"captions\":{\"a\":false}}");
var singleLine = CaptionCatalog.Load(directory, _ => { }, _ => { }, 1);
Check(singleLine.Contains(sentence));
var data = Load();
Check(data.Contains(sentence.Replace(". ", ".\\010")));
Check(warnings.Count == 4 && logs.Count == 2 && logs[0] == "Characters: 1, captions: 36" && logs[1] == "Characters: 2, captions: 38" && data.Contains("[9001]") && !data.Contains("[10]"));
File.WriteAllText("tests/obj/catalog.lua", data + "return captionsById\n");
Console.WriteLine("Catalog tests passed. Run lua tests/gallery.lua next.");
foreach (var file in Directory.GetFiles(directory)) File.Delete(file);
Directory.Delete(directory);
