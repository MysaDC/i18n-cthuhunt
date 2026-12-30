# Rasterize the keyboard/controller reference screens at the game's native size.
# Fonts are private to this build process.
param([string]$TitleImage)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$project = Split-Path -Parent $PSScriptRoot
$work = Join-Path (Split-Path -Parent $project) '.local'
$output = Join-Path $work 'render'
[void][IO.Directory]::CreateDirectory($output)
$fontSet = [Drawing.Text.PrivateFontCollection]::new()
$fontSet.AddFontFile((Join-Path $project 'art/fusion-pixel-12px-monospaced-zh_hans.ttf'))
$fonts = @{}
foreach ($size in 24, 36, 48, 60, 72) {
    $fonts[$size] = [Drawing.Font]::new($fontSet.Families[0], $size, [Drawing.FontStyle]::Regular, [Drawing.GraphicsUnit]::Pixel)
}
$format = [Drawing.StringFormat]::GenericTypographic.Clone()
$format.Alignment = [Drawing.StringAlignment]::Center
$format.LineAlignment = [Drawing.StringAlignment]::Center
$format.FormatFlags = [Drawing.StringFormatFlags]::NoWrap
$brushes = @{}
foreach ($pair in @{
    paper = 'FFF3E2'; shadow = '342337'; night = '140F1C'; row = '251C2D';
    pink = 'FF91B2'; red = 'FF5575'; gold = 'FFE465'; mint = '8DE9D7';
    dim = 'CEBBD6'; edge = '644660'; well = '09070E'; white = 'FFFFFF'
}.GetEnumerator()) {
    $brushes[$pair.Key] = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#' + $pair.Value))
}

