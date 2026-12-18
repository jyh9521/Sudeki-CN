# Sudeki 中文风格

通用规则以汉化基准的 zh-CN STYLE 为准：故事文本、人物对话以外的文本里，一句话中间没有逗号和顿号时，句末不加句号。`speech` 目录的台词和对话选项按 `dialogue` 处理；UI、帮助提示、物品说明按 `other` 处理；`Strings.1.dat` 组 1 内容混杂：带说话人名字的字幕和日记、书页按 `dialogue` 处理，其余按 `other` 处理，规则在 `tools/sudeki.py` 的 `string_role`。

## 术语

| 英文 | 中文 |
|---|---|
| Tal / Ailish / Buki / Elco | 塔尔 / 艾丽什 / 布琪 / 艾尔科 |
| Kazel / Alexine / Nico / Cafu | 卡泽尔 / 亚历克辛 / 尼科 / 卡夫 |
| General Arlo / Queen Lusica / Lord Talos | 阿洛将军 / 露西卡女王 / 塔洛斯大人 |
| Tetsu / Heigou | 泰苏 / 赫古 |
| Kariston / Olivitess / Lebius / Mo the Great Cat | 卡里斯顿 / 奥丽薇泰丝 / 勒比乌斯 / 巨猫莫 |
| Nassaria / Krenn / Caprine / Geren | 纳萨莉亚 / 克伦 / 卡普林 / 杰伦 |
| Kamo / Jurgen / Hexam / Pitt | 卡莫 / 尤尔根 / 赫克萨姆 / 皮特 |
| Haskilia / Akloria(n) / Sudeki | 哈斯基利亚 / 阿克洛里亚（人） / 苏德基 |
| Illumina / Bright Empire | 伊鲁米娜 / 光明帝国 |
| New Brightwater / Brightwater | 新明水镇 / 明水 |
| Shadani-Mo / Shadani / Temple of Mo | 沙达尼莫 / 沙达尼 / 莫之神殿 |
| Transentia / Transentium | 特兰森提亚 / 特兰森矿 |
| Cyantine Citadel / Aklorian Stronghold | 赛安汀堡垒 / 阿克洛里亚要塞 |
| Crystal Reef / Devil's Belch Canyon | 水晶礁 / 恶魔嗝峡谷 |
| Realm of Shadows / Shadow Nexus / The Void | 暗影国度 / 暗影枢纽 / 虚空 |
| Age of Unity / Time of Separation | 统一纪元 / 分离之时 |
| Queen's courtroom | 议事厅 |
| Spirit Strike / SSP / Skill Strike | 灵魂一击 / SSP / 技能攻击 |
| Quick Shot / Quick Menu / Combo / Sweep | 快捷键 / 快捷菜单 / 连招 / 横扫攻击 |
| Dispel / Reveal | 驱散 / 显现 |
| Advancement / Enchantment / Rune | 进阶 / 附魔 / 符文 |
| Power / Essence | 魔力 / 灵力 |
| Florins | 弗罗林 |
| Ointment / Salve / Potion / Tincture / Elixir | 药膏 / 软膏 / 药水 / 酊剂 / 灵药 |
| Panacea / Luster / Nectar | 万灵药 / 光辉 / 甘露 |
| Omnium / Spirit Orb / Navigation Stone | 全能晶 / 灵魂宝珠 / 导航石 |
| Vessel of True Sight / Vessel of Souls | 真视之器 / 灵魂容器 |
| Light Spawn / Arconite / Wyrd / Scribe | 光之幼体 / 阿肯虫 / 宿命者 / 书记官 |
| Woluf / Glue Spider / Venom Gnat / Hydrogenate | 沃鲁夫 / 胶蛛 / 毒蚋 / 氢兽 |
| anthropomorph | 兽人 |

未列出的名称以 `seeds/strings.json` 的组 41（人物与怪物）和组 37（物品）为准。

## 写法

- 保留全部标记和按键占位符（`ACTION1` 等），只翻译可见文字。
- 中文与英文、数字之间按需留一个普通空格，构建时转换为不断行空格。
- 引号用“”，省略号用……，破折号用——。
- 人物说的德语、荷兰语、法语短句保留原文（尤尔根、海顿教授等）。
- `BOSS_*`、`MON_*`、`TEST_*` 等内部编号不译。
