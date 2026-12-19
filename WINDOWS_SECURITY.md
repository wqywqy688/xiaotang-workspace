# Windows安全提示与常见问题

## 下载时先看哪三项

1. 只从 QY 维护的 [xiaotang-workspace 项目主页](https://github.com/wqywqy688/xiaotang-workspace) 进入 [Releases](https://github.com/wqywqy688/xiaotang-workspace/releases)，核对地址栏中的域名、所有者、仓库名、版本标签和附件名。未发布附件时不要下载其他站点的同名文件。
2. 完整解压后，右键 **XiaotangWorkspace.exe**，在“属性 → 详细信息”核对版本。也可以打开“设置 → 关于小棠”。文件属性中的公司名只是说明文字。
3. 对照维护者发布的 SHA-256。先打开下载文件夹，在地址栏输入 `powershell`，按 Enter。下面的例子适用于本版，第二行需要先解压到同名目录。

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ".\xiaotang-workspace-v1.0.0-beta.1-windows-x64.zip"
Get-FileHash -Algorithm SHA256 -LiteralPath ".\xiaotang-workspace-v1.0.0-beta.1-windows-x64\XiaotangWorkspace.exe"
```

将结果中 Hash 一栏的 64 个字符与发布页校验文件内对应行逐字核对，大小写可忽略。如果不一致，请停止运行，重新核对来源。哈希只便于确认文件一致，不能证明来源可信或文件无害。

## 我遇到了哪种提示

- **Windows 已保护你的电脑**。SmartScreen 会参考下载文件及发布者的信誉。新文件可能暂时缺少信誉。先核对来源与校验值，再扫描，无法判断就暂停使用。
- **发布者未知**。可信数字签名可以证明签名身份并帮助发现签名后改动。本版没有可信代码签名。显示 QY 的说明文字不能代替签名。
- **智能应用控制或组织策略阻止**。请遵守设备策略，单位电脑联系管理员。不要关闭系统保护来安装。
- **出现具体威胁名称、隔离或删除记录**。请立即停止启动和转发文件，保留隔离状态，按安全软件提示处理。不要自行判断为误报。火绒、360 等软件也请查看各自的事件记录。

## 如何扫描与反馈

右键 ZIP 或解压后的文件夹，必要时选择“显示更多选项”，选择“使用 Microsoft Defender 扫描”。也可打开“Windows 安全中心 → 病毒和威胁防护 → 扫描选项 → 自定义扫描”。在“保护历史记录”中查看检测名称、文件、时间与处理结果。其他防病毒软件接管保护时，请使用实际在运行的产品。

请在 [Issues](https://github.com/wqywqy688/xiaotang-workspace/issues) 选择安全软件检测反馈，填写版本、下载来源、安全软件版本、检测名和文件哈希。截图遮住账户、完整路径、设备信息和日程内容。不要提交数据库、日志原件或私人图片。若发现可被利用的软件漏洞，请按 [安全政策](SECURITY.md) 私下反馈。

维护者应先复核构建、依赖与文件哈希。确有误判疑问时，由文件权利人决定是否将**对应的公开文件**提交厂商复核。微软受理入口在[提交文件以供分析](https://www.microsoft.com/en-us/wdsi/filesubmission)。其他厂商请从产品内的官方支持入口查询。未经同意不要上传样本。

白名单或排除项会让部分扫描跳过文件，可能留下风险。正常安装无需添加任何例外。不要排除下载目录、应用目录或整盘，也不要关掉实时保护。只有在独立确认某个具体版本确属误报后，才考虑查阅厂商文档，自行判断是否需要仅针对该文件的例外。

## 微软官方帮助

[扫描文件](https://support.microsoft.com/en-gb/windows/experience/scan-an-item-with-windows-security) · [保护历史记录](https://support.microsoft.com/en-us/windows/security/windows-security/protection-history-in-the-windows-security-app) · [应用和浏览器控制](https://support.microsoft.com/en-us/windows/security/windows-security/app-browser-control-in-the-windows-security-app) · [SmartScreen 信誉](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)
