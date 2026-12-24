# DeskToDo

DeskToDo 把月历、待办和课表放在桌面上。面板位于壁纸上方、普通应用窗口下方，露出桌面时即可查看和操作。

## Windows 2.2.1 开发分支

当前源码已移植下列功能，尚未在 Windows 上运行、测试或打包。下方下载表仍指向已发布版本。升级前请退出应用并备份 `%APPDATA%\DeskCal\`。验证同步时请使用独立的测试 Gist。

- [Windows 用户指南](USER_GUIDE.md)介绍新版日程编辑、独立面板、课表资源和统计入口。
- [统计模型](docs/statistics.md)说明五档工作量、准备时间、复习抵扣和学期统计。
- [开发与打包指南](docs/windows.md)说明依赖与天气凭证配置。新版安装包默认不包含天气私钥。

## 下载安装

| 平台 | 已公开版本 | 下载安装包 | 使用指南 |
| --- | --- | --- | --- |
| macOS（Apple 芯片，macOS 13 或更新版本） | 2.2.1 | [下载 .dmg](https://github.com/ShawnXu01/DeskToDo/releases/download/v2.2.1-macos/DeskToDo-2.2.1-macOS-arm64.dmg) · [macOS 发布说明](https://github.com/ShawnXu01/DeskToDo/releases/tag/v2.2.1-macos) | [macOS 使用指南](https://github.com/ShawnXu01/DeskToDo/blob/codex/macos-port/docs/macos.md) |
| Windows（x64 兼容） | 1.8 | [下载 .exe](https://github.com/ShawnXu01/DeskToDo/releases/download/v1.8/DeskToDo-Setup-1.8.exe) · [Windows 发布说明](https://github.com/ShawnXu01/DeskToDo/releases/tag/v1.8) | [Windows 用户指南](https://github.com/ShawnXu01/DeskToDo/blob/master/USER_GUIDE.md) |

- **macOS**：打开 `.dmg`，把 `DeskToDo.app` 拖入「应用程序」，推出磁盘映像，再从「应用程序」启动。安装包内置运行环境。此版本尚未经过 Apple 公证，首次打开如果被拦截，请先核对下载来源，再按 [Apple 的说明](https://support.apple.com/zh-cn/102445) 处理。
- **Windows**：双击 `.exe`，按安装向导操作。可在向导中选择创建桌面快捷方式和开机自启动。

[查看所有历史版本](https://github.com/ShawnXu01/DeskToDo/releases)

## macOS 2.2.1 新功能

从菜单栏打开「设置面板 → 统计分析」。上方的环形图看整个学期，下方的指标和柱形图看选定时段。两个范围可以独立切换。

- **学期回顾**。在 Exams 中点击 Quiz、Midterm、Final 或 Other Exams，按日期查看全部场次。累计数包含今天，明天起的场次单列。切到「全部日程」可按日历类别查看明细。
- **安排工作量**。新建或编辑任务时保留「自动」，也可以从「很轻」到「很重」选一档。考试、项目和个人事务都能调整。按周、月或未来 14 天查看预估投入和容量，点击 52 周热力图中的日期回看当周。
- **日程编辑**。拖动日程到其他可见日期，单击小时或分钟整段修改，按 Enter 保存。修复跨午夜日期未刷新的问题。
- **桌面面板**。可隐藏整个面板、跨面板移动组件，双击进度条或倒计时直接编辑。修复组件排序时可能崩溃的问题。

[查看统计模型、标题识别规则与计算示例](https://github.com/ShawnXu01/DeskToDo/blob/codex/macos-port/docs/statistics.md) · [下载 macOS SHA-256 校验文件](https://github.com/ShawnXu01/DeskToDo/releases/download/v2.2.1-macos/DeskToDo-2.2.1-macOS-arm64.dmg.sha256)

## 已公开版本的功能

- **月历日程（macOS）**：点击日期旁的「＋」新建日程，支持全天或指定时段、地点、多行备注，以及单次或指定多日。单击日程查看详情，双击编辑，拖动六点手柄调整顺序或跨日移动。
- **日程类别（macOS）**：设置里提供九个可命名、启用或停用的固定色位。旧日程沿用原色，对应 Exams、School、Trip 和 General。
- **浏览和待办**：支持翻月或连续滚动浏览。无日期待办独立于月历，可单独勾选完成。
- **课表**：按学期管理课程，可设置课前提醒，并预览和导入 CSV。macOS 版还支持独立的 Section 字段、悬停详情和多个带名称的课程资料链接。课程资源与月历详情共用卡片样式。
- **桌面组件**：可按需启用课表、待办、时钟、天气、倒计时和进度条。macOS 可创建多个独立面板，例如右侧放月历、左侧放课表。
- **桌面布局**：解锁后可拖动和缩放。位置和尺寸按显示器组合保存。macOS 桌面面板留在主显示器的桌面空间，首次接入新的显示器组合时优先沿用主屏已有布局。「显示屏设置」可以一次保存所有面板。

在 **macOS 菜单栏** 单击 DeskToDo 图标展开菜单，再选择「打开设置面板」。**Windows 通知区域** 的 DeskToDo 图标也提供设置、锁定位置和退出等操作。

## 跨设备同步与本地数据

在两台设备的「设置 → 数据同步」配置有 Gist 权限的 GitHub Token。已有同步记录时，可填写同一个 Gist ID。保存后重启 DeskToDo，再点「立即同步」。Gist 同步覆盖日期任务和无日期待办。macOS 的日程类别和当天顺序存放在同一个 Gist 的独立文件中。工作量档位写在原任务文件中，统计图表由本机计算，无需另建 Gist。课表、学期、窗口布局和组件配置保存在各自设备上。

> **Windows 1.8 兼容性**。旧版写回任务时可能丢失工作量档位或周期日程的移动例外。两端混用前请备份，尽量在新版 macOS 上编辑这些记录。

| 平台 | 默认数据位置 |
| --- | --- |
| macOS | `~/Library/Application Support/DeskToDo/` |
| Windows | `%APPDATA%\DeskCal\` |

备份前先退出应用，再复制数据目录。换设备时可重新配置 Gist Token。

## Windows 移植待办与实机验收

Windows 当前公开版本为 **1.8**。以 macOS **2.2.1** 为参照。以下复选框记录实机验收进度，代码移植后仍留空。

### 先保证两端数据往返一致

- [ ] 日期任务和无日期待办保留 `workload_level`。分别测试旧记录缺字段、显式清空和 1–5 档，确认编辑其他字段后档位不变。
- [ ] 保留周期规则的 `added`、`excluded` 和完成日期。验证移动单次、移回原日、目标日冲突和跨端同步。
- [ ] 使用独立测试 Gist 验证 macOS → Windows → macOS 往返，保留时间、地点、备注及未识别字段。

### 日程编辑与统计

- [ ] 跨午夜和唤醒后刷新日期，支持跨天拖动、整段时间输入、Enter 保存及旧编辑窗口冲突提示。
- [ ] 支持自动及五档工作量，按模型示例核对准备分摊、复习抵扣、每日容量和无日期待办。
- [ ] 实现学期环形图及分类明细、周/月/14 天负载、52 周热力图，验证归档学期和跨年边界。
- [ ] 日程的具体时段、地点和多行备注，以及日期格的「＋」新建、单击详情和双击编辑。
- [ ] 九个预设日程类别、当天拖动排序，以及 Gist 类别和排序同步。

### 面板与组件

- [ ] 支持整面板显隐、组件排序和跨面板移动，重复拖放后检查数据和开关状态。
- [ ] 双击进度条、倒计时直接编辑，支持逐条删除和撤销。
- [ ] 课程资源与月历详情共用的弹窗样式。
- [ ] 多个独立的桌面面板，以及按显示器组合保存整组面板布局。
- [ ] 首次接入新的显示器组合时，优先沿用同一主屏的已有布局，并为没有位置记录的面板留出空间。
- [ ] 验证独立面板在外接屏切换时仍留在主显示器，并检查 Windows 窗口贴靠在布局锁定时是否会移动或缩放面板。
- [ ] 移植日程列表时，验证浅色和深色主题下的任务区透明度。

## 源码与构建

- **macOS**：[源码分支 `codex/macos-port`](https://github.com/ShawnXu01/DeskToDo/tree/codex/macos-port) · [构建指南](https://github.com/ShawnXu01/DeskToDo/blob/codex/macos-port/docs/macos.md#开发和构建)
- **Windows**：[源码分支 `master`](https://github.com/ShawnXu01/DeskToDo/tree/master) · [开发与打包指南](https://github.com/ShawnXu01/DeskToDo/blob/master/docs/windows.md) · [已知问题](https://github.com/ShawnXu01/DeskToDo/blob/master/docs/known-issues.md)

## 许可证

[MIT License](LICENSE)
