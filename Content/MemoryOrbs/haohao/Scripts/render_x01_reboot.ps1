# Bake crisp Linux systemd boot log and Ly (i3) TUI login textures for X01 reboot.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$outDir = Join-Path $PSScriptRoot '..\Sources'

# 1. X01_BootLog.png (1920 x 2160, 48 lines x 45px)
$bootLines = @(
    @('OK',   'Started Hostname Service.'),
    @('OK',   'Finished User Runtime Directory /run/user/1000.'),
    @('INFO', 'Starting Local File Systems...'),
    @('OK',   'Mounted /dev/campus0 on /campus.'),
    @('INFO', 'Starting 3DGS Point Cloud Loader...'),
    @('OK',   'Mounted /campus/chuming-hall (3DGS).'),
    @('OK',   'Reached target Local File Systems.'),
    @('INFO', 'Starting Sky & Weather Daemon...'),
    @('OK',   'Started Ultra Dynamic Sky Service.'),
    @('OK',   'Started Weather Atmosphere Controller.'),
    @('INFO', 'Starting Ambient Audio Mixer...'),
    @('OK',   'Started Audio Device Pipeline.'),
    @('INFO', 'Starting Network Manager Script Dispatcher Service...'),
    @('OK',   'Started Network Manager Script Dispatcher Service.'),
    @('OK',   'Started Network Manager.'),
    @('OK',   'Reached target Network.'),
    @('INFO', 'Starting Memory Index Recovery...'),
    @('INFO', 'Scanning /var/lib/memory-orbs/index.json...'),
    @('OK',   'Verified 20 Memory Orb Descriptors.'),
    @('INFO', 'Starting Memory Receiver Daemon...'),
    @('OK',   'Started Memory Receiver Daemon.'),
    @('OK',   'Restored /campus/orbs/B08 (plane).'),
    @('OK',   'Restored /campus/orbs/Y16 (train).'),
    @('OK',   'Restored 20 Memory Orbs.'),
    @('INFO', 'Starting Permit User Sessions...'),
    @('OK',   'Finished Permit User Sessions.'),
    @('OK',   'Started Getty on tty1.'),
    @('OK',   'Reached target Login Prompts.'),
    @('OK',   'Started User Manager for UID 1000.'),
    @('OK',   'Reached target Graphical Interface.'),
    @('OK',   'Started TUI display manager.'),
    @('OK',   'Started Ly Display Manager (i3).')
)

$bootW = 1920
$lineH = 45
$totalSlots = 48
$bootH = $lineH * $totalSlots # 2160
$bootBmp = [Drawing.Bitmap]::new($bootW, $bootH)
$g = [Drawing.Graphics]::FromImage($bootBmp)
$font = [Drawing.Font]::new('Consolas', 26, [Drawing.FontStyle]::Bold, [Drawing.GraphicsUnit]::Pixel)
$white = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(255, 236, 236, 236))
$dim   = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(255, 198, 198, 198))
$green = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(255, 42, 226, 86))
$fmt   = [Drawing.StringFormat]::GenericTypographic
try {
    $g.Clear([Drawing.Color]::Black)
    $g.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    for ($i = 0; $i -lt $bootLines.Count; $i++) {
        $kind = $bootLines[$i][0]
        $msg  = $bootLines[$i][1]
        $y = 14 + $i * $lineH
        if ($kind -eq 'OK') {
            $g.DrawString('[',  $font, $white, 48,  $y, $fmt)
            $g.DrawString('OK', $font, $green, 86,  $y, $fmt)
            $g.DrawString(']',  $font, $white, 146, $y, $fmt)
            $g.DrawString($msg, $font, $white, 182, $y, $fmt)
        } else {
            $g.DrawString($msg, $font, $dim,   182, $y, $fmt)
        }
    }
    $bootBmp.Save((Join-Path $outDir 'X01_BootLog.png'), [Drawing.Imaging.ImageFormat]::Png)
} finally {
    $white.Dispose(); $dim.Dispose(); $green.Dispose()
    $font.Dispose(); $g.Dispose(); $bootBmp.Dispose()
}

