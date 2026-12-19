# QuickResize

一个 Windows 桌面小工具：输入目标宽度和高度，点击桌面上的任意窗口，立即把它的窗口本体调整为指定像素尺寸。

界面使用 Python 标准库 `tkinter` 编写，窗口操作通过 `ctypes` 调用 Windows API，无需安装第三方依赖。

- 当前版本：**1.1.0**
- GitHub 项目地址：<https://github.com/WellsWang/quickresize>
- 开源许可证：**GNU General Public License v3.0（GPL-3.0）**

## 运行

### 直接运行 exe（无需安装 Python）

双击：

```text
dist\QuickResize.exe
```

这是已打包好的 Windows x64 单文件程序，无控制台窗口，已内置 Tk、图标和版本信息，体积约 6.63 MB。

### 从源码运行

要求 Windows 10/11 和带 `tkinter` 的 Python 3.10+（python.org 的安装包默认包含）。

```powershell
python main.py
```

不想显示黑色控制台窗口时：

```powershell
pythonw main.py
```

## 使用

1. 第一行输入目标**宽度**和**高度**（单位：像素）。
2. 点击第二行居中的“选择窗口并调整大小”。
3. 屏幕变暗并显示十字光标后，单击要调整的窗口。
   - 单击右键或按 `Esc` 取消。
   - 桌面、任务栏和本工具自身不能被选为目标，会提示重新选择。
4. 调整成功后在底部显示结果；无法调整时弹出提示，原窗口保持不变。
5. 点击底部的“关于”按钮（或按 `F1`）打开关于窗口，可查看版本、运行环境、开源许可证和 GitHub 项目地址；点击项目地址会在默认浏览器中打开 <https://github.com/WellsWang/quickresize>。

## 规则与行为

- 尺寸指窗口本体（标题栏加上下方内容区的实心区域）：不包含 Windows 11 在窗口最外圈绘制的可见描边，也不包含 Windows 10/11 窗口四周用于拖拽缩放的不可见热区。
- 调整时做了两层补偿：
  1. 不可见缩放边框：`GetWindowRect / SetWindowPos` 会计入它（约 7 px），DWM 扩展边框不计入；工具先测量并扣除。
  2. 可见描边：窗口最外圈的细描边位于 DWM 扩展边框之内，会占用窗口本体尺寸。工具先判断 Windows 版本，再按对应版本的方法测量描边厚度，并补偿到请求尺寸之外。
- 可见描边还会按**每一边的实际客户区覆盖情况**逐边修正：DWM 报告的描边厚度是四边统一的，但使用自绘标题栏的窗口（例如 SolidCraft、Chrome、资源管理器等）会让客户区一直延伸到 DWM 边框的顶边，顶部实际没有 1 px 描边可扣。工具读取窗口真实客户区矩形，把每一边的描边厚度限制在“DWM 扩展边框到客户区边缘”的间隙内，避免这类窗口高度多出 1 px。
- 底部会显示检测到的真实系统版本，例如 `系统：Windows 11（Build 26300）`。
- 输入必须是正整数，范围为 **100 像素**到目标窗口所在显示器的分辨率。多显示器时按窗口实际所在的屏幕检查。
- 没有可缩放边框的窗口（固定大小）会直接提示无法变更。
- 如果程序自己限制最小/最大尺寸或把尺寸改回去，工具会发现实际尺寸不符，恢复原尺寸（包括原来的最大化状态）并提示。
- 已最大化的可缩放窗口会先还原，再调整到目标尺寸。
- 调整后若窗口会超出所在屏幕，只平移位置使其完整留在屏幕内，不改变输入的宽高。
- 最小化的窗口无法在桌面上点选，请先还原。
- 目标窗口以管理员身份运行时，普通权限无法调整；提示权限不足，可尝试以管理员身份运行本工具。
- 启动时启用 Per-Monitor V2 DPI 感知，高 DPI 和多显示器下仍按物理像素计算。

### Windows 版本判断与测量方式

版本通过 `ntdll.RtlGetVersion` 获取真实的主版本、次版本和构建号，不依赖可能把 Windows 11 报告成 Windows 10 的旧接口。Windows 11 与 Windows 10 同为 `10.0`，以构建号 `22000` 为分界。

| 系统 | 判断条件 | 名义可见描边厚度来源 | 处理 |
| --- | --- | --- | --- |
| Windows 11 | `10.0`，Build ≥ 22000 | `DWMWA_VISIBLE_FRAME_BORDER_THICKNESS`，随 DPI 变化；读取失败时回退到系统度量 | 先取名义厚度，再按真实客户区逐边裁剪 |
| Windows 10 | `10.0`，Build 10240–21999 | 该 DWM 属性不存在；用 `GetDpiForWindow` + `GetSystemMetricsForDpi` 读取 `SM_CXBORDER / SM_CYBORDER`；无边框样式的窗口不补偿 | 左右、上下分别取名义厚度，再按真实客户区逐边裁剪 |
| Windows 8.1 及更早 | 主版本 6.x | 不做额外描边补偿，直接使用 DWM 扩展边框 | 仅补偿不可见缩放边框 |

逐边裁剪规则：对每一边，取“客户区边缘到 DWM 扩展边框边缘的距离”，并限制在 `0 .. 名义厚度` 之间。普通系统标题栏窗口顶部客户区距离很大，因此仍扣 1 px；自绘标题栏窗口顶部距离为 0，因此顶部不扣。

在 100% DPI 的 Windows 11（Build 26300）上：

