# Windows PowerShell 5.1: retain the UTF-8 BOM for the Chinese literals below.
param(
    [switch]$LettersOnly,
    [string[]]$OnlyIds
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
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

if (-not ('DiaryPageV2' -as [type])) {
    Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.Globalization;
using System.Runtime.InteropServices;

public sealed class DiaryPageV2 : IDisposable {
    const int W = 1440, H = 1080;
    const int Left = 136, Right = 1386, TopRule = 195, Pitch = 93, Rows = 8;
    const char FadeStart = '\uE000';
    const char FadeEnd = '\uE001';
    readonly PrivateFontCollection fonts = new PrivateFontCollection();
    readonly FontFamily hand;
    readonly StringFormat format = StringFormat.GenericTypographic;
    readonly Bitmap page = new Bitmap(W, H, PixelFormat.Format24bppRgb);
    readonly Graphics g;
    readonly Color blueBlack = Color.FromArgb(39, 58, 102);

    public DiaryPageV2(string font) {
        fonts.AddFontFile(font);
        hand = fonts.Families[0];
        format.FormatFlags |= StringFormatFlags.MeasureTrailingSpaces | StringFormatFlags.NoWrap;
        g = Graphics.FromImage(page);
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = TextRenderingHint.AntiAlias;
        g.PageUnit = GraphicsUnit.Pixel;
    }

    public void Dispose() {
        g.Dispose(); page.Dispose(); format.Dispose(); hand.Dispose(); fonts.Dispose();
    }

    // Realistic restrained off-white loose-leaf notebook paper (no clipart, no heavy antique yellow).
    void Paper(Random rng, string id) {
        using (var wash = new LinearGradientBrush(new Rectangle(0, 0, W, H),
                 Color.FromArgb(247, 245, 240), Color.FromArgb(238, 235, 228), 78f))
            g.FillRectangle(wash, 0, 0, W, H);

        // Very soft physical sheet edge shading so it integrates naturally under real scene lighting.
        Color edgeTint = Color.FromArgb(118, 110, 98);
        for (int i = 0; i < 4; i++) {
            int span = i % 2 == 0 ? W : H;
            int depth = i == 3 ? 42 : 24;
            using (var shade = new LinearGradientBrush(new Point(0, 0), new Point(0, depth),
                   Color.FromArgb(20, edgeTint), Color.FromArgb(0, edgeTint)))
                g.FillRectangle(shade, 0, 0, span, depth);
            g.TranslateTransform(span, 0);
            g.RotateTransform(90);
        }
        g.ResetTransform();

        // Fine natural paper grain (low contrast).
        using (var dark = new Pen(Color.FromArgb(11, 95, 88, 76), 1.0f))
        using (var light = new Pen(Color.FromArgb(26, Color.White), 1.1f)) {
            for (int i = 0; i < 7200; i++) {
                int x = rng.Next(W), y = rng.Next(H);
                g.DrawLine(i % 2 == 0 ? dark : light, x, y, x + rng.Next(1, 7), y + rng.Next(-2, 3));
            }
        }

        // Subtle horizontal fold crease across the middle, as if tucked inside a book or pocket.
        int foldY = 544 + rng.Next(-6, 7);
        using (var foldShade = new LinearGradientBrush(new Point(0, foldY - 7), new Point(0, foldY + 1),
               Color.FromArgb(0, 90, 86, 78), Color.FromArgb(15, 90, 86, 78)))
            g.FillRectangle(foldShade, 0, foldY - 7, W, 8);
        using (var foldHi = new LinearGradientBrush(new Point(0, foldY), new Point(0, foldY + 9),
               Color.FromArgb(32, Color.White), Color.FromArgb(0, Color.White)))
            g.FillRectangle(foldHi, 0, foldY, W, 9);

        // Clean cool-slate horizontal rules aligned with M_DiaryLetter shader rows (TopRule=195, Pitch=93).
        using (var rule = new Pen(Color.FromArgb(54, 104, 124, 142), 1.6f)) {
            for (int i = 0; i <= Rows; i++) {
                int y = TopRule + Pitch * i;
                g.DrawLine(rule, 0, y, W, y);
            }
        }
        // Subtle loose-leaf left margin rule.
        using (var margin = new Pen(Color.FromArgb(72, 168, 94, 88), 1.6f)) {
            g.DrawLine(margin, 104, 0, 104, H);
            margin.Color = Color.FromArgb(36, 168, 94, 88);
            margin.Width = 1.0f;
            g.DrawLine(margin, 98, 0, 98, H);
        }

        // Minimal printed loose-leaf corner header (NO. / DATE), restrained like real stationery.
        using (var metaFont = new Font("Segoe UI", 17f, FontStyle.Regular, GraphicsUnit.Pixel))
        using (var metaBrush = new SolidBrush(Color.FromArgb(84, 102, 114, 126)))
        using (var metaPen = new Pen(Color.FromArgb(54, 104, 124, 142), 1.2f)) {
            g.DrawString("NO.  " + id.Substring(1), metaFont, metaBrush, 1148, 70);
            g.DrawLine(metaPen, 1148, 94, 1372, 94);
            g.DrawString("DATE       /       /", metaFont, metaBrush, 1148, 102);
            g.DrawLine(metaPen, 1148, 126, 1372, 126);
        }
    }

    static bool BreakAt(string text, int pos) {
        char a = text[pos - 1], b = text[pos];
        if ("「『（【《〈［〔“‘".IndexOf(a) >= 0 ||
            "。，、：；！？…」』）】》〉］〕”’.,!?;:%".IndexOf(b) >= 0) return false;
        return !(a < 128 && b < 128 && Char.IsLetterOrDigit(a) && Char.IsLetterOrDigit(b));
    }

    struct Line {
        public string Text;
        public int Indent;
        public bool[] Faded;
    }

    static void StripSentinels(string raw, out string clean, out bool[] faded) {
        var sb = new System.Text.StringBuilder(raw.Length);
        var flags = new List<bool>(raw.Length);
        bool inFade = false;
        for (int i = 0; i < raw.Length; i++) {
            char c = raw[i];
            if (c == FadeStart) { inFade = true; continue; }
            if (c == FadeEnd) { inFade = false; continue; }
            sb.Append(c);
            flags.Add(inFade);
        }
        clean = sb.ToString();
        faded = flags.ToArray();
    }

    List<Line> Wrap(string markedNote, int size) {
        var lines = new List<Line>();
        using (var font = new Font(hand, size, FontStyle.Regular, GraphicsUnit.Pixel)) {
            foreach (string rawP in markedNote.Split('\n')) {
                if (rawP.Length == 0) { lines.Add(new Line { Text = "", Indent = 0, Faded = new bool[0] }); continue; }
                string p;
                bool[] pFade;
                StripSentinels(rawP, out p, out pFade);
                int[] starts = StringInfo.ParseCombiningCharacters(p);
                int n = starts.Length;
                Array.Resize(ref starts, n + 1);
                starts[n] = p.Length;
                var advance = new float[n + 1];
                for (int i = 0; i < n; i++) {
                    string glyph = p.Substring(starts[i], starts[i + 1] - starts[i]);
                    advance[i + 1] = advance[i] + g.MeasureString(glyph, font, 10000, format).Width;
                }
                var cost = new double[n + 1];
                var next = new int[n];
                for (int i = n - 1; i >= 0; i--) {
                    cost[i] = Double.PositiveInfinity;
                    int width = Right - Left - (i == 0 ? size : 0);
                    for (int j = i + 1; j <= n; j++) {
                        int end = starts[j];
                        if (j < n && !BreakAt(p, end)) continue;
                        // Keep faded memory words intact on the same line when possible.
                        if (j < n && end > 0 && end < p.Length && pFade[end - 1] && pFade[end]) continue;
                        float used = advance[j] - advance[i];
                        if (used > width) break;
                        double slack = (width - used) / size;
                        double penalty = j == n ? (used < 5.5 * size ? 130 : 0) : slack * slack;
                        if (j < n && "。，、：；！？」』".IndexOf(p[end - 1]) < 0)
                            penalty += "和與但而或卻讓把還就".IndexOf(p[end]) >= 0 ? 100 : 235;
                        double score = 500 + penalty + cost[j];
                        if (score < cost[i]) { cost[i] = score; next[i] = j; }
                    }
                }
                if (next[0] == 0) return null;
                for (int i = 0; i < n; i = next[i]) {
                    int s = starts[i], len = starts[next[i]] - s;
                    var segFade = new bool[len];
                    Array.Copy(pFade, s, segFade, 0, len);
                    lines.Add(new Line {
                        Text = p.Substring(s, len),
                        Indent = i == 0 ? size : 0,
                        Faded = segFade
                    });
                }
            }
        }
        return lines;
    }

    static void BoxBlurPass(byte[] src, byte[] dst, int w, int h, int rx, int ry) {
        var tmp = new byte[src.Length];
        // Horizontal pass
        float invX = 1f / (2 * rx + 1);
        for (int y = 0; y < h; y++) {
            int row = y * w * 4;
            for (int x = 0; x < w; x++) {
                float sb = 0, sg = 0, sr = 0, sa = 0;
                for (int dx = -rx; dx <= rx; dx++) {
                    int sx = Math.Max(0, Math.Min(w - 1, x + dx));
                    int idx = row + sx * 4;
                    sb += src[idx]; sg += src[idx + 1]; sr += src[idx + 2]; sa += src[idx + 3];
                }
                int o = row + x * 4;
                tmp[o] = (byte)(sb * invX); tmp[o + 1] = (byte)(sg * invX);
                tmp[o + 2] = (byte)(sr * invX); tmp[o + 3] = (byte)(sa * invX);
            }
        }
        // Vertical pass
        float invY = 1f / (2 * ry + 1);
        for (int y = 0; y < h; y++) {
            for (int x = 0; x < w; x++) {
                float sb = 0, sg = 0, sr = 0, sa = 0;
                for (int dy = -ry; dy <= ry; dy++) {
                    int sy = Math.Max(0, Math.Min(h - 1, y + dy));
                    int idx = (sy * w + x) * 4;
                    sb += tmp[idx]; sg += tmp[idx + 1]; sr += tmp[idx + 2]; sa += tmp[idx + 3];
                }
                int o = (y * w + x) * 4;
                dst[o] = (byte)(sb * invY); dst[o + 1] = (byte)(sg * invY);
                dst[o + 2] = (byte)(sr * invY); dst[o + 3] = (byte)(sa * invY);
            }
        }
    }

    // Water-washed / faded ink: renders the real forgotten word and softly diffuses it into the paper.
    void DrawWaterWashedWord(string word, int size, float x, float baselineY, Color ink, Random rng) {
        int pad = 28;
        float estW;
        using (var f = new Font(hand, size, FontStyle.Regular, GraphicsUnit.Pixel))
            estW = g.MeasureString(word, f, 10000, format).Width;
        int bw = Math.Max(64, (int)Math.Ceiling(estW) + pad * 2);
        int bh = Math.Max(64, size + pad * 2);

        using (var bmp = new Bitmap(bw, bh, PixelFormat.Format32bppArgb)) {
            using (var bg = Graphics.FromImage(bmp)) {
                bg.SmoothingMode = SmoothingMode.AntiAlias;
                bg.Clear(Color.Transparent);
                // Soft watery halo pooling slightly around the washed-out word
                using (var gp = new GraphicsPath()) {
                    gp.AddEllipse(pad - 10, pad - 4, estW + 20, size + 10);
                    using (var pgb = new PathGradientBrush(gp)) {
                        pgb.CenterColor = Color.FromArgb(46, ink.R + 28, ink.G + 32, ink.B + 26);
                        pgb.SurroundColors = new Color[] { Color.FromArgb(0, ink.R + 28, ink.G + 32, ink.B + 26) };
                        bg.FillPath(pgb, gp);
                    }
                }
                // Render the actual characters softly so the diffused silhouette feels organic & authentic
                using (var path = new GraphicsPath())
                using (var brush = new SolidBrush(Color.FromArgb(205, ink)))
                using (var pen = new Pen(Color.FromArgb(205, ink), 3.6f)) {
                    pen.LineJoin = LineJoin.Round;
                    path.AddString(word, hand, 0, size, new PointF(pad, pad), format);
                    bg.FillPath(brush, path);
                    bg.DrawPath(pen, path);
                }
            }

            var rect = new Rectangle(0, 0, bw, bh);
            var bd = bmp.LockBits(rect, ImageLockMode.ReadWrite, PixelFormat.Format32bppArgb);
            int bytes = Math.Abs(bd.Stride) * bh;
            var bufA = new byte[bytes];
            var bufB = new byte[bytes];
            Marshal.Copy(bd.Scan0, bufA, 0, bytes);

            // 3 passes of separable blur -> smooth Gaussian ink diffusion in wet paper fibers
            BoxBlurPass(bufA, bufB, bw, bh, 7, 5);
            BoxBlurPass(bufB, bufA, bw, bh, 6, 4);
            BoxBlurPass(bufA, bufB, bw, bh, 4, 4);

            // Gently attenuate opacity and add subtle paper-fiber unevenness so the word is softly illegible
            float cx = bw * 0.5f, cy = bh * 0.5f;
            float invRx = 1f / Math.Max(1f, estW * 0.58f);
            float invRy = 1f / Math.Max(1f, size * 0.55f);
            int seed = rng.Next(1000);
            for (int py = 0; py < bh; py++) {
                for (int px = 0; px < bw; px++) {
                    int idx = (py * bw + px) * 4;
                    float a = bufB[idx + 3];
                    if (a < 1f) continue;
                    float nx = (px - cx) * invRx;
                    float ny = (py - cy) * invRy;
                    float wave = 0.82f + 0.18f * (float)Math.Sin((px + seed) * 0.09f) * (float)Math.Cos((py - seed) * 0.13f);
                    float edge = Math.Max(0.25f, 1.0f - 0.35f * (nx * nx + ny * ny));
                    float outA = Math.Min(138f, a * 0.78f * wave * edge);
                    // Slightly desaturate toward diluted watercolor indigo-gray
                    bufB[idx] = (byte)Math.Min(255, (int)(ink.B + 26));
                    bufB[idx + 1] = (byte)Math.Min(255, (int)(ink.G + 34));
                    bufB[idx + 2] = (byte)Math.Min(255, (int)(ink.R + 36));
                    bufB[idx + 3] = (byte)outA;
                }
            }
            Marshal.Copy(bufB, 0, bd.Scan0, bytes);
            bmp.UnlockBits(bd);

            g.DrawImageUnscaled(bmp, (int)Math.Round(x - pad), (int)Math.Round(baselineY - pad));
        }
    }

    RectangleF WriteLineOrganic(string text, bool[] faded, int size, Rectangle slot, Color baseInk, float weight, Random rng) {
        float cursorX = slot.X + 2f;
        float baseY = slot.Y + (slot.Height - size) / 2f;
        float minX = float.MaxValue, maxX = float.MinValue;
        float minY = slot.Y, maxY = slot.Y + slot.Height;

        using (var measureFont = new Font(hand, size, FontStyle.Regular, GraphicsUnit.Pixel)) {
            int i = 0;
            while (i < text.Length) {
                bool isFade = faded != null && i < faded.Length && faded[i];
                if (isFade) {
                    int start = i;
                    while (i < text.Length && faded[i]) i++;
                    string word = text.Substring(start, i - start);
                    float w = g.MeasureString(word, measureFont, 10000, format).Width;
                    DrawWaterWashedWord(word, size, cursorX, baseY, baseInk, rng);
                    if (cursorX < minX) minX = cursorX;
                    if (cursorX + w > maxX) maxX = cursorX + w;
                    cursorX += w;
                } else {
                    string ch = text.Substring(i, 1);
                    float adv = g.MeasureString(ch, measureFont, 10000, format).Width;
                    if (!Char.IsWhiteSpace(text[i])) {
                        int alpha = 216 + rng.Next(0, 32);
                        Color ink = Color.FromArgb(alpha, baseInk);
                        float dy = (float)(rng.NextDouble() * 2.6 - 1.3);
                        float wJitter = weight + (float)(rng.NextDouble() * 0.24 - 0.12);
                        using (var path = new GraphicsPath())
                        using (var brush = new SolidBrush(ink))
                        using (var pen = new Pen(ink, Math.Max(0.6f, wJitter))) {
                            pen.LineJoin = LineJoin.Round;
                            path.AddString(ch, hand, 0, size, new PointF(cursorX, baseY + dy), format);
                            var box = path.GetBounds(null, pen);
                            if (box.Width > 0 && box.Height > 0) {
                                // Keep inside slot vertically
                                float shiftY = 0f;
                                if (box.Bottom > slot.Bottom - 1) shiftY = (slot.Bottom - 1) - box.Bottom;
                                else if (box.Top < slot.Top + 1) shiftY = (slot.Top + 1) - box.Top;
                                if (Math.Abs(shiftY) > 0.01f) {
                                    using (var m = new Matrix()) { m.Translate(0, shiftY); path.Transform(m); }
                                    box = path.GetBounds(null, pen);
                                }
                                g.FillPath(brush, path);
                                g.DrawPath(pen, path);
                                if (box.Left < minX) minX = box.Left;
                                if (box.Right > maxX) maxX = box.Right;
                            }
                        }
                    }
                    cursorX += adv;
                    i++;
                }
            }
        }
        if (minX > maxX) return new RectangleF(slot.X, slot.Y, 1, slot.Height);
        return new RectangleF(minX, minY, Math.Max(1f, maxX - minX), maxY - minY);
    }

    public void KeyHint(string file) {
        using (var key = new Bitmap(128, 128, PixelFormat.Format24bppRgb))
        using (var surface = Graphics.FromImage(key))
        using (var font = new Font("Segoe UI", 86, FontStyle.Bold, GraphicsUnit.Pixel))
        using (var edge = new Pen(Color.FromArgb(242, 229, 201), 4))
        using (var text = new SolidBrush(edge.Color))
        using (var center = new StringFormat()) {
            surface.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
            surface.Clear(Color.FromArgb(39, 44, 54));
            surface.DrawRectangle(edge, 6, 6, 116, 116);
            center.Alignment = center.LineAlignment = StringAlignment.Center;
            surface.DrawString("E", font, text, new PointF(64, 62), center);
            key.Save(file, ImageFormat.Png);
        }
    }

    readonly List<float[]> spans = new List<float[]>();
    void Span(int row, RectangleF box) {
        spans.Add(new float[] { row + Math.Max(0f, box.Left / W), row + Math.Min(1f, box.Right / W) });
    }

    public List<float[]> Save(string id, string title, string markedNote, string file) {
        spans.Clear();
        if (String.IsNullOrWhiteSpace(title) || String.IsNullOrWhiteSpace(markedNote))
            throw new Exception("Missing title or note for " + id);
        markedNote = markedNote.Replace("\r\n", "\n").Replace('\r', '\n');
        int size = 58;
        List<Line> lines;
        for (;; size -= 2) {
            lines = Wrap(markedNote, size);
            if (lines != null && lines.Count <= Rows) break;
            if (size <= 44) throw new Exception("Note too long for " + id);
        }
        var rng = new Random(Int32.Parse(id.Substring(1)) * 31 + id[0]);
        Paper(rng, id);
        page.Save(System.IO.Path.ChangeExtension(file, "paper.png"), ImageFormat.Png);

        var heading = WriteLineOrganic(title, null, 66, new Rectangle(Left, 58, 960, 108), blueBlack, 1.35f, rng);
        Span(0, heading);

        int paragraphs = markedNote.Split('\n').Length;
        bool space = lines.Count + paragraphs - 1 <= Rows && !markedNote.Contains("\n\n");
        int row = 0;
        foreach (Line line in lines) {
            if (row > 0 && space && line.Indent > 0) row++;
            int x = Left + line.Indent;
            int y = TopRule + Pitch * row + 8;
            if (!String.IsNullOrWhiteSpace(line.Text)) {
                var box = WriteLineOrganic(line.Text, line.Faded, size, new Rectangle(x, y, Right - x + 6, Pitch - 16), blueBlack, 1.45f, rng);
                Span(row + 1, box);
            }
            row++;
        }
        if (row > Rows) throw new Exception("Overflow for " + id);
        // Paper stays 100% pure handwritten loose-leaf sheet: no "E 收起" UI printed on the paper.
        page.Save(file, ImageFormat.Png);
        Console.WriteLine("{0}: {1} lines, {2}px", id, lines.Count, size);
        return spans;
    }
}
'@
}

# Only the displayed page loses words (softly water-washed into the paper). Imported memory data stays complete.
$gaps = @{
    Y01 = 'Discord'; P02 = '小提琴'; B03 = '貓'; Y04 = '八月'
    Y05 = '機械'; Y06 = '鏡子'; Y07 = '雕塑'; B08 = @('早稻田', '電氣通信')
    Y09 = '八個'; Y10 = '三則'; B11 = '合照'; Y12 = '飯糰'
    Y13 = '冰箱'; Y14 = '白牆'; Y15 = '一個人'; Y16 = @('多良', '火車')
    B17 = '和弦'; Y18 = '黏土'; P19 = '小眼睛'; B20 = '交換學生'
}

[void][IO.Directory]::CreateDirectory($output)
$pen = [DiaryPageV2]::new($penFont)
$spansPath = Join-Path $output 'ink_spans.json'
$layout = [ordered]@{}
if (Test-Path $spansPath) {
    $existing = Get-Content -LiteralPath $spansPath -Raw -Encoding Ascii | ConvertFrom-Json
    foreach ($prop in $existing.PSObject.Properties) { $layout[$prop.Name] = $prop.Value }
}
try {
    if (!$LettersOnly -and !$OnlyIds) { $pen.KeyHint((Join-Path $output 'Key_E.png')) }
    foreach ($memory in $memories) {
        if ($OnlyIds -and ($OnlyIds -notcontains $memory.id)) { continue }
        if ($LettersOnly -and ($memory.id -notin 'B08','Y16')) { continue }
        $text = $memory.note
        foreach ($word in $gaps[$memory.id]) {
            if (!$text.Contains($word)) { throw "Missing clue in $($memory.id): $word" }
            $text = $text.Replace($word, ([char]0xE000) + $word + ([char]0xE001))
        }
        $spans = $pen.Save($memory.id, $memory.name, $text, (Join-Path $output "$($memory.id).png"))
        $layout[$memory.id] = $spans.ToArray()
    }
    $layout | ConvertTo-Json -Depth 4 -Compress | Set-Content $spansPath -Encoding Ascii
} finally {
    $pen.Dispose()
}
