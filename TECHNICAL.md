# 技术说明

结论均来自对 GOG 版 `SUDEKI.exe`（sha256 见 `docs/input-manifest.json`）的静态分析与文件往返测试；标注“推断”的项目尚无游戏内证据。

## 语言选择

`SUDEKI.exe` 与 `localization/SUDEKI_en.dat` 相同。各语言 exe 只差文件偏移 0x28b777 处的 `mov eax, LangID`（VA 0x68c376）。LangID 映射为语言索引（en=0、fr=1、de=2、es=3、it=4，存于 [0x7c3000]）。VA 0x74b380 起是 7 项语言配置表（步长 0x4c）：`UIStringData{ENG,FRE,GER,SPA,ITA,JAP,RUS}.mao`、`Strings.N.dat`、`speech.N.sf`、`sound\<LANG>\`。N：1=英、2=日、3=德、4=法、5=西、6=意、7=俄。本工程替换英文槽。

## 资源搜索顺序

VA 0x42af30 依次挂载 `fonts\`、`data\fonts\`、`data\`、`gfx\`、`data\gfx\`、`SOLData.baf`、`Fonts.baf`，用手柄时再加 `controller\`、`controller.baf`。`Fonts.baf` 中的 `Strings.1.dat` 是比 `SOLData.baf` 更新的版本（含手柄提示），因此推断后挂载者优先。`controller.baf` 不含文字或字体条目。

## BAF 封包

- 数据块按 0x800 对齐，零填充。
- 索引：256 个桶依次排列，每桶 `u32 数量` + 记录 `(u32 偏移, u32 大小, u32 哈希)`；桶号为 `哈希 & 0xff`，桶内按哈希升序（引擎二分查找）。
- 文件尾 0x80c 处：`'baf' + u8 版本`、`u32 索引大小`、`u32 条目数`；索引紧挨在它之前。之后三个 u32（数据对齐末端、标志、未使用的值）和填充字节，读取器（VA 0x5bde70）不读它们。原打包器在索引前多留一个空块，工具照此生成，原版 `Fonts.baf`、`controller.baf` 可逐字节重建。
- 名字哈希（版本 2–4，VA 0x43a4a0）：对大写名字，`h = h*c`（奇数位）或 `h + c`（偶数位），mod 2³²。以 `#` 开头的名字直接是十六进制哈希。

## 文字资源

- `Strings.N.dat`：`u16 版本(3)`、`u16 组数`，组表 `(u16 组号, u16 数量, u32 偏移, u32 大小)`；组内为记录 `(u16 ID, u16 字符数, u32 偏移)` 加以 NUL 结尾的 UTF-16LE 字符串，偏移从记录表末尾算起。组 1 为教程/地名/杂项，37–45 为物品、任务、符文、进阶、怪物、技能、灵魂一击、地名、帮助提示。
- `UIStringData*.mao`：`u16 版本(1)`、`u16 数量`，每条 `u16 字符数` + UTF-16LE + `u16 0`。只在 `SOLData.baf` 中，构建时把译文版加进 `Fonts.baf`。
- `speech.N.sf`：`'CSSF'`、`u16 版本(4)`、`u16 块数`、记录 `(u16 ID, u32 偏移, u32 大小)`，块连续存放。每块以 1–7 条带长度前缀的 UTF-16 文本开头（台词与对话选项），之后是与语言无关的二进制尾部（语音文件名、口型数据）。西/意版文本长度与英文不同而尾部完全相同，说明文本可以改长度。
- 标记：`<colour='rrggbb'>…</colour>`、`<img filename='…' width='…' height='…' shift_y='…'>`、`&amp;`、`ACTION1` 等按键占位符。译文须原样保留。

## 字体

两套字体 `VERDANA_16`、`VERDANA_18`（`<名>.PDO` + `<名>-0.TGA`）。PDO 结构见 `src/sudeki_loc/font.py`。要点：

- 字形页是显示尺寸的两倍，加载时 w、h 及度量减半；绘制取 `2*(w//2) × 2*(h//2)` 的矩形，所以中文字形宽高取偶数。
- 前进宽度（字形页尺度）为 `w + b + d`，`c` 恒为 `w + 2`（与 Verdana hmtx 对照 276/311 吻合）。
- 绘制函数 VA 0x5f7530 跳过页号非 0 的字形，所以全部字形放进一张页：工具改用 2048×2048。
- 原字形只有四种像素：透明、描边 32、过渡 194、填充 234，alpha 只有 0/255。中文字形按同样风格生成（1px 深色描边、二值 alpha）。
- 原版 `VERDANA_18` 缺少 `?`（U+003F），属原版问题。

## 换行

排版只在 U+0020 处断行（VA 0x520e27 一带）。中文字体中把 U+0020 设为零宽，构建时在可断开的中文字符间插入 U+0020，译者写的可见空格改为 U+00A0（见 `src/sudeki_loc/wrap.py`，含避头尾规则）。副作用：仍是英文的文字会失去可见空格，全量翻译后只剩程序生成的文字受影响，需在游戏中排查。

## SudekiFix 菜单文本

SudekiFix 0.3.0 的设置页和按键页从模组文件夹的 `sudekifix_lang.ini` 读取译文（UTF-16 LE，带 BOM，`[Menu]` 段，`编号=译文`，每条最多 255 个字符）。译文在 `locales/zh-CN/sudekifix-menu.json`，构建时按游戏文本的规则插入断行空格，用字并入字库。编号以 Sudeki-Fix 仓库的 `src/menu_text.hpp` 为准。
