<div align="center">

<img src="assets/app.png" width="84" alt="海棠花标记">

# 小棠工作台

**一张属于你的数字书桌。**

给生活一点秩序，给日常一点温度。

Windows 10 / 11 x64　·　简体中文　·　v1.0.0-beta.1

免费使用 · 源码公开 · 非商业用途 · AI辅助开发

[项目主页](https://github.com/wqywqy688/xiaotang-workspace)　·　[下载 Windows 版](https://github.com/wqywqy688/xiaotang-workspace/releases)　·　[安装指南](#下载与安装)　·　[问题反馈](https://github.com/wqywqy688/xiaotang-workspace/issues)　·　[English](README_EN.md)

</div>

![模拟数据下的今日工作台](docs/screenshots/today.png)

清晨先看今天要去哪里，顺手记下还没有日期的事。等到有空，再把它们排进月历，或移到规划里。小棠把日程、任务、日常记录和桌面陪伴放在同一张原木书桌上。数据留在本机，离线也能使用。

## 下载与安装

1. 从 [GitHub Releases](https://github.com/wqywqy688/xiaotang-workspace/releases) 查找 [v1.0.0-beta.1 发行说明](RELEASE.md) 对应的预发布版本。请选择 `xiaotang-workspace-v1.0.0-beta.1-windows-x64.zip` 和配套的 `.sha256` 文件。仓库为私有时，只有获授权的账号可以访问。尚无附件时可从本地源码构建。GitHub 自动生成的 Source code 包没有 EXE。
2. 按 [Windows 安全提示](WINDOWS_SECURITY.md) 核对 SHA-256 并进行扫描。测试版未签名，Windows 可能提示发布者未知。若检测到明确威胁，请停止运行并保留记录。
3. 全部解压到新文件夹，双击 **XiaotangWorkspace.exe**。保留同级文件和 `_internal`。无需安装 Python、管理员权限或账号。

欢迎页点“关闭”仅关闭这一次。选“不再弹出”后，仍可在设置 → 关于小棠查看。升级时退出旧程序，在新目录解压后启动，默认沿用本版本系列的数据目录。

## 把一天安排在一张桌上

| 入口 | 可以做什么 |
| --- | --- |
| 今日 | 先看有时间的日程、待办和周期执行情况。选右侧台历日期，查看指定日。 |
| 日历 | 查看月历和跨日事项，打开日期详情。支持农历和黄历。 |
| 规划 | 根据重要程度和紧急程度整理任务，按分类筛选。 |
| 周期任务 | 集中管理系列、暂停和恢复，单独记录每次完成。 |
| 便利贴 | 写一段灵感，换一种纸张颜色，选一张放到首页。 |
| 全部事项 | 跨日期查找、筛选与整理记录。Ctrl + F 打开全局搜索。 |
| 消息与设置 | 查看提醒、调整分类和偏好、备份数据。关闭程序后不再执行提醒。 |

| [日历](docs/screenshots/calendar.png) | [规划](docs/screenshots/plan.png) |
| --- | --- |
| ![日历](docs/screenshots/calendar.png) | ![规划](docs/screenshots/plan.png) |
| [便利贴](docs/screenshots/notes.png) | [全部事项](docs/screenshots/all.png) |
| ![便利贴](docs/screenshots/notes.png) | ![全部事项](docs/screenshots/all.png) |

[查看周期任务、搜索、欢迎页等全部实拍](docs/screenshots/README.md) · 图片均使用专门构造的演示数据。

### 随身日程

点今日页的“随身日程”，选择日期范围与内容。先看预览，再复制图片、保存无损 PNG 或导出竖版 PDF。可把文件带到手机离线查看。分享前请检查私人备注。导出是静态副本，不会自动发送或同步。[预览导出效果](docs/screenshots/agenda.png)

### 桌面上的小伙伴

桌宠默认关闭。从设置 → 通用设置 → 桌宠设置进入，为当前伙伴和共用手掌各选择一张本机透明 PNG，再点“显示桌宠”。可以管理六个自定义位置，同时显示一个。请使用自己有权使用的图片，建议主体头顶清晰，手掌向右伸展。

普通模式轻点或长按，疯狂模式悬停连续摸头，移开回弹。拖动换位置，右键切换模式或隐藏。若移动了原图，请重新选择。不同轮廓和透明边缘会影响接触位置。

## 带走自己的数据

默认位于 `%LOCALAPPDATA%\XiaotangWorkspace`。在设置 → 备份与恢复核对实际目录，选择“备份完整数据库”。JSON 和 CSV 仅供交换记录。应用没有云备份，请把备份放到安全位置。

恢复前正常退出，另存当前整个数据目录。将需要恢复的完整 .db 备份**复制**到新的空目录并命名为 `workspace.db`，用 [独立目录验证方法](DEVELOPMENT.md#恢复演练) 打开副本。核对事项和便利贴后再切换。自选图片、桌宠偏好和欢迎偏好分别保管。详见 [隐私说明](PRIVACY.md)。

## 从源码运行

在 Windows x64 安装 Python 3.13，勾选 Tcl/Tk 和 Python Launcher。使用已有源码，或从 [项目仓库](https://github.com/wqywqy688/xiaotang-workspace) 克隆后，在项目根目录打开 PowerShell。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe tools\bootstrap.py
.\.venv\Scripts\python.exe app.py
```

运行 `.\build_exe.bat` 一键构建，结果在 dist。使用 `.\.venv\Scripts\python.exe tools\test.py` 运行回归。详见 [开发与排错](DEVELOPMENT.md) 和 [设计约定](DESIGN.md)。

## 参与小棠

QY 发起并维护这个项目。人负责目标、取舍和验收，AI 工具帮助梳理场景、制作原型、写代码和组织测试。[协作记录](AI_WORKFLOW.md) · [贡献与致谢](CREDITS.md) · [下一步](ROADMAP.md)

欢迎用 [Issues](https://github.com/wqywqy688/xiaotang-workspace/issues) 分享建议或可复现的问题。提交修改前请阅读 [贡献指南](CONTRIBUTING.md) 和 [行为准则](CODE_OF_CONDUCT.md)。安全漏洞请按 [安全政策](SECURITY.md) 私下报告。

## 使用许可

项目坚持永久免费。QY 有权许可的部分采用 [PolyForm Noncommercial License 1.0.0](LICENSE)，以原文规定的允许用途为准。非商业学习、修改与再分发须遵守条款，保留 [NOTICE](NOTICE) 指定声明。许可范围之外的商业用途须另获授权。此许可不属于 OSI 批准的开源许可。第三方内容遵循[各自条款](THIRD_PARTY_NOTICES.md)。
