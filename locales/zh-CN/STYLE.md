# Sudeki 中文风格

通用规则以汉化基准的 zh-CN STYLE 为准：故事文本、人物对话以外的文本里，一句话中间没有逗号和顿号时，句末不加句号。`speech` 目录的台词和对话选项按 `dialogue` 处理；UI、帮助提示、物品说明按 `other` 处理；`Strings.1.dat` 组 1 内容混杂：带说话人名字的字幕、日记、书页和过场动画里出现的文本按 `dialogue` 处理，句末一律加标点，其余按 `other` 处理，规则在 `tools/sudeki.py` 的 `string_role`，过场文本的编号在同一文件的 `CUTSCENE`。

## 名词表

专有名词和系统用语以 [glossary.json](glossary.json) 为准，分为人物、地点、怪物、物品、技能、连招、状态、系统用语和背景概念。`preferred` 是标准译名，`allow` 是动词用法或并非专名时允许的写法。改译名时先改名词表，再运行 `python tools/check_terms.py` 找出需要跟着改的译文，并用 `python tools/glossary_doc.py` 更新便于阅读的 [GLOSSARY.md](GLOSSARY.md)。

## 写法

- 保留全部标记和按键占位符（`ACTION1` 等），只翻译可见文字。
- 中文与英文、数字之间按需留一个普通空格，构建时转换为不断行空格。
- 手柄按键用图标标签，键盘键写文字：“默认键盘 Q 键或手柄”后接 `SUI_Button_Y_H`。扳机、十字键和 Back 用小图标 `SUI_Button_Black`（左扳机）、`SUI_Button_C_H`（右扳机）、`SUI_Button_A_Miss`（十字键）、`SUI_Context_Talk`（Back），不用原来的 64×64 大图。没有图标的摇杆和肩键写文字，颜色标签不包住图标。
- 引号用“”，省略号用……，破折号用——。
- 人物说的德语、荷兰语、法语短句保留原文（尤尔根、海顿教授等）。
- 世界名 Sudeki 音译为“苏德基”，与哈斯基利亚、阿克洛里亚一致。制作名单里的 Sudeki 指游戏本身，保留原文。
- `BOSS_*`、`MON_*`、`TEST_*` 等内部编号不译。