# 2. X01_LyLogin.png (1920 x 1080, exact Ly 1.4.1 layout for i3)
# Password asterisks are placed at exact UV coordinates so the post-process shader
# can reveal 0..8 characters and draw a blinking '_' cursor right after them.
$w = 1920
$h = 1080
$lyBmp = [Drawing.Bitmap]::new($w, $h)
$g2 = [Drawing.Graphics]::FromImage($lyBmp)
$fTop  = [Drawing.Font]::new('Consolas', 23, [Drawing.FontStyle]::Bold, [Drawing.GraphicsUnit]::Pixel)
$fBox  = [Drawing.Font]::new('Consolas', 28, [Drawing.FontStyle]::Bold, [Drawing.GraphicsUnit]::Pixel)
$brW   = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(255, 240, 240, 240))
$penW  = [Drawing.Pen]::new([Drawing.Color]::FromArgb(255, 232, 232, 232), 2.5)
$fmtC  = [Drawing.StringFormat]::new()
$fmtC.Alignment = [Drawing.StringAlignment]::Center
try {
    $g2.Clear([Drawing.Color]::Black)
    $g2.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit

    # Top bar & bottom-left Ly version + subtle bottom-right Enter login hint
    $g2.DrawString('F1 shutdown  F2 reboot  F7 toggle password  F5 decrease brightness  F6 increase brightness', $fTop, $brW, 18, 12, $fmt)
    $g2.DrawString('Ly version 1.4.1', $fTop, $brW, 18, 1038, $fmt)
    $g2.DrawString('Press Enter to login', $fTop, $brW, 1620, 1038, $fmt)

    # Center white outline box (matching reference proportions)
    $bx = 590; $by = 290; $bw = 740; $bh = 470
    $g2.DrawRectangle($penW, $bx, $by, $bw, $bh)

    # Hostname centered near top of box
    $g2.DrawString('campus', $fBox, $brW, [Drawing.RectangleF]::new($bx, $by + 48, $bw, 44), $fmtC)

    # Rows inside box
    $leftX  = $bx + 44
    $arrLX  = $bx + 220
    $valX   = $bx + 260
    $arrRX  = $bx + $bw - 64

    # Row 1: blank selector line (as in Ly 1.4.1)
    $g2.DrawString('<', $fBox, $brW, $leftX, $by + 165, $fmt)
    $g2.DrawString('>', $fBox, $brW, $arrRX, $by + 165, $fmt)

    # Row 2: x11  < i3 >
    $g2.DrawString('x11', $fBox, $brW, $leftX, $by + 235, $fmt)
    $g2.DrawString('<',   $fBox, $brW, $arrLX, $by + 235, $fmt)
    $g2.DrawString('i3',  $fBox, $brW, $valX,  $by + 235, $fmt)
    $g2.DrawString('>',   $fBox, $brW, $arrRX, $by + 235, $fmt)

    # Row 3: login  < memory >
    $g2.DrawString('login',  $fBox, $brW, $leftX, $by + 305, $fmt)
    $g2.DrawString('<',      $fBox, $brW, $arrLX, $by + 305, $fmt)
    $g2.DrawString('memory', $fBox, $brW, $valX,  $by + 305, $fmt)
    $g2.DrawString('>',      $fBox, $brW, $arrRX, $by + 305, $fmt)

    # Row 4: password  ******** (exact fixed pitch 22px starting at x = 850, y = 665)
    $g2.DrawString('password', $fBox, $brW, $leftX, $by + 375, $fmt)
    for ($k = 0; $k -lt 8; $k++) {
        $g2.DrawString('*', $fBox, $brW, 850 + $k * 22, $by + 375, $fmt)
    }

    $lyBmp.Save((Join-Path $outDir 'X01_LyLogin.png'), [Drawing.Imaging.ImageFormat]::Png)
} finally {
    $fmtC.Dispose(); $penW.Dispose(); $brW.Dispose()
    $fTop.Dispose(); $fBox.Dispose(); $g2.Dispose(); $lyBmp.Dispose()
}

Write-Output 'Generated X01_BootLog.png and X01_LyLogin.png'
