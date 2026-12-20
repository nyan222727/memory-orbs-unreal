# Bake the two lines onto separate halves of the X01 subtitle mask.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$data = Get-Content "$PSScriptRoot/../../Data/memories.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$lines = ($data.orbs | Where-Object id -eq 'X01').note.Split([char]10)
if ($lines.Count -ne 2) { throw 'X01 needs two lines' }
$bitmap = [Drawing.Bitmap]::new(2048,512)
$g = [Drawing.Graphics]::FromImage($bitmap)
$font = [Drawing.Font]::new('Microsoft JhengHei',132,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel)
$format = [Drawing.StringFormat]::new()
try {
    $g.Clear([Drawing.Color]::Black)
    $g.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $format.Alignment = $format.LineAlignment = [Drawing.StringAlignment]::Center
    for ($i=0; $i -lt 2; $i++) {
        $rect = [Drawing.RectangleF]::new(0,256*$i,2048,256)
        $g.DrawString($lines[$i],$font,[Drawing.Brushes]::White,$rect,$format)
    }
    $bitmap.Save("$PSScriptRoot/../Sources/X01.png",[Drawing.Imaging.ImageFormat]::Png)
} finally {
    $format.Dispose()
    $font.Dispose()
    $g.Dispose()
    $bitmap.Dispose()
}
