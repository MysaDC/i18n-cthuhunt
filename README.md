# 触手少女狩猎 ～废校狂欢～ · 简中补丁

对应《触手ガールズハント～廃校でイグイグ～》Windows 1.0.0（CthuHunt，UE 5.6）。本作含成人内容，译稿涉及剧情剧透，仅供成年人查阅。

覆盖标题、启动提示、菜单、剧情与结局、道具和强化、回想、动态经验与能量提示，以及五页键鼠和手柄操作图。保留原声、署名和画面中的 `HUNTED` 印章。

## 从原版构建

需要 Windows、PowerShell 7、Python 3.11 和可用的 `kraken-decompressor==0.2.1`、`fonttools`、`blake3`。解包与构建可用不同的 Python 环境。字体随工程提供，无需安装到系统。

在仓库根目录打开无配置 PowerShell，将第一行改为含有 `CthuHunt` 和 `Engine` 的游戏目录：

```powershell
$game = 'D:\Games\CthuHunt-1.0.0'
python -X utf8 localization/tools/extract.py $game
pwsh -NoProfile -File localization/tools/render.ps1
python -X utf8 localization/tools/build.py $game
```

默认标题采用中文像素字排版。如有自己的透明标题图，可以在渲染命令末尾加 `-TitleImage .local/title.zh-CN.png`，目标尺寸为 258 × 126。

解包只读取原包。输出在 `.local/build/`，包括 `CthuHunt-Windows_1_P.pak`、同名的 `.utoc` 和 `.ucas`。请将三个文件一起复制到游戏的 `CthuHunt/Content/Paks/`，保留原包 `CthuHunt-Windows.*` 与 `global.*`。

## 启动与还原

从游戏根目录启动原来的 EXE。旧设置为英文时，选 **Setting → Language → 简体中文**。中文使用原日语选项；标题图、教程图与动态计数栏在补丁启用时保持中文。

退出游戏，将上述三个补丁文件一起移出 `Paks` 即可恢复原版，不用删除存档。详见[中文游戏说明](游戏说明（简体中文）.txt)。

## 校改

[译稿](localization/zh-CN) 中 `menu.json`、`gallery.json`、`story.json` 按日文语言表编号索引；`splash.json` 和 `hud.json` 对应启动提示与动态计数。保留 `{按键变量}` 和 `\r\n` 换行。计数栏的宽字符串需保持原表达式的总长度。五页操作示意图由 [render.ps1](localization/tools/render.ps1) 排版。

## 许可

汉化新增内容采用 [MITNC-1.0](LICENSE)。原作归 FairripLab 及相关权利人所有。字体为 [Fusion Pixel 12px 等宽简体版](https://github.com/TakWolf/fusion-pixel-font/releases/tag/2026.11.10)，适用 [SIL OFL 1.1 及所附声明](localization/licenses/FusionPixel)。仓库不提供游戏本体或原版资源包。
