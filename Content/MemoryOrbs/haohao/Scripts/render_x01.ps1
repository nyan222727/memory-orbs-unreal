# Bake X01 teammate-style bottom subtitles (4 rows) and normalized text spans for typewriter reveal.
# Row 0: First line (before 1st Enter)
# Row 1: Second line (in void with glowing green door)
# Row 2: Third line (after reboot wake-up & look-around)
# Row 3: Minimal "[ Enter ]" key prompt shown when waiting for the 1st Enter
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Text.Encoding

$data = Get-Content "$PSScriptRoot/../../Data/memories.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$noteLines = ($data.orbs | Where-Object id -eq 'X01').note.Split([char]10)
if ($noteLines.Count -lt 2) { throw 'X01 needs at least two lines in memories.json' }

$rows = @(
    @{ text = $noteLines[0]; size = 64; bold = $false },
    @{ text = $noteLines[1]; size = 64; bold = $false },
    @{ text = '……還好，都還在。'; size = 64; bold = $false },
    @{ text = '[ Enter ]'; size = 44; bold = $false }
)

$w = 2048
$rowH = 256
$h = $rowH * $rows.Count # 1024
$bitmap = [Drawing.Bitmap]::new($w, $h)
$g = [Drawing.Graphics]::FromImage($bitmap)
$format = [Drawing.StringFormat]::new()
$spans = @()
try {
    $g.Clear([Drawing.Color]::Black)
    $g.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $format.Alignment = [Drawing.StringAlignment]::Center
    $format.LineAlignment = [Drawing.StringAlignment]::Center

    for ($i = 0; $i -lt $rows.Count; $i++) {
        $style = if ($rows[$i].bold) { [Drawing.FontStyle]::Bold } else { [Drawing.FontStyle]::Regular }
        $font = [Drawing.Font]::new('Microsoft JhengHei', [float]$rows[$i].size, $style, [Drawing.GraphicsUnit]::Pixel)
        try {
            $rect = [Drawing.RectangleF]::new(0, $rowH * $i, $w, $rowH)
            $g.DrawString($rows[$i].text, $font, [Drawing.Brushes]::White, $rect, $format)
            $measured = $g.MeasureString($rows[$i].text, $font, $w, $format)
            $left  = [Math]::Max(0.0, ($w - $measured.Width) * 0.5 - 16.0) / $w
            $right = [Math]::Min($w,  ($w + $measured.Width) * 0.5 + 16.0) / $w
            $spans += ,@([Math]::Round($left, 4), [Math]::Round($right, 4))
        } finally {
            $font.Dispose()
        }
    }
    $bitmap.Save("$PSScriptRoot/../Sources/X01.png", [Drawing.Imaging.ImageFormat]::Png)
    $json = ConvertTo-Json -InputObject $spans -Compress
    [IO.File]::WriteAllText("$PSScriptRoot/../Sources/X01_spans.json", $json, [Text.UTF8Encoding]::new($false))
    Write-Output "Generated X01.png ($w x $h) and X01_spans.json: $json"
} finally {
    $format.Dispose()
    $g.Dispose()
    $bitmap.Dispose()
}
