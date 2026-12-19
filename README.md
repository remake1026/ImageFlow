# ImageFlow

<p align="center">
  <img src="docs/images/imageflow-intro.png" alt="ImageFlow 照片批量处理界面" width="100%">
</p>

ImageFlow 是一款 Windows 桌面应用，将多尺寸裁剪、构图微调、水印、文件命名和批量导出集中在一个工作区中。所有编辑均以参数方式保存，**不会重命名、覆盖或修改导入的原始照片**。

## 基本使用流程

点击主窗口右上角的关闭按钮会保存当前会话并退出 ImageFlow。

1. 点击左侧“照片文件夹”旁的“更改”设置预设目录，也可直接输入路径。双击左侧空白区或空画布，或点击左下角“导入”，会从该预设目录打开选图窗口，确认后导入底部预览条；选图时切换目录会保留原先设好的预设路径。下次启动会恢复预设目录。在底部预览条选中照片后，点击“删除选中”可从项目中移除，原文件保留。
2. 在“尺寸设置”中勾选需要的比例，并从“尺寸预览”选择要编辑的尺寸。
3. 在画布中调整构图；在裁剪框内双击可查看裁剪后预览，再次双击可继续编辑。点击顶部“恢复初始裁剪预览”可恢复当前照片、当前尺寸的初始裁剪大小和居中位置，并重置预览缩放；支持撤销。
4. 在画布中，按住 Alt 滚动鼠标滚轮可围绕鼠标位置缩放；按住空格并拖动鼠标左键可查看细节，“适合窗口”可恢复预览视图。这些操作不改变裁剪结果。
5. 在“水印设置”“命名设置”“导出设置”中配置输出规则。
6. 点击“一键导出全部”，将所有已选尺寸批量导出。

## 核心功能

- 批量导入 JPG、JPEG、JFIF、PNG、WebP、TIFF、BMP 等常用图片格式，支持文件选择和拖拽导入。
- 内置原图比例、1:1、4:5、3:4、9:16、16:9 等尺寸，支持自定义尺寸。
- 每张图片、每个尺寸独立保存裁剪缩放与位置；支持左右方向键切换照片、Shift + 方向键微调、滚轮缩放、自动居中和三分法辅助线。
- 顶部工具栏提供向左、向右旋转图标，每次旋转当前照片 90°，同步所有尺寸的预览和导出；支持撤销，保存项目和恢复任务时保留方向。
- 画布放大时按需后台加载当前照片的高清预览，停止操作约 180 毫秒后请求清晰画面；最多保留一张约 128 MiB 的高清像素缓存，超大照片按上限缩小预览。
- 支持透明 PNG 水印的位置、大小、透明度、旋转、边距与安全区设置；关闭水印后，预览和导出均不显示水印。
- 支持品牌、SKU、颜色、日期、序号等命名规则，可选择保留原文件名或完全覆盖为规则名称。
- 支持 JPG / PNG / WebP 导出、质量设置、ICC/EXIF 选项、按尺寸建立子文件夹和同名保护。
- 普通导出与共享导出分别设置路径。普通导出沿用导入照片所在目录（每次导入以第一张成功读取照片的位置为默认值），可手动更改；“导出到共享”支持全部或选中照片，记住独立的共享根目录。只在根目录同一层匹配命名设置中的 SKU 文件夹：优先匹配原名，其次忽略空白、横杠、下划线、大小写和全半角差异（如 Demo75 可匹配 Demo 75）；多个候选时提示明确目标，不自动选取。匹配成功则使用共享目录中的实际文件夹名，导出到 SKU/图片/当天日期（如 26-11-5）/尺寸（图片文件夹不存在时自动创建）；未匹配或 SKU 留空则导出到共享根目录/尺寸，不创建 SKU 或日期文件夹。共享导出始终按尺寸分类，成功后自动复制实际输出根路径。共享导出确认窗口可填写拍摄主题，实时预览路径，例如“26-11-5 万圣节桌搭”；留空仅使用日期，主题不影响图片文件名。未匹配 SKU 时不能填写主题。相同日期和主题的文件夹已存在则复用，同名文件遵循覆盖设置；共享访问失败时停止，不回退。检查共享目录在后台进行，可取消等待。
- 支持保存与打开项目文件，保留导入路径和编辑参数；支持水印和命名预设。
- 顶部为单排深色自定义标题栏，Logo、ImageFlow、“管理后台”和窗口控制按钮位于同一排；支持窗口拖动、双击最大化/还原和边缘缩放。“管理后台”可查看并清除预览缓存，以及新增、删除 SKU 和维护其可选颜色；支持从 CSV 导入 SKU（列名为 Product、SKU 或 产品，可选 Colors、Color 或 颜色），重复 SKU 会合并颜色，保留已有数据；SKU 表格支持双击单元格编辑，点击空白处自动保存并即时刷新命名下拉框。

