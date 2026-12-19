# 在 Windows 上开发小棠

## 从一个空目录开始

完整解压源码包，或在有权访问[项目仓库](https://github.com/wqywqy688/xiaotang-workspace)时执行以下命令。私有阶段请使用已获授权的 GitHub 账号，勿在地址中添加令牌。

```powershell
git clone https://github.com/wqywqy688/xiaotang-workspace.git
cd xiaotang-workspace
```

在可写的短路径下开发。使用 64 位 Windows 10 或 11、带 Tcl/Tk 和 py 启动器的标准 CPython 3.13 x64。参考构建使用 3.13.9。打开项目根目录的 PowerShell。

```powershell
py -3.13 -m tkinter
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe tools\bootstrap.py
$env:XIAOTANG_DATA_DIR = Join-Path $env:TEMP ("xt-dev-" + [guid]::NewGuid())
.\.venv\Scripts\python.exe app.py
```

第一行打开示例窗口，关闭后继续。最后两行将开发数据放在临时目录，本窗口关闭后变量失效。长期使用请在没有设置该变量的新窗口启动。无需准备数据库或图片。

requirements.txt 列出运行依赖，requirements-dev.txt 补充测试与打包工具。正式构建使用 requirements-win.lock，其中包含对应平台下载文件的 SHA-256。bootstrap.py 先安装锁定的构建工具，再在同一虚拟环境构建农历源码包，最后检查依赖。首次安装需要访问 PyPI。更新时核对官方文件、版本、哈希、许可及传递依赖，并重新测试。不要跳过校验。

## 代码地图

| 入口 | 如何追踪一次操作 |
| --- | --- |
| app.py、desk.py、worktop.py | 从主窗口初始化到页面导航、画布与命中区域 |
| core.py、migration.py、recurrence.py | 连接 SQLite、升级、任务读写和周期展开 |
| composer.py、form_widgets.py、day_drawer.py | 新建事项、表单与日期面板 |
| daily.py、notes.py、plan_chart.py、all_items.py | 周期、便签、规划和列表 |
| agenda_snapshot.py、agenda_layout.py、agenda_render.py、agenda_export.py | 获取快照、分页、绘制、文件输出 |
| pet.py、pet_ui.py、pet_catalog.py、pet_motion.py、pet_surface.py | 本机素材、窗口、交互、形变及透明绘制 |
| product.py、introduction.py | 统一版本、GitHub 所有者、主页与下载地址、本地文档、欢迎偏好 |
| assets、licenses、docs/screenshots | 运行美术、上游许可和模拟数据展示图 |

## 测试与构建

```powershell
.\.venv\Scripts\python.exe app.py --smoke
.\.venv\Scripts\python.exe test_public.py
.\.venv\Scripts\python.exe tools\test.py
.\build_exe.bat
```

在可交互的 Windows 桌面执行。冒烟测试会打开窗口、切换页面并自动退出。请勿传入个人数据库。完整脚本按文件启动独立进程，每项使用独立临时资料目录，保留 Python 断言。自动窗口测试期间不要移动焦点。只检查界面可先运行对应的 test_*.py。人工复核输入法、弹窗、缩放和多显示器。

一键构建也可在干净源码根目录直接执行。脚本创建或复用 .venv，利用 PyInstaller 生成 dist 下的同名目录、ZIP 和 .sha256 文件。构建不签名、不上传。不要单独拷贝 EXE。使用新目录构建下个版本，避免混入旧 DLL。构建可重复执行于不同干净目录，时间戳、编译器和环境可能影响文件哈希。发布前核对 [发行说明](RELEASE.md) 和 [安全提示](WINDOWS_SECURITY.md)。

## 恢复演练

备份与恢复页面可生成完整数据库副本。程序退出后另外保存当前数据目录。将已知可信的备份复制为新空目录中的 workspace.db，打开该目录的 PowerShell，执行第一行，再在同一窗口启动程序。

```powershell
$env:XIAOTANG_DATA_DIR = (Get-Location).Path
```

可以将解压后的 EXE 拖入窗口，在路径之前加 `& ` 并按回车。查验日期、待办、便签和周期记录，退出程序。正式恢复时先关闭所有实例，保留原目录副本，将验证过的文件放入新的默认目录。不要混用不同批次的 WAL、SHM 或 journal 文件。偏好和图片见 [隐私说明](PRIVACY.md)。恢复期间不要覆盖唯一备份。

## 常见问题

- 找不到 py 或 tkinter 时，检查 Python Launcher 和 Tcl/Tk 安装组件，确认使用 x64 Python 3.13。
- 哈希不匹配或下载失败时，核对平台、网络、代理和官方文件，勿关闭 TLS 或移除锁文件。
- 出现空白图片或找不到许可时，核对解压是否完整。桌宠需要自己选择两张带透明通道的 PNG。
- 目录已有同版本 dist 时，换新的工作副本。保存失败时，检查当前用户的写权限、文件占用及磁盘空间。
- 新版看不到数据时，先核对设置里显示的目录与当前终端环境变量。不要用空数据库覆盖原件。
