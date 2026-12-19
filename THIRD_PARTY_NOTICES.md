# 第三方资源与许可声明

小棠工作台使用以下组件。表中版本对应 Windows x64 首次构建，原许可文本位于 licenses 目录。项目的非商业许可只覆盖项目方有权授予的内容。请在重分发时一并保留本文件和对应原文。构建工具不会因此成为产品的共同作者。

## 运行时与功能

| 来源 | 版本 | 许可及处理 |
| --- | --- | --- |
| [CPython](https://www.python.org/downloads/release/python-3139/) 与标准库 | 3.13.9 x64 | PSF 及历史条款，允许按条件再分发。保留 Python-Windows.txt，包括 Windows 附加条件、bzip2 和 libffi 等通知。未修改解释器。 |
| [Tcl/Tk](https://www.tcl-lang.org/) | 8.6.15 | Tcl/Tk 宽松条款，保留 Tcl.txt、Tk.txt。来自 CPython Windows 包。 |
| [SQLite](https://www.sqlite.org/copyright.html) | 3.50.4 | 公有领域，随 CPython 提供，不主张独占权利。 |
| [OpenSSL](https://github.com/openssl/openssl/tree/openssl-3.0.18) | 3.0.18 | Apache-2.0，保留 OpenSSL.txt。由 Python 运行组件引入。 |
| [zlib](https://zlib.net/) 与 [Expat](https://libexpat.github.io/) | 随 CPython 和 Tk | zlib 与 MIT 类条款，保留 zlib.txt 和 Expat.txt，无源码修改。 |
| [Microsoft 运行组件](https://docs.python.org/3.13/license.html) | MSVC 14 系列 | CPython Windows 发行条件另有要求。仅用于 Windows，保留原权利标注，不得暗示微软背书。操作系统提供 UCRT。 |
| [lunar-python](https://github.com/6tail/lunar-python) | 1.5.0 | MIT，保留 6tail 署名与原文。负责农历和黄历。 |
| [Pillow](https://pillow.readthedocs.io/) | 13.0.0 | MIT-CMU 及所含编解码器原条款。保留 pillow-LICENSE.txt 的完整声明。 |
| [ReportLab](https://www.reportlab.com/) | 5.1.3 | BSD 类许可，保留原文及免责条款。用于图片型 PDF，不随附其示例字体。 |
| [charset-normalizer](https://github.com/jawah/charset_normalizer) | 3.5.3 | MIT，保留许可和署名。随 ReportLab 依赖引入。 |

Pillow 官方 Windows 轮子的构建信息中包含 FreeType 2.14.3、Little CMS 2.19.1、WebP 1.6.0、libavif 1.4.2、libjpeg-turbo 3.2.0、OpenJPEG 2.5.4、zlib-ng 2.3.3、LibTIFF 4.7.2、Brotli 1.2.0、HarfBuzz 14.5.0、libpng 1.6.58 与 XZ 5.8.4。按实际随附模块适用各自的 FreeType、MIT、BSD、IJG、zlib 与 TIFF 等条款。编解码器、压缩库及辅助组件的上游声明见 [Pillow 许可汇编](licenses/pillow-LICENSE.txt)。部分功能只在开发环境可用。

Portions of this software are copyright © 2026 The FreeType Project (https://freetype.org/). All rights reserved.
This software is based in part on the work of the Independent JPEG Group.

## 构建与测试

| 来源 | 版本 | 许可及处理 |
| --- | --- | --- |
| [PyInstaller](https://pyinstaller.org/en/stable/license.html) | 6.22.3 | GPL-2.0 带打包例外，另有 Apache-2.0 文件。按原样使用引导程序，保留 COPYING。 |
| [Community hooks](https://github.com/pyinstaller/pyinstaller-hooks-contrib) | 2026.11 | 普通钩子为 GPL-2.0-or-later，运行时钩子为 Apache-2.0。构建钩子只用于分析依赖。 |
| [altgraph](https://pypi.org/project/altgraph/) | 0.17.5 | MIT，保留原文。 |
| [packaging](https://pypi.org/project/packaging/) | 26.4 | Apache-2.0 或 BSD-2-Clause，附原文。 |
| [pefile](https://github.com/erocarrera/pefile) | 2024.8.26 | MIT，保留原文。 |
| [pywin32-ctypes](https://github.com/enthought/pywin32-ctypes) | 0.2.3 | BSD 类，保留原文。 |
| [setuptools](https://setuptools.pypa.io/) 和 [wheel](https://wheel.readthedocs.io/) | 84.2.1 / 0.48.0 | MIT，打包与源码依赖构建用途。 |
| [pypdf](https://pypdf.readthedocs.io/) | 7.4.1 | BSD-3-Clause，仅用于测试 PDF 页数和内容结构。 |

## 视觉与声音

海棠花标记、窗口图标、木纹、纸张、枝叶、台历和导出装饰由仓库的 build_art.py 与 build_blossom.py 生成。其他按钮图形在应用内绘制。使用 Windows 已安装的字体和系统提示音，不附带字体文件、音频包、桌宠图或手掌图。演示截图来自独立模拟数据。用户对自行导入、使用和分享的文件负责。

## Windows 组件使用条件

使用或再分发本包即须同意保护其中 Microsoft 可再分发代码，并将相同要求传达给后续分发者和用户。保留其版权、商标与专利声明，不得冒用商标或暗示微软认可，不得把这些组件分发到微软许可范围之外的平台，不得用于恶意、欺骗性或违法程序。完整要求见 [Python Windows 发行条件](licenses/Python-Windows.txt) 中的 Additional Conditions。限制仅适用于相关组件。若不同意，请勿使用或转发此 Windows 包。
