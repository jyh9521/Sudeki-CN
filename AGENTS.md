# Sudeki-CN 维护入口

本仓库是《Sudeki》（GOG 英文版）的简体中文本地化工程，遵循个人汉化基准（game-localization skill）。开始工作前先读 [README](README.md)、[技术说明](TECHNICAL.md) 与 [中文风格](locales/zh-CN/STYLE.md)。

## 按任务查阅

| 任务 | 文档 |
|---|---|
| 格式 / 封包 / 字体 | [技术说明](TECHNICAL.md) |
| 翻译 / 回填 | [中文风格](locales/zh-CN/STYLE.md)、[名词表](locales/zh-CN/glossary.json)、`locales/zh-CN/catalogs/*.json`（基准数据合同 v1） |
| 构建 / 安装 | [README](README.md)、`tools/sudeki.py`、`mod/mod.ini` |
| 验证记录 | [PoC 001](docs/POC_001.md)、[模组 002](docs/MOD_002.md)、[模组 003](docs/MOD_003.md)、[模组 004](docs/MOD_004.md)、[模组 005](docs/MOD_005.md)、[模组 006](docs/MOD_006.md)、[模组 007](docs/MOD_007.md)、[模组 008](docs/MOD_008.md)、[模组 009](docs/MOD_009.md)、[模组 010](docs/MOD_010.md)、[模组 011](docs/MOD_011.md)、[模组 012](docs/MOD_012.md)、[模组 013](docs/MOD_013.md)、[模组 014](docs/MOD_014.md)、[模组 015](docs/MOD_015.md)、[模组 016](docs/MOD_016.md)、[模组 017](docs/MOD_017.md)、[模组 018](docs/MOD_018.md)、[模组 019](docs/MOD_019.md)、[模组 020](docs/MOD_020.md)、[模组 021](docs/MOD_021.md)、[模组 022](docs/MOD_022.md)、[模组 023](docs/MOD_023.md) |
| 范围与遗留问题 | [覆盖清单](docs/COVERAGE.md)、[已知问题](docs/KNOWN_ISSUES.md) |
| 图片文字 | `locales/zh-CN/images.json`、`src/sudeki_loc/art.py`、`src/sudeki_loc/sqx.py` |

## 当前约束

- 原版游戏只读；构建只写 `build/` 与 `dist/`。自动化不启动游戏，游戏内验收由人工完成。
- 社区没有现代化补丁（2026-12 调研）。现代化补丁是独立工程 [Sudeki-Fix](https://github.com/jyh9521/Sudeki-Fix)，汉化作为它的 `mods\zh-CN` 模组发布，不覆盖游戏原文件。
- 替换英文语言槽（语言索引 0）。日文槽缺少语音，不使用。
- 完整游戏、提取出的原始资源、含英文原文的完整目录（`locales/zh-CN/catalogs/`）与字体二进制不纳入版本控制；`docs/input-manifest.json` 记录输入身份，译文以 `locales/zh-CN/seeds/` 入库。
- 提交只用 jyh9521 身份；推送到 https://github.com/jyh9521/Sudeki-CN 。
- 离线检查通过不等于游戏内验收；每个候选包按对应 PoC 文档记录实际运行结果。