function Block($x, $y, $w, $h, $ink) {
    $g.FillRectangle($brushes[$ink], [int]$x, [int]$y, [int]$w, [int]$h)
}
function Frame($x, $y, $w, $h, $ink, $inside = 'night', $line = 4) {
    foreach ($layer in 0, $line) {
        $c = if ($layer -eq 0) { $ink } else { $inside }
        Block ($x + 12 + $layer) ($y + $layer) ($w - 24 - 2*$layer) ($h - 2*$layer) $c
        Block ($x + 6 + $layer) ($y + 6 + $layer) ($w - 12 - 2*$layer) ($h - 12 - 2*$layer) $c
        Block ($x + $layer) ($y + 12 + $layer) ($w - 2*$layer) ($h - 24 - 2*$layer) $c
    }
}
function Label($x, $y, $s, $size = 36, $ink = 'paper') {
    $g.DrawString([string]$s, $fonts[$size], $brushes[$ink], [Drawing.PointF]::new($x, $y), $format)
}
function Heart($cx, $cy, $s, $ink) {
    $pattern = '01100110','11111111','11111111','11111111','01111110','00111100','00011000'
    for ($row = 0; $row -lt $pattern.Count; $row++) {
        for ($col = 0; $col -lt 8; $col++) {
            if ($pattern[$row][$col] -eq '1') {
                Block ($cx + ($col-4)*$s) ($cy + ($row-3.5)*$s) $s $s $ink
            }
        }
    }
}
function Arrow($cx, $cy, $ink = 'gold') {
    Block ($cx-30) ($cy-6) 48 12 $ink
    foreach ($i in 0..2) {
        Block ($cx+10*$i) ($cy-26+8*$i) 10 (52-16*$i) $ink
    }
}
function Meter($x, $y, $count, $ink) {
    for ($i = 0; $i -lt 20; $i++) {
        $color = if ($i -lt $count) { $ink } else { 'edge' }
        Block ($x+32*$i) $y 26 36 $color
    }
}
function Screen {
    $script:bitmap = [Drawing.Bitmap]::new(1120, 840, [Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $script:g = [Drawing.Graphics]::FromImage($bitmap)
    $g.TextRenderingHint = [Drawing.Text.TextRenderingHint]::SingleBitPerPixelGridFit
    $g.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::None
    Frame 12 110 1096 620 'edge' 'night' 4
}
function Export-UI($name) {
    $g.Dispose()
    $bitmap.Save((Join-Path $output "$name.png"), [Drawing.Imaging.ImageFormat]::Png)
    $rect = [Drawing.Rectangle]::new(0, 0, $bitmap.Width, $bitmap.Height)
    $data = $bitmap.LockBits($rect, [Drawing.Imaging.ImageLockMode]::ReadOnly, [Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $bytes = [byte[]]::new($data.Stride * $data.Height)
    [Runtime.InteropServices.Marshal]::Copy($data.Scan0, $bytes, 0, $bytes.Length)
    $bitmap.UnlockBits($data)
    [IO.File]::WriteAllBytes((Join-Path $output "$name.bgra"), $bytes)
    $bitmap.Dispose()
}

# Bindings are from the packaged IMC_Gameplay and IMC_UIControl maps.
Screen
Label 200 168 '动作' 36 'dim'
Label 546 168 '键盘 / 鼠标' 36 'gold'
Label 920 168 '手柄' 36 'mint'
Block 60 206 1000 4 'edge'
$actions = '移动','转动视角','缠绕','喷射','飞扑','跳跃','暂停菜单','玩法说明'
$keys = 'W A S D','移动鼠标','鼠标左键','鼠标右键','左 Ctrl','空格','Esc','Tab'
$pad = '左摇杆','右摇杆','LT','RT','LB','RB','SELECT','START'
for ($i = 0; $i -lt 8; $i++) {
    $y = 244 + 60 * $i
    if ($i % 2 -eq 0) { Block 52 ($y-27) 1016 54 'row' }
    Label 200 $y $actions[$i]
    Label 546 $y $keys[$i] 36 'gold'
    Label 920 $y $pad[$i] 36 'mint'
}
Export-UI 'T2D_HowToPlay_0'

Screen
foreach ($x in 300, 820) {
    Frame ($x-225) 166 450 248 'edge' 'row'
}
Block 259 204 28 74 'mint'
Block 309 204 28 74 'mint'
for ($i = 0; $i -lt 6; $i++) { Block (788+12*$i) (200+7*$i) 12 (84-14*$i) 'pink' }
Label 300 320 '停止行动' 36
Label 820 320 '移动或攻击' 36
Label 300 373 '时间静止' 36 'mint'
Label 820 373 '时间流动' 36 'pink'
Label 180 503 '能量' 48
Meter 308 483 15 'pink'
Label 316 592 '行动消耗能量' 36 'pink'
Label 804 592 '拾取内裤可恢复' 36 'mint'
Label 560 666 '能量降至 0% 时，游戏结束。' 36 'gold'
Export-UI 'T2D_HowToPlay_1'

Screen
Label 178 180 '经验值' 36
Meter 290 161 20 'mint'
Label 560 268 '升级！选择一项强化' 48 'gold'
$cards = '跳跃力','飞扑能力','移动速度'
for ($i = 0; $i -lt 3; $i++) {
    $x = 220 + $i*340
    $ink = if ($i -eq 1) { 'gold' } else { 'edge' }
    Frame ($x-148) 322 296 162 $ink 'row'
    Label $x 372 $cards[$i]
    Label $x 436 '+1' 48 'pink'
}
Label 305 548 'Q / E   切换选项' 36
Label 815 548 'R   刷新一次' 36
Label 305 614 '左键 / F   确认' 36 'gold'
Label 815 614 '右键 / 空格   跳过' 36 'gold'
Label 560 681 '手柄：X / Y 切换　 RB 刷新　 A 确认　 B 跳过' 24 'mint'
Export-UI 'T2D_HowToPlay_2'

Screen
foreach ($x in 138, 216, 294) {
    Heart $x 232 8 'red'
    Heart ($x+346) 232 8 'edge'
}
Arrow 390 232
Arrow 734 232
Frame 806 182 212 100 'red' 'row'
Label 912 232 'HUNTED' 48 'pink'
Label 216 338 '狩猎目标' 36
Label 562 338 '耗尽爱心' 36
Label 912 338 '已献祭' 36
Block 68 414 984 4 'edge'
Label 560 484 '爱心耗尽后，按 F 捕获目标' 36 'gold'
Label 560 548 '将 12 位女主角全部献给祭坛' 36
Label 560 608 '同时按 Z + X 解除封印' 36 'gold'
Label 560 678 '手柄：B 捕获　 同时按下左右摇杆解除封印' 24 'mint'
Export-UI 'T2D_HowToPlay_3'

Screen
Label 560 184 '暂停' 60 'paper'
Label 880 184 'Esc / SELECT' 24 'mint'
Label 560 268 '继续游戏' 36 'dim'
Label 560 342 '从头开始' 36 'dim'
Label 560 416 '返回标题画面' 36 'dim'
Label 560 490 '设置' 36 'dim'
Frame 156 547 808 102 'gold' 'row' 6
Arrow 225 598
Label 586 598 '将女主角送回初始位置' 48 'pink'
Label 560 687 '仅重置尚未标记为 HUNTED 的女主角。' 24 'mint'
Export-UI 'T2D_HowToPlay_4'

# The public wordmark uses only type and pixel ornaments, with no game artwork.
$bitmap = [Drawing.Bitmap]::new(258, 126, [Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [Drawing.Graphics]::FromImage($bitmap)
if ($TitleImage) {
    $title = [Drawing.Bitmap]::FromFile((Resolve-Path -LiteralPath $TitleImage).Path)
    $g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.PixelOffsetMode = [Drawing.Drawing2D.PixelOffsetMode]::Half
    $g.DrawImage($title, [Drawing.Rectangle]::new(0, 0, 258, 126))
    $title.Dispose()
} else {
    $g.TextRenderingHint = [Drawing.Text.TextRenderingHint]::SingleBitPerPixelGridFit
    $characters = '触手少女狩猎'
    for ($i = 0; $i -lt $characters.Length; $i++) {
        $x = 32 + $i*39
        $y = 50 + [Math]::Abs(2.5 - $i)*2
        $ink = if ($i -lt 2) { 'paper' } else { 'pink' }
        foreach ($dx in -2,0,2) {
            foreach ($dy in -2,0,2) {
                Label ($x+$dx+1) ($y+$dy+4) $characters[$i] 36 'edge'
                Label ($x+$dx) ($y+$dy) $characters[$i] 36 'night'
            }
        }
        Label $x $y $characters[$i] 36 $ink
    }
    Heart 129 18 2 'red'
    Block 85 17 26 2 'pink'
    Block 147 17 26 2 'pink'
    Frame 63 81 132 36 'edge' 'night' 2
    Label 129 98 '废校狂欢' 24 'gold'
    foreach ($x in 41, 217) {
        Block ($x-6) 97 14 2 'gold'
        Block $x 91 2 14 'gold'
    }
}
Export-UI 'T2D_TitleLogo'
foreach ($obj in @($fonts.Values) + @($brushes.Values) + @($format, $fontSet)) { $obj.Dispose() }
