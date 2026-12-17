# 化工园区应急能力综合评估系统（V2.1）

> 湖北公信安全科技有限公司 · 化工水平评测系统

基于 **AHP 层次分析法 + 模糊综合评价法（FCE）** 的化工园区应急能力综合评估工具。系统以单页面 Web 应用实现，内置离线运行所需全部前端依赖，可直接用浏览器打开，也可通过 Windows 安装向导安装为桌面应用。

![系统主界面](docs/系统界面截图.png)

## ✨ 功能特性

- **四步评估向导**
  1. 项目与人员配置（项目名称、目标园区、评估日期、组长、参评人数）
  2. 一级 + 二级指标权重设置（AHP · 多人输入，Saaty 1-9 标度，自动计算 λmax / CI / RI / CR 并校验一致性）
  3. 二级指标多人员模糊打分（S5–S1 五级评价，支持切换评估人员、一键填充示例评分）
  4. 评估结果与报告（综合得分、模糊隶属度向量、雷达图、指标明细表、结论与改进建议）
- **标准指标体系**：依据《化工园区应急能力综合评估指南》，共 6 个一级指标、25 个二级指标，包含各指标主要描述
- **Word 打分表互通**：支持下载空白 Word 打分表、导入填好的 Word 打分表
- **本地保存与恢复**：自动草稿 + 命名保存/载入/删除（保存在浏览器本地存储中）
- **报告打印 / 导出 PDF**：带公司 Logo 封面、页眉页脚、章节标题、雷达图与评分明细，可直接打印或另存为 PDF
- **完全离线**：Tailwind CSS、Chart.js、Font Awesome、JSZip、XLSX 等依赖均已离线化到 `assets/`
- **Windows 安装向导**：单文件 exe，自动创建桌面与开始菜单快捷方式，支持静默安装 / 卸载

## 🚀 快速开始

### 方式一：直接用浏览器打开

下载或克隆本仓库后，直接用 Chrome / Edge 打开根目录的 [`index.html`](index.html) 即可使用，无需服务器或联网。

### 方式二：运行 Windows 安装程序

运行 [`release/化工水平评测系统-安装程序-v2.1.exe`](release/化工水平评测系统-安装程序-v2.1.exe)，按向导选择安装目录即可。安装程序会：

- 解压完整程序与离线资源到所选目录
- 在桌面和开始菜单创建快捷方式
- 写入卸载信息（可在“应用和功能”或安装目录的“卸载”中卸载）

默认安装目录：`%LOCALAPPDATA%\Programs\化工水平评测系统`

## 📁 目录结构

```text
chem-eval-system/
├─ index.html                          # 离线版主程序（可直接打开）
├─ assets/                             # 离线前端依赖
│  ├─ tailwind.js
│  ├─ chart.umd.js
│  ├─ jszip.min.js
│  ├─ xlsx.full.min.js
│  └─ fontawesome/                     # Font Awesome CSS + webfonts
├─ release/
│  └─ 化工水平评测系统-安装程序-v2.1.exe   # Windows 安装程序（单文件）
├─ installer/                          # 安装向导源码与构建脚本
│  ├─ installer.py                     # tkinter 安装/卸载向导
│  ├─ prepare_assets.py                # 生成图标 + HTML 离线化
│  ├─ fetch_assets.js                  # 下载前端依赖（可选，需 Node.js 18+）
│  ├─ build_exe.ps1                    # PyInstaller 打包脚本
│  ├─ requirements.txt                 # Pillow + PyInstaller
│  ├─ app/
│  │  ├─ index_src.html                # 使用 CDN 的源版 HTML
│  │  ├─ index.html                    # 离线化后的 HTML
│  │  └─ assets/                       # 随安装包分发的离线资源
│  └─ src/                             # 应用图标、向导图标、版本信息
└─ docs/                               # 说明书、评估报告、打分表模板、参考指南
```

## 📚 文档

- [化工水平评测系统-使用说明书.docx](docs/化工水平评测系统-使用说明书.docx)
- [化工园区应急能力综合评估报告.pdf](docs/化工园区应急能力综合评估报告.pdf)
- [打分表.docx](docs/打分表.docx) —— Word 打分表模板
- [化工园区应急能力综合评估指南 (1).pdf](docs/化工园区应急能力综合评估指南%20(1).pdf) —— 指标与评价依据
- [公司Logo.jpg](docs/公司Logo.jpg)

## 🛠️ 从源码构建 exe

环境要求（Windows）：

- Python 3.12+
- Pillow、PyInstaller（见 `installer/requirements.txt`）
- Node.js 18+（可选；仅在需要重新抓取前端依赖时使用 `node fetch_assets.js`，仓库已内置所需资源）

```powershell
cd installer
python -m pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File build_exe.ps1
```

构建产物：`installer/dist/化工水平评测系统-安装程序-v2.1.exe`。需要发布到仓库时，将其复制到 `release/`。

> 提示：`build_exe.ps1` 会依次运行 `prepare_assets.py`（根据 `app/index_src.html`、图标资源生成 `app/index.html` 和 ico/png）和 PyInstaller。如需修改页面源码，请编辑 `installer/app/index_src.html`，再执行构建脚本同步离线版；根目录 `index.html` 与 `installer/app/index.html` 保持一致。

安装程序也支持命令行：

```text
化工水平评测系统-安装程序-v2.1.exe                     图形界面安装
化工水平评测系统-安装程序-v2.1.exe --silent [--dir 目录] 静默安装
化工水平评测系统-安装程序-v2.1.exe --uninstall 目录      卸载
化工水平评测系统-安装程序-v2.1.exe --selftest           自检
```

## 📝 说明

- 命名保存与自动草稿保存在当前浏览器的 `localStorage` 中，不会上传到网络；更换浏览器或清除站点数据会丢失。
- 页面字体优先使用 Google Fonts 的 Inter；无网络时自动回退到系统字体，不影响功能。
- 报告 PDF 通过浏览器打印功能生成（第 4 步“打印 / 导出 PDF 报告”），打印时自动排版为 A4 报告版式。
- 版本号：`2.1.0`（页脚标识 `V2.1`）。
