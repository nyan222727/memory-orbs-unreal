# Windows PowerShell 5.1: retain the UTF-8 BOM for the Chinese literals below.
param([switch]$LettersOnly)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$fontFile = Join-Path $env:WINDIR 'Fonts\kaiu.ttf'
$penFont = Join-Path $PSScriptRoot '..\..\..\..\Saved\ChenYuluoyan-2.0-Thin.ttf'
if (!(Test-Path $penFont)) {
    [void][IO.Directory]::CreateDirectory((Split-Path $penFont))
    Invoke-WebRequest -UseBasicParsing 'https://github.com/Chenyu-otf/chenyuluoyan_thin/releases/download/v2.0/ChenYuluoyan-2.0-Thin.ttf' -OutFile $penFont
}
if ((Get-FileHash $penFont).Hash -ne '1289e42a6d1ec995d0cb23aee89efc69fc95749fbd54a610057a3e992dc453db') { throw 'Unexpected handwriting font' }
$source = Join-Path $PSScriptRoot '..\..\Data\memories.json'
$output = Join-Path $PSScriptRoot '..\Sources\Diary'
$data = Get-Content -LiteralPath $source -Raw -Encoding UTF8 | ConvertFrom-Json
$memories = @($data.orbs | Where-Object { $_.type -ne 'landmine' } | Select-Object -First 20)
if ($memories.Count -ne 20) { throw 'Expected 20 memories.' }

