# Sudeki 简体中文本地化

适用于 GOG 版《Sudeki》（英文安装）。汉化以 [SudekiFix](https://github.com/jyh9521/Sudeki-Fix) 模组的形式加载：文件放在 `SudekiFix\mods\zh-CN\`，不改动游戏原文件。

当前是验证阶段，只翻译了少量菜单、训练场对话、地名和帮助提示，用来确认中文字形、换行和资源替换在游戏里可行。

## 环境

- Python 3.12+，`pip install -r requirements.txt`
- 思源黑体 SC Regular（OFL）放在 `build/dependencies/SourceHanSansSC-Regular.otf`，校验值见 `locales/zh-CN/font.json`
- 原版游戏文件，身份见 `docs/input-manifest.json`。构建只读取哈希一致的文件；游戏目录里的文件被改过时，会改用 `_sudeki_cn_backup` 中的原件。

## 常用命令

```powershell
$game = "C:\Program Files\GOG Galaxy\Games\Sudeki"
python tools/sudeki.py extract --game $game    # 生成翻译目录（含英文原文，不入库）
python tools/sudeki.py import locales/zh-CN/seeds/poc-001.json
python tools/sudeki.py build --game $game --preview --zip Sudeki-CN-mod-002
python tests/check_package.py                  # 构建结果对照目录
python -m unittest discover -s tests            # 格式测试；设 SUDEKI_GAME 可跑原版往返
```

## 安装

1. 先安装 SudekiFix（把它的 `dinput8.dll` 和 `SudekiFix` 文件夹放进游戏目录）。
2. 把本包的 `SudekiFix\mods\zh-CN` 文件夹放进游戏目录下的 `SudekiFix\mods\`。
3. 卸载时删除 `SudekiFix\mods\zh-CN` 即可。

## 版本库边界

仓库只收录工具、文档和译文。完整翻译目录含英文原文，由 `extract` 在本地生成；构建出的 `Fonts.baf`、`speech.1.sf` 是原版文件的修改副本，只用于本地测试，不公开发布。

## 许可

代码与文档使用 [MIT](LICENSE)，原创译文使用 [CC BY-SA 4.0](LICENSE-translations.md)。游戏原文与资源归原权利人所有。
