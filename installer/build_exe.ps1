# 打包安装程序为单文件 exe（PyInstaller）
# 用法： powershell -ExecutionPolicy Bypass -File build_exe.ps1
# 依赖： Python 3.12+，并已安装 requirements.txt 中的 Pillow、pyinstaller
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here

# 定位 Python：优先环境变量 PYTHON_BIN，其次本地 .venv，最后 PATH 中的 python / py
$pyCmd = $null
$pyArgs = @()
if ($env:PYTHON_BIN) {
    $pyCmd = $env:PYTHON_BIN
} elseif (Test-Path (Join-Path $here ".venv\Scripts\python.exe")) {
    $pyCmd = Join-Path $here ".venv\Scripts\python.exe"
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $pyCmd = "python"
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $pyCmd = "py"
    $pyArgs = @("-3")
} else {
    throw "未找到 Python。请安装 Python 3.12+ 并加入 PATH，或设置环境变量 PYTHON_BIN。"
}

& $pyCmd @pyArgs -c "import PIL, PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "缺少依赖。请在当前环境执行： $pyCmd -m pip install -r requirements.txt"
}

# 1) 生成图标与离线化页面（index_src.html -> index.html）
& $pyCmd @pyArgs (Join-Path $here "prepare_assets.py")
if ($LASTEXITCODE -ne 0) { throw "prepare_assets.py 失败" }

# 2) PyInstaller 打包
$args = @(
    "-m", "PyInstaller",
    "--noconfirm", "--clean", "--onefile", "--windowed", "--runtime-tmpdir", ".",
    "--name", "ChemLevelSetup",
    "--icon", "src\app.ico",
    "--version-file", "src\version_info.txt",
    "--add-data", "app;app",
    "--add-data", "src\app.ico;.",
    "--add-data", "src\logo_64.png;.",
    "--add-data", "src\logo_128.png;.",
    "installer.py"
)
& $pyCmd @pyArgs @args
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 打包失败" }

# 3) 输出中文文件名（版本号与 src/version_info.txt、installer.py 保持一致）
$out = Join-Path $here "dist\化工水平评测系统-安装程序-v2.1.exe"
if (Test-Path $out) { Remove-Item $out -Force }
Move-Item (Join-Path $here "dist\ChemLevelSetup.exe") $out -Force
Write-Host "构建完成: $out" -ForegroundColor Green
Get-Item $out | Select-Object FullName, @{n='MB';e={[math]::Round($_.Length/1MB,2)}}, LastWriteTime | Format-List