# GDI+ paths give the thin Kai strokes a little extra weight at game resolution.
if (-not ('DiaryPage' -as [type])) {
    Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.Globalization;

public sealed class DiaryPage : IDisposable {
    const int W = 1440, H = 1080;
    const int Left = 136, Right = 1386, TopRule = 195, Pitch = 93, Rows = 8;
    readonly PrivateFontCollection fonts = new PrivateFontCollection();
    readonly FontFamily kai;
    readonly StringFormat format = StringFormat.GenericTypographic;
    readonly Bitmap page = new Bitmap(W, H, PixelFormat.Format24bppRgb);
    readonly Graphics g;
    readonly Color ink = Color.FromArgb(39, 44, 54);
    readonly Color rust = Color.FromArgb(128, 61, 44);

    public DiaryPage(string font) {
        fonts.AddFontFile(font);
        kai = fonts.Families[0];
        format.FormatFlags |= StringFormatFlags.MeasureTrailingSpaces | StringFormatFlags.NoWrap;
        g = Graphics.FromImage(page);
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = TextRenderingHint.AntiAlias;
        g.PageUnit = GraphicsUnit.Pixel;
    }

    public void Dispose() {
        g.Dispose(); page.Dispose(); format.Dispose(); kai.Dispose(); fonts.Dispose();
    }

    // A wash darkens the cut edges. Sparse short fibres and foxing vary per sheet.
    void Paper(Random rng) {
        using (var wash = new LinearGradientBrush(new Rectangle(0, 0, W, H),
                 Color.FromArgb(252, 246, 220), Color.FromArgb(244, 230, 198), 74f))
            g.FillRectangle(wash, 0, 0, W, H);
        Color umber = Color.FromArgb(149, 86, 35);
        for (int i = 0; i < 4; i++) {
            int span = i % 2 == 0 ? W : H;
            int depth = i == 3 ? 97 : 52;
            using (var shade = new LinearGradientBrush(new Point(0, 0), new Point(0, depth),
                   Color.FromArgb(58, umber), Color.FromArgb(0, umber)))
                g.FillRectangle(shade, 0, 0, span, depth);
            using (var speck = new SolidBrush(Color.FromArgb(30, umber))) {
                for (int j = 0; j < 480; j++) {
                    double d = rng.NextDouble();
                    g.FillEllipse(speck, rng.Next(span), (float)(d*d*d*75), rng.Next(1, 7), rng.Next(1, 5));
                }
            }
            g.TranslateTransform(span, 0);
            g.RotateTransform(90);
        }
        g.ResetTransform();
        using (var dark = new Pen(Color.FromArgb(20, umber), 1.2f))
        using (var light = new Pen(Color.FromArgb(80, Color.White), 1.4f)) {
            for (int i = 0; i < 8500; i++) {
                int x = rng.Next(W), y = rng.Next(H);
                g.DrawLine(i % 2 == 0 ? dark : light, x, y, x + rng.Next(1, 9), y + rng.Next(-3, 4));
            }
        }
        using (var rule = new Pen(Color.FromArgb(76, 90, 126, 145), 2f)) {
            for (int i = 0; i <= Rows; i++) {
                int y = TopRule + Pitch * i;
                g.DrawLine(rule, 0, y, W, y);
            }
        }
        using (var margin = new Pen(Color.FromArgb(128, 183, 83, 68), 3f)) {
            g.DrawLine(margin, 108, 0, 108, H);
            margin.Width = 1;
            g.DrawLine(margin, 100, 0, 100, H);
        }
    }

    // A little pressed sprig, in the colour family of this memory.
    void Sprig(Color tint, Random rng) {
        using (var stem = new Pen(Color.FromArgb(156, 93, 72, 42), 2.6f))
        using (var paint = new SolidBrush(Color.FromArgb(125, tint)))
        using (var green = new SolidBrush(Color.FromArgb(117, 103, 129, 98))) {
            g.DrawBezier(stem, 1086, 158, 1178, 151, 1280, 90, 1342, 52);
            for (int i = 0; i < 8; i++) {
                float t = i / 8f;
                float x = 1116 + 231*t, y = 154 - 53*t - 56*t*t;
                GraphicsState old = g.Save();
                g.TranslateTransform(x, y);
                g.RotateTransform((i % 2 == 0 ? -73 : 14) + rng.Next(-7, 8));
                int len = rng.Next(55, 77);
                using (var leaf = new GraphicsPath()) {
                    leaf.AddBezier(0, 0, len/3, -20, len*2/3, -12, len, -3);
                    leaf.AddBezier(len, -3, len*2/3, 9, len/3, 25, 0, 0);
                    g.FillPath(i % 3 == 0 ? green : paint, leaf);
                    g.DrawBezier(stem, 0, 0, 12, 1, len/2, -1, len - 11, -3);
                }
                g.Restore(old);
            }
            g.DrawBezier(stem, 1165, 142, 1156, 126, 1118, 105, 1102, 79);
            g.DrawLine(stem, 1123, 103, 1090, 99);
            g.DrawLine(stem, 1131, 110, 1123, 78);
            using (var seed = new SolidBrush(Color.FromArgb(184, 176, 80, 46))) {
                g.FillEllipse(seed, 1093, 66, 14, 17);
                g.FillEllipse(seed, 1078, 92, 16, 13);
                g.FillEllipse(seed, 1115, 66, 14, 15);
            }
        }
    }

    // Keep Latin words intact. Opening marks travel with the next character;
    // closing marks and sentence punctuation stay with the previous character.
    static bool BreakAt(string text, int pos) {
        char a = text[pos - 1], b = text[pos];
        if (a == '　' && b == '　') return false;
        if ("「『（【《〈［〔“‘".IndexOf(a) >= 0 ||
            "。，、：；！？…」』）】》〉］〕”’.,!?;:%".IndexOf(b) >= 0) return false;
        return !(a < 128 && b < 128 && Char.IsLetterOrDigit(a) && Char.IsLetterOrDigit(b));
    }

    struct Line {
        public string Text;
        public int Indent;
    }

    List<Line> Wrap(string note, int size) {
        var lines = new List<Line>();
        using (var font = new Font(kai, size, FontStyle.Regular, GraphicsUnit.Pixel)) {
            foreach (string p in note.Split('\n')) {
                if (p.Length == 0) { lines.Add(new Line()); continue; }
                int[] starts = StringInfo.ParseCombiningCharacters(p);
                int n = starts.Length;
                Array.Resize(ref starts, n + 1);
                starts[n] = p.Length;
                // Kai has fixed advances (half-width for Latin). Measure each
                // text element once so candidate breaks need no substrings.
                var advance = new float[n + 1];
                for (int i = 0; i < n; i++) {
                    string glyph = p.Substring(starts[i], starts[i+1] - starts[i]);
                    advance[i+1] = advance[i] + g.MeasureString(glyph, font, 10000, format).Width;
                }
                // Prefer breaks at clause boundaries to breaking a word or
                // leaving a handful of characters alone on the next line.
                var cost = new double[n + 1];
                var next = new int[n];
                for (int i = n - 1; i >= 0; i--) {
                    cost[i] = Double.PositiveInfinity;
                    int width = Right - Left - (i == 0 ? size : 0);
                    for (int j = i + 1; j <= n; j++) {
                        int end = starts[j];
                        if (j < n && !BreakAt(p, end)) continue;
                        float used = advance[j] - advance[i];
                        if (used > width) break;
                        double slack = (width - used) / size;
                        double penalty = j == n ? (used < 6 * size ? 130 : 0) : slack * slack;
                        if (j < n && "。，、：；！？」』".IndexOf(p[end - 1]) < 0)
                            penalty += "和與但而或卻讓把還就".IndexOf(p[end]) >= 0 ? 100 : 235;
                        double score = 500 + penalty + cost[j];
                        if (score < cost[i]) { cost[i] = score; next[i] = j; }
                    }
                }
                if (next[0] == 0) return null;
                for (int i = 0; i < n; i = next[i]) {
                    lines.Add(new Line { Text = p.Substring(starts[i], starts[next[i]] - starts[i]),
                                         Indent = i == 0 ? size : 0 });
                }
            }
        }
        return lines;
    }

    // Position the ink bounds, not the font's padded line box. Reject any
    // overflow before saving; each slot is disjoint from every other slot.
    RectangleF Write(string text, int size, Rectangle slot, Color color, float weight) {
        using (var path = new GraphicsPath())
        using (var brush = new SolidBrush(color))
        using (var pen = new Pen(color, weight))
        using (var move = new Matrix()) {
            pen.LineJoin = LineJoin.Round;
            path.AddString(text, kai, 0, size, Point.Empty, format);
            var bounds = path.GetBounds(null, pen);
            move.Translate(slot.X + Math.Max(2, 1 - bounds.Left),
                           slot.Y + (slot.Height - size)/2f - Math.Max(0, bounds.Bottom - (slot.Height + size)/2f + 1));
            path.Transform(move);
            var box = path.GetBounds(null, pen);
            if (!((RectangleF)slot).Contains(box)) throw new Exception("Text outside slot: " + text);
            g.FillPath(brush, path);
            g.DrawPath(pen, path);
            return box;
        }
    }

    public void KeyHint(string file) {
        using (var key = new Bitmap(128, 128, PixelFormat.Format24bppRgb))
        using (var surface = Graphics.FromImage(key))
        using (var font = new Font("Segoe UI", 86, FontStyle.Bold, GraphicsUnit.Pixel))
        using (var edge = new Pen(Color.FromArgb(242, 229, 201), 4))
        using (var text = new SolidBrush(edge.Color))
        using (var center = new StringFormat()) {
            surface.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
            surface.Clear(ink);
            surface.DrawRectangle(edge, 6, 6, 116, 116);
            center.Alignment = center.LineAlignment = StringAlignment.Center;
            surface.DrawString("E", font, text, new PointF(64, 62), center);
            key.Save(file, ImageFormat.Png);
        }
    }

    // Store the actual ink spans in shader coordinates (row + horizontal UV).
    // Empty ruled lines and the blank tail of short sentences take no reading time.
    readonly List<float[]> spans = new List<float[]>();
    void Span(int row, RectangleF box) {
        spans.Add(new float[] { row + box.Left/W, row + box.Right/W });
    }

    public List<float[]> Save(string id, string title, string note, string file) {
        spans.Clear();
        if (String.IsNullOrWhiteSpace(title) || String.IsNullOrWhiteSpace(note))
            throw new Exception("Missing title or note for " + id);
        note = note.Replace("\r\n", "\n").Replace('\r', '\n');
        bool letter = id == "B08" || id == "Y16";
        Color textInk = letter ? Color.FromArgb(43, 63, 119) : ink;
        int size = letter ? 58 : 50;
        List<Line> lines;
        for (;; size -= 2) {
            lines = Wrap(note, size);
            if (lines != null && lines.Count <= Rows) break;
            if (size <= 44) throw new Exception("Note too long for " + id);
        }
        var rng = new Random(Int32.Parse(id.Substring(1)));
        Color tint = id[0] == 'B' ? Color.FromArgb(104, 151, 172) :
                     id[0] == 'P' ? Color.FromArgb(176, 123, 148) : Color.FromArgb(219, 156, 54);
        Paper(rng);
        Sprig(tint, rng);
        if (letter) page.Save(System.IO.Path.ChangeExtension(file, "paper.png"), ImageFormat.Png);
        int end = Left + title.Length * 76;
        if (!letter)
        using (var highlight = new Pen(Color.FromArgb(94, tint), 19)) {
            g.DrawBezier(highlight, Left - 2, 153, Left + 47, 144, end - 66, 155, end + 10, 145);
            highlight.Width = 4;
            g.DrawBezier(highlight, Left + 18, 169, Left + 92, 158, end - 40, 162, end - 10, 160);
        }
        var heading = Write(title, letter ? 66 : 76, new Rectangle(Left, 52, 887, 110), textInk, 1.3f);
        if (letter) Span(0, heading);
        int paragraphs = note.Split('\n').Length;
        bool space = lines.Count + paragraphs - 1 <= Rows && !note.Contains("\n\n");
        int row = 0;
        var printed = new System.Text.StringBuilder();
        using (var kaiFont = new Font(kai, size, GraphicsUnit.Pixel))
        foreach (Line line in lines) {
            if (row > 0 && space && line.Indent > 0) row++;
            int x = Left + line.Indent;
            int y = TopRule + Pitch * row + 8 + rng.Next(-2, 3);
            if (!String.IsNullOrWhiteSpace(line.Text)) {
                var box = Write(line.Text, size, new Rectangle(x, y, Right - x + 6, Pitch - 16), textInk, letter ? 1.5f : 0.94f);
                if (letter) Span(row+1, box);
            }
            if (letter) {
                for (int i = 0; i < line.Text.Length; i++) {
                    if (line.Text[i] != '　') continue;
                    int start = i;
                    while (i+1 < line.Text.Length && line.Text[i+1] == '　') i++;
                    float left = x + g.MeasureString(line.Text.Substring(0,start), kaiFont, PointF.Empty, format).Width;
                    float right = x + g.MeasureString(line.Text.Substring(0,i+1), kaiFont, PointF.Empty, format).Width;
                    using (var pen = new Pen(Color.FromArgb(155, textInk), 8)) {
                        pen.StartCap = pen.EndCap = LineCap.Round;
                        for (int j=0; j<9; j++)
                            g.DrawLine(pen,left+rng.Next(0,7),y+22+j*5,right-rng.Next(0,7),y+14+j*5+rng.Next(-2,3));
                    }
                }
            }
            printed.Append(line.Text);
            row++;
        }
        if (printed.ToString() != note.Replace("\n", "") || row > Rows)
            throw new Exception("Incomplete layout for " + id);
        var hint = Write("E　收起", 43, new Rectangle(1202, 963, 194, 74), rust, 1f);
        using (var pencil = new Pen(Color.FromArgb(165, rust), 2.5f))
            g.DrawBezier(pencil, hint.Left - 5, 1037, 1255, 1032, 1326, 1037, hint.Right + 4, 1032);
        page.Save(file, ImageFormat.Png);
        Console.WriteLine("{0}: {1} lines, {2}px", id, lines.Count, size);
        return spans;
    }
}
'@
}

