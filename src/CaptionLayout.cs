using System;

namespace P5XVoiceCaptions;

internal static class CaptionLayout
{
    // English gallery prefab, both title labels. TMP scales the whole block
    // to fit the width AND height. Measurements are in canvas units.
    private const double Width = 447.4855, Height = 50, MaxSize = 30;
    private const double PointSize = 27, FaceHeight = 31.5, LineHeight = 34;

    // Rounded horizontal advances at size 27 for printable ASCII, starting
    // at space. Optima nova LT Pro Black, EN_font_N_1_SDF_new.
    private static readonly double[] Advances =
    {
        11.22, 9.23, 11.28, 14.72, 15.02, 21.48, 20.11, 7.02, 8.64, 8.64, 11.94, 12.95, 7.02, 10.28, 7.02, 13.50,
        18.98, 12.16, 15.39, 14.84, 16.20, 15.02, 17.02, 15.13, 17.02, 17.02, 8.09, 8.09, 12.95, 12.95, 12.95, 11.88,
        27.00, 18.11, 17.17, 18.73, 21.73, 13.77, 13.34, 20.44, 21.19, 9.09, 9.13, 18.03, 13.42, 25.06, 19.63, 22.17,
        16.33, 22.17, 17.39, 14.58, 14.80, 19.88, 18.02, 27.41, 17.25, 16.77, 17.06, 8.64, 13.50, 8.64, 12.95, 13.50,
        8.98, 14.25, 16.88, 13.13, 16.83, 14.64, 8.75, 14.94, 16.66, 8.28, 8.28, 15.25, 8.20, 24.77, 16.66, 16.80,
        16.91, 16.80, 10.94, 11.36, 9.38, 16.63, 14.23, 21.41, 13.83, 14.09, 12.88, 8.64, 7.27, 8.64, 12.95
    };

    private static double Advance(char ch) => ch switch
    {
        >= ' ' and <= '~' => Advances[ch - ' '],
        '’' or '‘' => Advance('\''),
        '“' or '”' => Advance('"'),
        '…' => 3 * Advance('.'),
        '—' => PointSize,
        _ => PointSize * 0.55
    };

    private static double Fit(double width, int lines) =>
        Math.Min(MaxSize, PointSize * Math.Min(Width / width, Height / (FaceHeight + (lines - 1) * LineHeight)));

    internal static string Format(string text, int maxLines)
    {
        // Older installations can still have hard breaks in the JSON.
        text = text.ReplaceLineEndings(" ");
        if (maxLines < 2 || text.Length < 50 || text.Contains('<')) return text;

        double total = 0;
        foreach (var ch in text) total += Advance(ch);
        var single = Fit(total, 1);
        if (single >= Fit(total / 2, 2)) return text;

        // Prefer sentence boundaries when the cost is small. Among equally
        // readable layouts, choose the most balanced pair of line widths.
        double left = 0, bestScore = single, bestWidth = total;
        int split = -1, next = -1;
        for (int i = 0; i < text.Length;)
        {
            if (text[i] != ' ')
            {
                left += Advance(text[i++]);
                continue;
            }

            int end = i;
            while (i < text.Length && text[i] == ' ') i++;
            double right = total - left - (i - end) * Advance(' ');
            if (end > 0 && i < text.Length)
            {
                var width = Math.Max(left, right);
                var size = Fit(width, 2);
                var bonus = text[end - 1] switch
                {
                    '.' or ':' or '!' or '?' or '…' => 2.2,
                    ',' or ';' => 0.4,
                    _ => 0
                };
                var score = size + bonus;
                if (size > single && (score > bestScore || (score == bestScore && width < bestWidth)))
                {
                    split = end;
                    next = i;
                    bestScore = score;
                    bestWidth = width;
                }
            }
            left += (i - end) * Advance(' ');
        }
        return split < 0 ? text : text[..split] + "\n" + text[next..];
    }
}
