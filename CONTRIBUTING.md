# 一起改进小棠

欢迎从校对一句提示、补充一个测试或解决一个小问题开始。项目接受非商业用途的贡献，由 QY 审核并决定合并。

## 先交流

先在 [Issues](https://github.com/wqywqy688/xiaotang-workspace/issues) 搜索同类问题。可按需[报告错误](https://github.com/wqywqy688/xiaotang-workspace/issues/new?template=bug.yml)、[提出建议](https://github.com/wqywqy688/xiaotang-workspace/issues/new?template=feature.yml)或[反馈安全软件检测](https://github.com/wqywqy688/xiaotang-workspace/issues/new?template=antivirus.yml)。仓库为私有时访问需要相应权限，反馈模板随默认分支中的文件生效。报告错误时写出版本、Windows 版本、缩放、操作顺序、预期和实际结果。提功能建议时描述一个具体场景、当前做法和改进后的验收方式。检测告警请用独立模板。安全漏洞按 [安全政策](SECURITY.md) 私下报告。请使用虚构数据，遮盖姓名、路径、日历和通知。

## 提交一次改动

1. 在[项目主页](https://github.com/wqywqy688/xiaotang-workspace)确认权限。若允许 Fork，请创建个人副本并从 Code 菜单复制克隆地址。已有协作权限也可在授权范围内直接克隆 `https://github.com/wqywqy688/xiaotang-workspace.git`。请勿把受限仓库复制到公开位置。进入目录，执行 `git switch -c fix/calendar-label`，按实际任务给分支命名。
2. 按 [开发指南](DEVELOPMENT.md) 在新环境启动。用临时目录和最小样例复现问题，先写失败用例，再改实现。
3. Python 使用 UTF-8、四空格缩进、描述性的 snake_case 函数与 PascalCase 类。与相邻模块保持一致，避免无关重排。数据库变更应保留旧记录，迁移可重复执行。交互和尺寸遵循 [设计约定](DESIGN.md)。
4. 跑对应脚本和完整回归，核对界面和打包后的资源。未验证的环境写在 PR 里。新依赖要说明来源、版本、哈希、许可和必要性。插图、图标等须有明确的再分发权和署名依据。不要提交个人素材、数据、打包目录或密钥。
5. 使用 `git status` 和 `git diff` 检查提交身份与文件，逐项暂存，检查 `git diff --cached`，再提交到自己的分支。上传前核实远端和作者邮箱。在 [Pull requests](https://github.com/wqywqy688/xiaotang-workspace/pulls) 创建目标为 main 的 Pull Request，关联 Issue，说明修改、风险、测试、回退和已知局限。

## 权利与协作

提交即表示你有权提供这些贡献，且同意按项目 [许可证](LICENSE) 提供自己有权许可的部分，保留 [规定署名](NOTICE)。既有第三方材料仍按原许可处理，请提供来源与通知。无需转让版权。无法确认授权时请先讨论，暂不附文件。

使用 AI 辅助时请简述工具参与了哪些工作、哪些结论经过人工核实。提交者负责检查生成内容的正确性、安全性及权利来源。不要把他人数据或未公开的漏洞交给在线工具。请共同遵守 [行为准则](CODE_OF_CONDUCT.md)。