# Only the displayed page loses words. The imported memory stays complete.
$gaps = @{
    Y01 = 'Discord'; P02 = '小提琴'; B03 = '貓'; Y04 = '八月'
    Y05 = '機械'; Y06 = '鏡子'; Y07 = '雕塑'; B08 = @('早稻田', '電氣通信')
    Y09 = '八個'; Y10 = '三則'; B11 = '合照'; Y12 = '飯糰'
    Y13 = '冰箱'; Y14 = '白牆'; Y15 = '一個人'; Y16 = @('多良', '火車')
    B17 = '和弦'; Y18 = '黏土'; P19 = '小眼睛'; B20 = '交換學生'
}

[void][IO.Directory]::CreateDirectory($output)
$renderer = [DiaryPage]::new($fontFile)
$pen = [DiaryPage]::new($penFont)
$layout = [ordered]@{}
try {
    if (!$LettersOnly) { $renderer.KeyHint((Join-Path $output 'Key_E.png')) }
    foreach ($memory in $memories) {
        $letter = $memory.id -in 'B08','Y16'
        if ($LettersOnly -and !$letter) { continue }
        $text = $memory.note
        foreach ($word in $gaps[$memory.id]) {
            if (!$text.Contains($word)) { throw "Missing clue in $($memory.id): $word" }
            $blank = if ($letter) { '　' * $word.Length } else { '＿＿' }
            $text = $text.Replace($word, $blank)
        }
        $writer = if ($letter) { $pen } else { $renderer }
        $spans = $writer.Save($memory.id, $memory.name, $text, (Join-Path $output "$($memory.id).png"))
        if ($letter) { $layout[$memory.id] = $spans.ToArray() }
    }
    $layout | ConvertTo-Json -Depth 4 -Compress | Set-Content (Join-Path $output 'ink_spans.json') -Encoding Ascii
} finally {
    $renderer.Dispose()
    $pen.Dispose()
}