- 普通标题栏窗口输入 `700 × 500`：窗口本体为 `700 × 500`，DWM 可见外框为 `702 × 502`，系统窗口矩形为 `716 × 509`。
- SolidCraft 这类自绘标题栏窗口输入 `1920 × 1080`：DWM 扩展边框 `1922 × 1081`，每边有效描边为 `左 1 / 上 0 / 右 1 / 下 1`，系统窗口矩形 `1936 × 1088`，实际客户区（窗口本体）正好 `1920 × 1080`。修正前顶部多扣 1 px，导致实际高度为 `1081`。

以上均已用真实窗口的客户区矩形与截图核对。

## 测试

```powershell
python -m unittest discover -s tests -v
```

测试会在独立进程中启动真实的 Tk 测试窗口，覆盖：

- Windows 版本判断：Windows 10/11 构建号分界、旧版系统分类、本机真实版本读取
- 不同版本下的描边测量路径：Windows 11 DWM 属性、Windows 10 DPI 系统度量、旧版不补偿
- 可见描边的逐边裁剪：普通标题栏、SolidCraft 式自绘标题栏（顶部 0 px）、客户区覆盖全部边框
- 使用 Windows 10 测量路径实际调整窗口并核对本体尺寸
- 输入校验（空值、非数字、小于 100、超过屏幕分辨率）
- 可缩放窗口的精确本体尺寸（同时排除不可见缩放边框和 DWM 可见描边）与边界内平移
- 固定大小窗口提示且保持不变
- 程序限制最小尺寸、自动弹回原尺寸时的检测与回滚
- 最大化窗口的还原、调整及失败后重新最大化
- 超过目标屏幕、最小化窗口等不会改动目标
- 关于窗口：点击“关于”或按 `F1` 打开，包含版本、运行环境、GPL v3 许可证和 GitHub 项目地址；点击链接调用系统默认浏览器；支持 `Esc` / “确定”关闭

共 29 项测试。Windows 11 测量路径在本机 Build 26300 上实测；Windows 10 路径通过版本参数强制走 `GetDpiForWindow + GetSystemMetricsForDpi` 分支验证。

## 打包 exe 与体积优化

已生成：`dist\QuickResize.exe`（Windows x64、单文件、无控制台、版本 1.1.0.0、约 **6.63 MB**）。可执行文件未做代码签名，首次从网络下载运行时 Windows SmartScreen 可能提示未知发布者，选择“仍要运行”即可。

重新打包：

```powershell
python -m pip install pyinstaller
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
```

脚本实际执行 `python -m PyInstaller --noconfirm --clean QuickResize.spec`，输出到 `dist\QuickResize.exe`。打包配置包含：

- 单文件模式、窗口程序（不显示控制台）
- 应用图标 `assets/quickresize.ico`（同时嵌入 exe 和 Tk 窗口）
- 关于窗口使用的 `assets/quickresize.png`
- Windows 文件版本信息 `version_info.txt`（产品名 QuickResize、版本 1.1.0.0）

### 瘦身措施

exe 从最初的 **11.1 MB** 减小到 **6.63 MB**，约减少 **40%**。未使用 UPX 等第三方加壳压缩，避免增加杀毒软件误报；全部通过 PyInstaller 自身的依赖裁剪实现：

- 本程序只用 `tkinter` + `ctypes`，但 PyInstaller 的通用分析会带入整套未使用的网络/加密/归档模块。`QuickResize.spec` 中排除了 `ssl`、`_ssl`、`socket`、`hashlib`、`email`、`urllib`、`http`、`logging`、`argparse`、`pickle` 等，连带去掉了 `libcrypto-3.dll`、`libssl-3.dll`、`_ssl.pyd`、`_hashlib.pyd` 等文件。
- 排除未使用的 `unicodedata.pyd`（约 0.34 MB 压缩后体积）；保留 Tcl 自身依赖的 `zlib1.dll`。
- 保留 `zipfile` 与 `shutil`：PyInstaller 的 `pyi_rth_inspect` 启动钩子需要 `zipfile` 读取 `base_library.zip`，排除它们会导致 exe 无法启动。
- 删除运行时用不到的 Tcl/Tk 数据：`tzdata` 时区表、翻译消息目录、Tcl 8.5 的 `tcltest`/`msgcat` 兼容包和未使用的 `http` 包；核心 Tcl/Tk 脚本、控件和全部文字编码文件保留。

图标由 `python tools/make_icon.py` 生成（仅重新生成图标时需要 Pillow）。

## 许可证

本项目采用 **GNU General Public License v3.0（GPL-3.0-only）** 发布。

- 许可证全文：[LICENSE](LICENSE)
- 官方文本：<https://www.gnu.org/licenses/gpl-3.0.html>
- SPDX 标识：`GPL-3.0-only`

Copyright (C) 2026 WellsWang

本程序是自由软件：你可以依据自由软件基金会发布的 GNU 通用公共许可证第 3 版的条款重新分发和/或修改它。本程序按“现状”提供，不附带任何明示或暗示的担保，包括但不限于适销性或特定用途适用性的担保。详见 `LICENSE`。

## 文件

```text
main.py                    入口（先启用 DPI 感知，再创建 Tk）
quickresize/app.py         两行界面、关于窗口、系统版本显示、输入校验、结果提示
quickresize/picker.py      全屏半透明遮罩、十字光标、窗口点选
quickresize/window.py      Windows 版本判断、边框测量、窗口调整、核验与恢复
quickresize/validation.py  宽高输入校验
assets/                    应用图标（ico / png）
tools/make_icon.py         图标生成脚本
QuickResize.spec           PyInstaller 打包配置（含依赖与数据裁剪）
version_info.txt           exe 文件版本信息
build.ps1                  一键打包脚本
dist/QuickResize.exe       已生成的 Windows 可执行文件（6.63 MB）
LICENSE                    GNU GPL v3 许可证全文
tests/                     后端、窗口调整与关于窗口回归测试
```
