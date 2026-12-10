# 简单的工具箱（Simple Toolbox）

一个用 Python + Tkinter 写的 Windows 桌面小工具合集：图片转换、UUID / 密码生成、JSON 与编码转换、
快速下载、音乐盒，以及回收站 / 临时文件清理等日常小功能，全部收在**一个窗口的 14 个标签页**里。

- 发布文件：`toolbox1.0.1.exe`（单文件绿色版，双击即用，无需安装 Python）
- 源码文件：`toolbox1.1.py`（单文件程序，约 3400 行，无自建模块依赖）
- 界面语言：简体中文 · 目标平台：Windows 10 / 11（64 位）
- 开源协议：[MIT](LICENSE)

> 本项目为个人实用工具合集，界面使用 Python 标准库 `tkinter`/`ttk`，不依赖任何在线服务，
> 所有处理都在本机完成。

---

## 目录

- [一、功能总览](#一功能总览)
- [二、快速开始](#二快速开始)
  - [方式 A：直接运行 exe](#方式-a直接运行-exe)
  - [方式 B：从源码运行](#方式-b从源码运行)
- [三、依赖与外部程序](#三依赖与外部程序)
- [四、各标签页使用说明](#四各标签页使用说明)
- [五、数据文件与目录](#五数据文件与目录)
- [六、源码结构](#六源码结构)
- [七、从源码打包 exe](#七从源码打包-exe)
- [八、安全与隐私提示](#八安全与隐私提示)
- [九、常见问题（FAQ）](#九常见问题faq)
- [十、已知限制](#十已知限制)
- [十一、版本说明](#十一版本说明)
- [十二、开源协议](#十二开源协议)
- [十三、贡献指南](#十三贡献指南)
- [十四、免责声明](#十四免责声明)

---

## 一、功能总览

| # | 标签页 | 功能 |
|---|---|---|
| 1 | 图片转换 | 批量转换 PNG / JPG / ICO / WEBP / BMP / GIF，可调质量、宽高、保持宽高比，带预览与日志 |
| 2 | UUID 生成 | 生成 v1 / v3 / v4 / v5 UUID，可选命名空间、名称、数量、大写、连字符 |
| 3 | 密码生成 | 生成随机密码（长度 4–32、可勾选字符集、可忽略易混字符、带用途备注） |
| 4 | 历史密码 | 查看 / 复制 / 删除历史生成的密码（本地 JSON 持久化） |
| 5 | JSON 工具 | 格式化、压缩、校验、转 YAML、转 CSV |
| 6 | Base64 | 文字 ⇄ Base64、图片 → Base64、Base64 → 图片 |
| 7 | 摩斯电码 | 文字 ⇄ 摩斯电码（字母间空格，单词间 `/`） |
| 8 | 快速下载 | 输入 http/https 网址直接下载，自动记录下载历史 |
| 9 | 凯撒密码 | 按字母表位移加密 / 解密 |
| 10 | UTF-8 | 文字 ⇄ UTF-8 字节序列（`0xNN` 十六进制） |
| 11 | Unicode | 文字 ⇄ Unicode 转义（`\uXXXX` / `\UXXXXXXXX` / `U+XXXX`） |
| 12 | 颜色代码 | RGB 调色，实时预览并输出 HEX / RGB / HSL，支持随机与反查 |
| 13 | 音乐盒 | 播放 `music` 目录中的音乐，并可用 ffmpeg 转换音频格式 |
| 14 | 电脑加速 | 清空回收站 / 临时文件 / Windows 更新缓存 / INetCache，重载资源管理器 |

通用交互：

- 底部状态栏显示操作结果，4 秒后自动恢复为「就绪」
- 生成类页面**单击结果行即复制**到剪贴板
- 窗口默认 1080×700，会按系统 DPI 缩放，字体自动适配（Windows 使用微软雅黑 UI）
- 窗口标题显示 `简单的工具箱 v1.0`（见[版本说明](#十一版本说明)）

---

## 二、快速开始

### 方式 A：直接运行 exe

1. 下载 / 复制 `toolbox1.0.1.exe`
2. 双击运行即可，**无需安装 Python**
3. 首次运行时，程序会在 **exe 所在目录**自动创建 `music/` 目录
   （`downloads/`、`password_history.json`、`download_history.json` 会在实际用到时创建）

> 建议把 exe 放在一个独立文件夹里再运行，方便管理 `music/`、下载文件和两个历史记录 JSON。
> 如需音频转格式，把 `ffmpeg.exe` 放在 exe 同目录（详见下一节）。
>
> 提示：PyInstaller 打包的程序偶尔会被杀毒软件误报，如不放心可参考
> [方式 B](#方式-b从源码运行) 自行运行或构建。

### 方式 B：从源码运行

```bash
# 1. 安装依赖（必需 + 可选）
pip install -r requirements.txt

# 2. 启动
python toolbox1.1.py
```

环境要求：

- Python **3.9 及以上**（开发与打包环境为 64 位 Python 3.14）
- 需要 `tkinter`：Windows 官方 Python 安装包默认自带；部分精简版 / Linux 发行版需要单独安装
  （Debian/Ubuntu：`sudo apt install python3-tk`）

---

## 三、依赖与外部程序

| 依赖 | 是否必需 | 用途 | 缺失时的表现 |
|---|---|---|---|
| Python 标准库（tkinter、ctypes、urllib…） | 必需 | 界面与全部基础功能 | 无法运行 |
| [Pillow](https://pypi.org/project/Pillow/)（`PIL`） | **必需** | 图片转换、预览 | 启动即报错（`import` 位于文件顶部） |
| [pygame](https://pypi.org/project/pygame/) | 可选 | 音乐盒播放 | 音乐盒显示「未安装 pygame，播放功能不可用」，其余功能正常 |
| [PyYAML](https://pypi.org/project/PyYAML/) | 可选 | JSON → YAML | 点击「转 YAML」提示需要安装 pyyaml |
| **ffmpeg** | 可选 | 音乐盒「音乐转格式」 | 提示「未找到 ffmpeg，请将 ffmpeg.exe 放到本程序同目录或加入系统 PATH」 |

安装可选依赖：

```bash
pip install pygame pyyaml
```

准备 ffmpeg（任选其一）：

- 把 `ffmpeg.exe` 放到程序（exe 或 .py）所在目录 —— 程序会优先在当前目录查找
- 或把 ffmpeg 加入系统 `PATH`

> 说明：打包好的 `toolbox1.0.1.exe` 内已包含 Pillow 与 pygame，
> **音乐播放开箱可用**；只有「音乐转格式」仍需外部 `ffmpeg.exe`。

---

## 四、各标签页使用说明

### 1. 图片转换

- 支持格式：**PNG / JPG / ICO / WEBP / BMP / GIF**
- 添加图片后可多选、移除选中、清空；列表显示文件大小，右侧显示预览（最长边 440×280）
- 输出设置：
  - **质量** 10–100（仅对 JPG / WEBP 生效，默认 92）
  - **宽度 / 高度**（px）：两者都填写时生效；勾选「保持宽高比」时按比例缩放（`thumbnail`），
    取消勾选则强制拉伸到指定尺寸
  - **快捷分辨率**：16×16 / 64×64 / 128×128 / 256×256，可一键「清除」
  - **输出目录**：留空则输出到每张图片各自的所在目录
- 细节：
  - 自动按 EXIF 方向旋转图片（手机照片不会躺倒）
  - ICO 输出会补成正方形；未指定宽高时输出 16/24/32/48/64/128/256 多尺寸图标
  - JPG 输出会把透明背景填充为白色
  - 输出文件重名时自动追加 `_1`、`_2`…，不会覆盖已有文件
  - 底部日志逐条显示 `✓ 成功` / `✗ 失败`，结束后弹出成功与失败数量

### 2. UUID 生成

- 版本：**v4（随机）/ v1（时间戳）/ v3（MD5）/ v5（SHA-1）**
- 命名空间：DNS / URL / OID / X500（仅 v3、v5 使用）
- 名称：v3 / v5 的输入名，默认 `hello`，留空时按 `toolbox` 计算
- 数量：1–1000（超出自动截断）
- 选项：**大写**、**保留连字符**
- 单击结果行即复制该条；也可「复制全部」「清空」

### 3. 密码生成

- 长度：4–32（滑块，上限为程序常量 `PASSWORD_MAX_LENGTH = 32`）
- 数量：1–500
- 字符集：数字 `0-9`、小写 `a-z`、大写 `A-Z`、符号 `!@#$...`
  （至少要勾选一种，否则提示错误）
- **忽略字符**：逐字符剔除，适合排除 `0O1lI` 这类易混字符
- **每类字符至少出现一次**：勾选后保证每个已选字符集都至少出现一个字符（长度不足时自动跳过该约束）
- **用途**：备注本次生成用途（如「GitHub」），会一并写入历史记录
- 随机源使用 `random.SystemRandom()`（系统级密码学随机源）
- **生成结果会自动写入历史记录**，无需手动保存

### 4. 历史密码

- 表格列：时间 / 用途 / 密码，最新的在最下方
- **单击密码列即复制**该条密码
- 支持「复制选中」「删除选中」「刷新」「清空全部」（删除与清空均需二次确认）
- 数据保存在程序目录的 `password_history.json`

### 5. JSON 工具

| 按钮 | 行为 |
|---|---|
| 格式化 | 解析后以 2 空格缩进输出，中文不转义（`ensure_ascii=False`） |
| 压缩 | 输出紧凑 JSON（`separators=(",", ":")`），中文不转义 |
| 校验 | 合法输出「JSON 合法 ✓」，非法输出具体错误信息 |
| 转 YAML | 需要 `pyyaml`，输出保留中文、不排序键、不使用行内流式风格 |
| 转 CSV | 顶层须为对象或数组；数组元素须为对象；表头取所有对象键的并集 |

错误信息会直接显示在「输出」框中，方便定位问题。

### 6. Base64

- **文字 → Base64 / Base64 → 文字**：按 UTF-8 编解码
- **图片 → Base64**：选择图片文件，输出 Base64 字符串
- **Base64 → 图片**：粘贴 Base64（**支持 `data:image/png;base64,` 前缀**），选择保存位置与文件名
- 其他：复制输出、清空

### 7. 摩斯电码

- 文字 → 摩斯：字母之间用空格分隔，单词之间用 ` / ` 分隔
- 摩斯 → 文字：按 `/` 分单词、按空格分字母
- 支持 `A–Z`、`0–9` 及常用标点（`.,?'!/()&:;=+-_"$@`）
- 无法识别的字符会输出 `?` 作为占位，字母大小写不敏感

### 8. 快速下载

- 输入 `http://` 或 `https://` 开头的网址，选择保存目录（默认程序目录下的 `downloads/`）
- 保存文件名取自 URL 路径，无扩展名时补 `.bin`，重名自动追加序号
- 下载记录表格列：时间 / 网址 / 文件名 / 保存位置
- 记录操作：**双击或点击「打开文件位置」**在资源管理器中定位文件、复制网址、删除选中、刷新、清空记录
- 记录保存在程序目录的 `download_history.json`

> 注意：当前实现是「一次性读入内存再写盘」的同步下载，**没有进度条**，
> 下载大文件时界面会短暂无响应，且失败没有断点续传。

### 9. 凯撒密码

- 输入位移量后点击「加密」或「解密」
- 只对英文字母 `A–Z` / `a–z` 循环位移，数字、中文、符号原样保留
- 解密相当于反向位移，可逆

### 10. UTF-8

- **文字 → UTF-8**：输出形如 `0xE4 0xBD 0xA0` 的十六进制字节序列（空格分隔）
- **UTF-8 → 文字**：可容忍逗号、反斜杠转义和多余空格，按 UTF-8 解码
- 其他：复制输出、清空

### 11. Unicode

- **文字 → Unicode**：默认输出 `\uXXXX`（BMP 外字符输出 `\UXXXXXXXX`）；
  勾选「使用 U+ 格式」后输出 `U+XXXX` / `U+XXXXX`
- **Unicode → 文字**：兼容 `\uXXXX`、`\UXXXXXXXX`、`U+XXXX` 三种写法，可混用并按空格 / 逗号分隔
- 其他：复制输出、清空

### 12. 颜色代码

- 左侧 R / G / B 三个滑块（0–255）配合输入框实时调色，也可直接输入数值回车
- 右侧实时显示预览色块（自动按亮度切换黑 / 白文字）
- 输出四行代码：`HEX`、`rgb(r, g, b)`、`r, g, b`、`hsl(h, s%, l%)`，每行可单独复制
- 「随机颜色」、「应用 HEX」、手动输入 HEX 反查均可
- 「复制全部」一次性复制四行

### 13. 音乐盒

- **music 目录**：程序目录下的 `music/`（自动创建），可通过「打开文件夹」直接打开
- 识别扩展名：`.mp3 .wav .ogg .flac .m4a .aac .mid .midi .wma .opus`
- 播放控制：播放（或双击列表项）、暂停/继续、停止、上一首、下一首、音量 0–100%
- 一曲播完自动播放下一首
- 依赖 pygame 与系统音频设备，缺失时页面顶部会给出红色提示
- **音乐转格式**：选择源文件 → 选择输出格式（`mp3 / wav / ogg / flac / m4a / aac`）→ 输出目录
  （默认 `music/`）→ 开始转换，依赖外部 ffmpeg

### 14. 电脑加速

每个清理项都提供「刷新信息」查看当前占用，清理前**均需二次确认**，
占用中的文件会被跳过并在日志中记录，不会因为单个文件失败而中断。

| 功能 | 说明 |
|---|---|
| 回收站 | 通过 `SHQueryRecycleBin` 统计项目数与占用；`SHEmptyRecycleBin` 清空（隐藏确认框与进度条） |
| 临时文件 | 默认 `%TEMP%`，可手动改路径；逐项删除，被占用则跳过并计数 |
| Windows 更新缓存 | `%SystemRoot%\SoftwareDistribution\Download` |
| INetCache | `%LOCALAPPDATA%\Microsoft\Windows\INetCache` |
| 重载资源管理器 | `taskkill /F /IM explorer.exe` 后重新启动，用于修复任务栏 / 桌面卡死 |

> 该页面依赖 Windows 系统接口（`ctypes.windll`），**仅在 Windows 上可用**；
> 清理更新缓存等目录可能需要相应权限，失败原因会写入页面日志。

---

## 五、数据文件与目录

程序（无论 exe 还是 .py）**始终以自身所在目录**作为工作目录，运行时可能产生：

| 路径 | 创建时机 | 内容 |
|---|---|---|
| `music/` | 启动时自动创建 | 音乐盒曲库；也是音频转格式默认输出目录 |
| `downloads/` | 首次使用快速下载时 | 默认下载保存目录 |
| `password_history.json` | 首次生成密码时 | `[{"time","purpose","password"}, …]` |
| `download_history.json` | 首次下载成功时 | `[{"time","url","file","path"}, …]` |
| `icon.ico` | 随程序一起分发 | 窗口图标（打包时作为内置资源读取） |

打包成单文件 exe 后，程序会把内置资源解压到临时目录（`sys._MEIPASS`），
但 `music/`、两个历史 JSON、`downloads/` 一律读写 **exe 所在目录**，不会随临时目录丢失。

---

## 六、源码结构

`toolbox1.1.py` 为单文件程序，结构如下（按文件顺序）：

```
toolbox1.1.py
├── 顶部常量与工具函数
│   ├── APP_NAME / APP_VERSION          # 程序名与版本号
│   ├── _resource_path / _app_dir       # 兼容 PyInstaller 的资源与工作目录
│   ├── _enable_dpi_awareness / _get_dpi_scale / _setup_fonts
│   ├── IMAGE_FORMATS / ICO_SIZES / RESOLUTION_PRESETS
│   ├── convert_image()                 # 图片格式转换（含 EXIF 旋转、ICO 多尺寸）
│   ├── generate_uuids() / generate_passwords()
│   ├── json_to_csv() / json_to_yaml()
│   ├── text_to_morse() / morse_to_text()
│   ├── caesar_shift_text()
│   ├── text_to_utf8_bytes() / utf8_bytes_to_text()
│   ├── text_to_unicode_escaped() / unicode_escaped_to_text()
│   ├── rgb_to_hex / hex_to_rgb / rgb_to_hsl / random_hex_color
│   ├── get_recycle_info / empty_recycle_bin / restart_explorer
│   ├── clear_dir_contents / clear_temp_dir / dir_usage
│   ├── find_ffmpeg / convert_audio / list_music_files
│   └── download_file()
├── 数据持久化
│   ├── class PasswordStore             # password_history.json 读写
│   └── class DownloadStore             # download_history.json 读写
├── 界面页面（每个标签页一个 ttk.Frame 子类）
│   ├── ImagePage      （图片转换）      ├── MorsePage     （摩斯电码）
│   ├── UuidPage       （UUID 生成）     ├── DownloadPage  （快速下载）
│   ├── PasswordPage   （密码生成）      ├── CaesarPage    （凯撒密码）
│   ├── HistoryPage    （历史密码）      ├── Utf8Page      （UTF-8）
│   ├── JsonPage       （JSON 工具）     ├── UnicodePage   （Unicode）
│   ├── Base64Page     （Base64）        ├── ColorPage     （颜色代码）
│   │                                    ├── MusicPage     （音乐盒）
│   │                                    └── SpeedUpPage   （电脑加速）
└── class App(tk.Tk)                    # 主窗口：Notebook 装配 14 个页面、状态栏、关闭清理
    └── main()
```

界面与逻辑写在同一文件里，便于「拷贝单个 .py 就能跑」；如需二次开发，
建议把 `class *Page` 拆分到独立模块，共用工具函数抽到 `utils.py`。

---

## 七、从源码打包 exe

使用 [PyInstaller](https://pyinstaller.org/) 打包为**单文件、无控制台**的 exe：

```bash
pip install pyinstaller
pyinstaller toolbox1.1.spec
```

`toolbox1.1.spec` 的关键配置：

| 配置 | 值 | 说明 |
|---|---|---|
| 入口脚本 | `toolbox1.1.py` | 单文件源码 |
| `datas` | `('icon.ico', '.')` | 图标打进包里，运行时从 `sys._MEIPASS` 读取 |
| `name` | `toolbox1.1` | 产物名，可自行改为 `toolbox1.0.1` |
| `console` | `False` | 不显示黑色控制台窗口 |
| `upx` | `True` | 启用 UPX 压缩（需系统已安装 UPX，否则自动跳过） |
| `icon` | `icon.ico` | exe 文件图标 |

产物位于 `dist/toolbox1.1.exe`。发布时建议：

1. 把 exe 重命名为带版本号的名字（如 `toolbox1.0.1.exe`）
2. 如需音频转格式，把 `ffmpeg.exe` 与 exe 一起分发
3. **不要**打包自己的 `password_history.json` / `download_history.json`（含个人数据）
4. 可另建一个空的 `music/` 目录一起分发

打包目录示例：

```
toolbox1.0.1/
├── toolbox1.0.1.exe     # 主程序（单文件，内已含 Pillow + pygame）
├── ffmpeg.exe           # 可选：音乐转格式
├── icon.ico             # 可选：程序图标
└── music/               # 可选：曲库目录
```

---

## 八、安全与隐私提示

- **历史密码为明文存储**：`password_history.json` 使用 UTF-8 明文保存所有生成过的密码，
  请勿在公用 / 共享电脑上保存重要密码，不需要时可在「历史密码」页一键清空。
- **下载记录包含完整本地路径**：`download_history.json` 会记录文件保存位置，分享截图前请注意。
- **清理操作不可恢复**：清空回收站、临时文件、更新缓存、INetCache 均为永久删除，
  程序已提供二次确认；请在操作前确认没有需要保留的文件。
- **需要管理员权限的场景**：清空 `SoftwareDistribution\Download`、重载资源管理器等操作
  在权限不足时会失败，失败原因会显示在该页日志中；必要时请以管理员身份运行。
- **下载功能不做校验**：`快速下载` 只支持 http/https 直链，不校验签名 / 哈希，
  且没有断点续传，请自行确认来源可信。
- **程序不联网**：除「快速下载」按你输入的网址发起请求外，程序不会主动连接任何服务器，
  也不会上传任何数据。

---

## 九、常见问题（FAQ）

**Q：双击 exe 没反应 / 杀毒软件报毒？**
A：PyInstaller 打包的程序（尤其是单文件 + UPX）被误报是常见现象。可以从源码运行：
`pip install pillow pygame && python toolbox1.1.py`，或自行用 spec 重新打包。

**Q：音乐盒提示「未安装 pygame」？**
A：源码运行时执行 `pip install pygame`。官方发布的 `toolbox1.0.1.exe` 已内置 pygame。

**Q：音乐盒提示「音频设备初始化失败」？**
A：系统音频驱动异常或没有可用输出设备，检查声卡驱动 / 远程桌面音频设置后重试。

**Q：点「开始转换」（音乐转格式）提示找不到 ffmpeg？**
A：把 `ffmpeg.exe` 放到程序同目录，或把 ffmpeg 加入系统 `PATH`。

**Q：下载大文件时界面卡住？**
A：当前为同步下载，没有进度显示；大文件建议改用浏览器或下载工具。

**Q：清理临时文件时提示「跳过 N 项」？**
A：这些文件正被其他程序占用（Windows 常见现象），属于正常保护行为，重启后再清理即可。

**Q：为什么「电脑加速」在非 Windows 系统上不能用？**
A：该页依赖 `SHQueryRecycleBin`、`SHEmptyRecycleBin`、`explorer.exe` 等 Windows 专有接口，已做平台判断。

**Q：转换后的图片在哪里？**
A：填了「输出目录」就放在那里，留空则与源图片同目录；重名会自动加 `_1`。

**Q：为什么 exe 叫 toolbox1.0.1，源码却叫 toolbox1.1.py？**
A：历史命名遗留，见下一节。

---

## 十、已知限制

- 界面为同步执行：图片批量转换、音频转换、文件下载期间界面不会更新进度，大任务会有卡顿感
- 音频播放仅支持 pygame 能解码的格式（`.mp3 .wav .ogg .flac`），其余格式需先用 ffmpeg 转换
- 「音乐转格式」不支持批量队列，一次一个文件
- 密码长度上限硬编码为 32（`PASSWORD_MAX_LENGTH`）
- JSON → YAML 依赖第三方 `pyyaml`，未安装时会直接提示
- ICO 输出统一转为正方形并居中，不做多图层保留
- 「电脑加速」为 Windows 专有功能，其它平台该页不可用
- 没有配置文件：所有参数都在界面上临时设置，关闭程序后不保留（历史记录除外）

---

## 十一、版本说明

当前目录中的版本标识存在历史遗留，为方便发布建议统一：

| 位置 | 当前值 | 说明 |
|---|---|---|
| 发布 exe | `toolbox1.0.1.exe` | 对外分发使用的文件名 |
| 源码文件 | `toolbox1.1.py` | 与 `toolbox1.1.spec`、`build/toolbox1.1/` 对应 |
| 程序内标题 | `简单的工具箱 v1.0` | 源码常量 `APP_VERSION = "1.0"` |

发布新版本时建议：修改 `APP_VERSION`，同步源码文件名、spec 中的 `name` 与 exe 文件名，
并在 Release 说明中记录改动。

---

## 十二、开源协议

本项目采用 **MIT License**，完整协议文本见仓库根目录的 [LICENSE](LICENSE)。

```
Copyright (c) 2026 NIHAO
```

简单来说：任何人都可以免费使用、复制、修改、合并、发布、分发、再授权甚至出售本软件的副本，
包括商用与闭源修改；唯一的要求是在副本或实质部分中保留上述版权声明与许可声明。
本软件按「原样」提供，不附带任何明示或暗示的担保。

### 关于 FFmpeg

- 本程序**不附带 FFmpeg**：音频转格式功能只是以独立进程方式调用系统 / 用户自备的
  `ffmpeg.exe`（`subprocess`），**没有链接 FFmpeg 的任何库**，因此不构成本项目的衍生部分，
  本项目的 MIT 协议与 FFmpeg 的许可互不影响。
- FFmpeg 由 FFmpeg 项目按其自身许可协议提供（默认构建为 LGPL v2.1+，
  启用 `--enable-gpl` 的构建如含 libx264 的版本则为 GPL v2+），
  详见 <https://ffmpeg.org/legal.html>。
- 请**不要**把 `ffmpeg.exe` 提交进本仓库，也不要直接放进发布包
  （仓库的 `.gitignore` 已排除）。如确需随包分发，请自行履行 FFmpeg 的许可义务：
  附上许可证文本、提供与二进制完全对应的源码，并注明构建方式。
- 使用本程序转换音视频时，请同时留意 H.264 / H.265 / AAC 等格式可能涉及的**专利**问题
  （专利与版权是两回事；个人自用通常无需担心，商业分发建议先咨询专业人士）。

---

## 十三、贡献指南

欢迎提交 Issue 与 Pull Request：

1. Fork 本仓库并从 `main` 新建分支（如 `feat/xxx`、`fix/xxx`）
2. 保持单文件入口可运行：改动后请分别验证 `python toolbox1.1.py` 与打包后的 exe
3. 代码风格：PEP 8、4 空格缩进、函数与关键逻辑写中文注释
4. 不要提交 `password_history.json`、`download_history.json`、`music/`、`build/`、`dist/`
5. 提交 PR 时说明：改了什么、为什么改、如何验证（最好附截图）

---

## 十四、免责声明

本软件为个人学习与日常使用而编写的免费工具，按「原样」提供，不附带任何明示或暗示的担保。
使用「电脑加速」中的清理功能、重载资源管理器等功能可能造成数据不可恢复或系统短暂异常，
请在使用前自行评估风险并做好备份。因使用本软件造成的任何损失，作者不承担责任。
