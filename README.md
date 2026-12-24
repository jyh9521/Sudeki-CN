# Sudeki 简体中文本地化

适用于 GOG 版《Sudeki》（英文安装）。汉化以 [SudekiFix](https://github.com/jyh9521/Sudeki-Fix) 模组的形式加载：文件放在 `SudekiFix\mods\zh-CN\`，不改动游戏原文件。

标题菜单、设置、游戏内菜单、物品、任务、地图、教程、怪物图鉴、制作名单和全部对话字幕都已有中文初稿，带字的图片也已重画，SudekiFix 的设置页和按键页也有中文。过场动画没有字幕。译名见 [名词表](locales/zh-CN/GLOSSARY.md)，收录范围见 [覆盖清单](docs/COVERAGE.md)，测试情况见 [模组 023](docs/MOD_023.md)，其他限制见 [已知问题](docs/KNOWN_ISSUES.md)。

## 环境

- Python 3.12+，`pip install -r requirements.txt`
- 霞鹜文楷等宽 GB 屏幕阅读版（OFL）放在 `build/dependencies/LXGWWenKaiMonoGBScreen.ttf`，许可证放在同一文件夹的 `LXGWWenKai_OFL.txt`，校验值见 `locales/zh-CN/font.json`
- 原版游戏文件，身份见 `docs/input-manifest.json`。构建只读取哈希一致的文件；游戏目录里的文件被改过时，会改用 `_sudeki_cn_backup` 中的原件。

## 常用命令

```powershell
$game = "C:\Program Files\GOG Galaxy\Games\Sudeki"
python tools/sudeki.py extract --game $game    # 生成翻译目录（含英文原文，不入库）
foreach ($n in "ui", "table", "layouts", "credits", "exe", "strings", "speech") { python tools/sudeki.py import locales/zh-CN/seeds/$n.json }
python tools/check_terms.py                      # 用名词表核对译文，并检查破折号
python tools/check_subtitles.py "$game\SudekiFix\subtitles"  # 核对字幕编号与时间
./tools/build-plugin.ps1                        # 需要 MSVC x86 生成工具
python tools/sudeki.py build --game $game --preview --zip Sudeki-CN-mod-023
python tests/check_package.py                  # 构建结果对照目录
python tools/sudeki.py export                   # 改完目录后写回 seeds
python -m unittest discover -s tests            # 格式测试；设 SUDEKI_GAME 可跑原版往返
```

## 安装

1. 先安装 SudekiFix 0.10.1 或更新版本（把它的 `dinput8.dll` 和 `SudekiFix` 文件夹放进游戏目录）。
2. 把本包的 `SudekiFix\mods\zh-CN` 文件夹放进游戏目录下的 `SudekiFix\mods\`。
3. 卸载时删除 `SudekiFix\mods\zh-CN` 即可。

## 版本库边界

仓库只收录工具、文档和译文。完整翻译目录含英文原文，由 `extract` 在本地生成；构建出的 `Fonts.baf`、`speech.1.sf` 是原版文件的修改副本，只用于本地测试，不公开发布。

## 许可

代码与文档使用 [MIT](LICENSE)，原创译文使用 [CC BY-SA 4.0](LICENSE-translations.md)。游戏原文与资源归原权利人所有。
