using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using System.Text.Json;

namespace P5XVoiceCaptions;

internal static class CaptionCatalog
{
    // Each file is independent: a malformed translation must not disable other characters.
    internal static string Load(string directory, Action<string> warn, Action<string> log, int maxLines = 2)
    {
        if (!Directory.Exists(directory))
        {
            warn($"Missing caption directory: {directory}");
            return "";
        }

        var source = new StringBuilder();
        int characters = 0, captionsLoaded = 0;
        foreach (var path in Directory.GetFiles(directory, "*.json"))
        {
            try
            {
                var id = Path.GetFileNameWithoutExtension(path);
                using var document = JsonDocument.Parse(File.ReadAllText(path, Encoding.UTF8));
                var root = document.RootElement;
                if (!root.TryGetProperty("thiefSn", out var number) || !number.TryGetInt32(out int sn)
                    || sn <= 0 || sn.ToString(CultureInfo.InvariantCulture) != id)
                    throw new InvalidDataException("thiefSn must be a positive integer matching the filename.");
                if (!root.TryGetProperty("captions", out var captions))
                    throw new InvalidDataException("Missing captions object.");

                var keys = new HashSet<string>(StringComparer.Ordinal);
                var table = new StringBuilder();
                foreach (var entry in captions.EnumerateObject())
                {
                    var text = entry.Value.GetString();
                    if (string.IsNullOrWhiteSpace(entry.Name) || !keys.Add(entry.Name)
                        || string.IsNullOrWhiteSpace(text) || text.Contains('\0'))
                        throw new InvalidDataException("Expected unique sound keys and nonempty caption strings.");
                    table.Append('[').Append(Quote(entry.Name)).Append("]=").Append(Quote(CaptionLayout.Format(text, maxLines))).AppendLine(",");
                }
                if (keys.Count == 0) throw new InvalidDataException("No captions found.");
                source.Append('[').Append(id).AppendLine("]={").Append(table).AppendLine("},");
                characters++;
                captionsLoaded += keys.Count;
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException
                or InvalidOperationException or InvalidDataException)
            {
                warn($"Skipping {Path.GetFileName(path)}: {ex.Message}");
            }
        }

        if (characters == 0) return "";
        log($"Characters: {characters}, captions: {captionsLoaded}");
        return "local captionsById = {\n" + source + "}\n";
    }

    // Only literal data crosses into Lua. Fixed-width escapes also preserve UTF-8,
    // newlines and digits immediately following an escaped byte.
    private static string Quote(string value)
    {
        var result = new StringBuilder("\"");
        foreach (byte b in Encoding.UTF8.GetBytes(value))
        {
            if (b >= 32 && b <= 126 && b != '"' && b != '\\')
                result.Append((char)b);
            else
                result.Append('\\').Append(b.ToString("D3", CultureInfo.InvariantCulture));
        }
        return result.Append('"').ToString();
    }
}