## 安装教程

### Windows 一键安装（推荐）

下载 [ImageFlow 1.5.1 通用安装包](https://github.com/remake1026/ImageFlow/releases/download/v1.5.1/ImageFlow-1.5.1-Windows-x86-x64-Setup.exe)，或前往 [最新 Release](https://github.com/remake1026/ImageFlow/releases/latest)。安装包自带全部运行库，无需 Python 或联网安装依赖。

1. 双击 EXE 打开中文安装向导。
2. 选择安装目录，默认是 `%LOCALAPPDATA%\Programs\ImageFlow`，也可使用其他磁盘中有写入权限的文件夹。
3. 选择桌面和开始菜单快捷方式；首次安装默认勾选。
4. 点击“一键安装”，完成后可直接运行。

支持 Windows 10 1809 及以上和 Windows 11；自动选择 x86 / x64。ARM64 上使用系统模拟运行：Windows 10 选择 x86，Windows 11 选择 x64，尚未进行 ARM64 实机验证。

更新保留原安装目录、快捷方式选项和用户数据。卸载可在 Windows“设置 → 应用”中完成。预设位于 `%LOCALAPPDATA%\ImageFlow\ImageFlow\presets.json`，SKU 位于 `%LOCALAPPDATA%\ImageFlow\products.csv`；照片导出位置在软件的“导出”设置中选择。

需要自定义用户数据存储位置时，可设置 `IMAGEFLOW_DATA_DIR` 环境变量为有写入权限的绝对目录；该目录分别保存预设和 SKU，并作为独立工作配置运行。

### 从源码运行

1. 安装 [Python 3.11 或更高版本](https://www.python.org/downloads/)。安装时请勾选 **Add Python to PATH**。
2. 下载本仓库的源码 ZIP，或执行：

   ```bat
   git clone https://github.com/remake1026/ImageFlow.git
   ```

3. 进入项目文件夹后，双击 `start.bat`。首次运行会自动安装所需依赖，随后启动 ImageFlow。

也可以使用命令行：

```bat
cd ImageFlow
py -3.11 -m pip install -r requirements.txt
py -3.11 main.py
```

## 开发与打包

### 发布和检查更新

Windows 和 macOS 安装版提供“检查更新”功能，入口在“管理后台”右侧。从 1.5.1 起，程序直接从 GitHub Releases 读取更新清单，无需 GitHub 匿名 API 额度。检查或下载失败时可以选择在浏览器中打开正式发布页。

如果旧版提示 `403 rate limit exceeded`，请保存项目并退出，下载上方的通用安装包，在原安装目录升级一次。无需卸载。以后继续点击“检查更新”即可。

Windows 发现新版本后先校验本地文件，只下载有变化或缺失的文件；无法增量更新（清单不兼容、分段下载不受支持、校验失败等）时自动下载完整安装包。应用增量文件前会备份被替换文件，安装出错先回滚，再自动运行完整安装包。软件会先保存当前任务，退出后由安装程序升级，成功后重新打开。下载需要能访问 GitHub。macOS 自动匹配 Apple 芯片或 Intel 处理器的 DMG，下载后验证大小及 SHA-256，保存当前任务并打开安装包。退出后将 ImageFlow 拖入“应用程序”文件夹替换旧版本。源码运行可打开发布页。

发布新版本时：

1. 修改 `app/version.py` 中的 `VERSION`，并同步调整安装说明和安装验证脚本中的版本号。
2. 按下方步骤构建并验证 Windows 安装包。
3. 在 `remake1026/ImageFlow` 的 GitHub Releases 创建正式版本，标签使用例如 `v1.5.1`，填写更新说明，并上传同一次构建生成的 `ImageFlow-update.json`、`SHA256SUMS.txt`、`ImageFlow-Installer.zip`、`ImageFlow-1.5.1-Windows-x86-x64-Setup.exe`，以及两种架构的 `ImageFlow-<版本>-<架构>-manifest.json` 和 `ImageFlow-<版本>-<架构>-files.bin`。清单和数据包必须与安装器来自同一次构建。版本号和文件名必须一致，不能只提交到仓库的 `releases` 文件夹；草稿和预发布不会被最新正式版本检查采用。
4. 将同版本 Mac DMG 上传到同一个正式 Release，并把文件名、大小、SHA-256 和固定下载地址添加到 `ImageFlow-update.json`，同步追加 DMG 的校验值，并重新计算 `SHA256SUMS.txt` 中 `ImageFlow-update.json` 的校验值。
5. 检查 Release 附件已提供 SHA-256 digest，并用已安装的旧版本实际测试检查、下载、更新和重启。

1.3.x 的更新器只支持完整安装包，首次升级到 1.5.1 仍需完整安装；从 1.4.0 开始支持后续版本的增量更新。安装包目前未签名，Windows 可能显示安全提示。

项目使用 Python、Pillow、PyInstaller 和 [NSIS 3](https://nsis.sourceforge.io/Download)。64 位使用 Python 3.14 + PySide6 / Qt6，32 位使用 Python 3.10.11 + PySide2 / Qt5。Qt6 不提供 Windows x86 版本，因此通过 `app/qt` 兼容层保持两种位数的功能一致。

在 Windows 上安装 64 位 Python 3.11+（推荐 3.14）和 NSIS 3，双击：

```bat
build.bat
```

构建脚本会下载并校验官方 32 位 Python 工具链，在 `installer_staging/` 创建独立环境，安装两套固定依赖，分别运行测试和打包，然后合并为一个离线安装程序。仅构建时需要联网。不会要求用户手动选择系统位数。

也可使用命令行，并指定已有的 Python 或 NSIS：

```bat
py -3.14 installer/build_windows.py
py -3.14 installer/build_windows.py --python-x86 C:\Python310-32\python.exe --makensis "C:\Program Files (x86)\NSIS\makensis.exe"
```

输出：`releases/ImageFlow-<版本号>-Windows-x86-x64-Setup.exe`、`ImageFlow-Installer.zip`、`ImageFlow-update.json`、`SHA256SUMS.txt` 和两种架构的增量文件。安装器默认创建桌面及开始菜单快捷方式，可取消；支持自定义安装位置、记住更新路径和卸载保留用户文件。静默安装参数见 [安装说明](installer/README.txt)。

在没有安装 ImageFlow 的测试账户中验证安装、升级、快捷方式及卸载：

```powershell
powershell -ExecutionPolicy Bypass -File installer/verify_installer.ps1
```

32 位程序受进程可用内存限制，处理超大照片建议使用 64 位 Windows。

> `build*`、`dist*` 与安装临时目录均为可再生成文件，已由 `.gitignore` 排除；`releases/` 为本地构建输出，不提交到代码仓库。

### 在 Mac 上构建安装包

在目标架构的 Mac 上安装 Python 3.11 或更高版本，拉取本仓库后在项目目录执行：

```bash
chmod +x build_mac.sh
./build_mac.sh
```

脚本按当前 Mac 的架构（Apple 芯片 arm64 或 Intel x86_64）构建 `.app` 和 DMG，输出到 `releases/`。两个架构需要分别构建和测试。构建需要联网安装依赖。安装包内置 Python、Qt、Pillow 及 HTTPS 根证书，支持 macOS 13 或更新版本。脚本验证应用签名及 DMG 校验和。发行包未使用 Apple Developer ID 签名或公证，安装时可能遇到系统安全提示。

## 项目结构

```text
main.py                    主窗口、界面交互与应用流程
app/                       裁剪画布、图像处理、导出与数据模型
resources/                 图标与深色主题样式
products.csv               SKU / 颜色下拉数据
installer/                 发行包安装脚本
releases/                  本地构建输出（不提交）
```

## 数据与隐私

ImageFlow 在本机处理图片。裁剪、水印和命名均作为编辑参数保存，原始照片不会被修改；导出时仅生成新的输出文件。

仓库自带的产品表仅含表头。使用者导入的产品数据、图片、水印和预设保存在自己的电脑上，不应提交到公共仓库。

公开发行仅打包经过审核的资源白名单，产品表必须为空。构建时会拒绝包含客户产品数据的产品表，安装包中不包含用户预设、产品照片或水印素材。

增量数据包由独立压缩的文件记录组成。更新器通过 HTTP Range 仅读取所需记录，每个文件解压后都校验 SHA-256；若服务器未返回精确的 206 字节范围，则使用完整安装包。跨版本比较以实际文件内容为准，不依赖逐版本补丁链。更新进度会显示变化文件数和下载总量。更新失败的恢复文件及日志保存在系统临时目录 `ImageFlow-delta-*` 中。
