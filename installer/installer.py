# -*- coding: utf-8 -*-
"""
化工水平评测系统 —— 安装向导

用法：
    安装程序.exe                       图形界面安装
    安装程序.exe --silent [--dir 目录]  静默安装（无界面，供测试/批处理）
    安装程序.exe --uninstall 目录       卸载（由安装目录中的“卸载.exe”调用）

打包：见 build_exe.ps1（PyInstaller --onefile --windowed）
"""
import os
import sys
import base64
import ctypes
import shutil
import stat
import subprocess
import threading
import traceback

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_NAME = "化工水平评测系统"
APP_ID = "ChemLevelEvaluator"
APP_VERSION = "2.1.0"
APP_GENERATION = "第二代"
PUBLISHER = "湖北公信安全科技有限公司"
DEFAULT_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Programs", APP_NAME
)
APP_EXE = "化工水平评测系统-安装程序.exe"
CREATE_NO_WINDOW = 0x08000000


class InstallError(Exception):
    """可读的安装错误（直接展示给用户）。"""


def is_writable_dir(path):
    """检查目标目录是否可创建且可写，返回 (ok, 原因)。"""
    try:
        os.makedirs(path, exist_ok=True)
    except Exception as e:
        return False, "无法创建目录：%s" % e
    probe = os.path.join(path, ".chem_write_probe.tmp")
    try:
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return True, ""
    except Exception as e:
        return False, "目录不可写：%s" % e


def safe_copy(src, dst):
    """覆盖式复制：处理只读属性、被占用与权限不足，失败时给出可读提示。"""
    try:
        os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    except Exception as e:
        raise InstallError("无法创建目录：%s\n%s" % (os.path.dirname(dst), e))
    try:
        if os.path.exists(dst):
            try:
                os.chmod(dst, stat.S_IWRITE | stat.S_IREAD)
            except Exception:
                pass
            try:
                os.remove(dst)
            except Exception:
                pass  # 删不掉就尝试直接覆盖
        shutil.copy2(src, dst)
    except PermissionError as e:
        raise InstallError(
            "没有权限写入文件：\n    %s\n\n"
            "常见原因：\n"
            "· 该文件正被浏览器或其它程序占用（请先关闭页面/程序）\n"
            "· 目标目录受安全软件或系统策略保护\n"
            "· 安装程序没有运行在当前用户的正常权限下\n\n"
            "请更换安装位置或关闭占用程序后重试。\n（%s）" % (dst, e)
        )
    except Exception as e:
        raise InstallError("复制文件失败：\n    %s\n%s" % (dst, e))


# v2.1 相对 v1.0 的更新要点（显示在安装向导首屏）
CHANGELOG = [
    "指标体系按 T/CPCIF 00XX—20XX 表 1 统一：6 个一级指标、25 个二级指标",
    "打分页显示标准「主要描述」，可对照条目逐项评分",
    "评估报告排版升级：封面、页眉页脚、分页与图表处理更规范",
    "使用说明书与系统内容同步更新（V2.1）",
    "安装向导新增旧版本检测，支持原地覆盖升级",
]


def detect_installed():
    """读取已安装版本，返回 (版本号, 安装目录)；未安装则 (None, None)。"""
    import winreg

    key_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\%s" % APP_ID
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            try:
                version = winreg.QueryValueEx(key, "DisplayVersion")[0]
            except OSError:
                version = None
            try:
                location = winreg.QueryValueEx(key, "InstallLocation")[0]
            except OSError:
                location = None
            return version, location
    except OSError:
        return None, None


def _log_warning(message):
    """记录不影响安装结果的告警，便于排查。"""
    try:
        path = os.path.join(os.environ.get("TEMP") or ".", "chem_install.log")
        with open(path, "a", encoding="utf-8") as f:
            f.write(message.rstrip() + "\n")
    except Exception:
        pass


# ---------------------------------------------------------------- 基础工具
def resource(*parts):
    """打包后（onefile）从解包目录取资源，开发时取脚本同级目录（图标在 src 下）。"""
    packed = hasattr(sys, "_MEIPASS")
    base = sys._MEIPASS if packed else os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(base, *parts)
    if not packed and not os.path.exists(path):
        alt = os.path.join(base, "src", *parts)
        if os.path.exists(alt):
            return alt
    return path


def known_folder(csidl, fallback):
    buf = ctypes.create_unicode_buffer(260)
    try:
        ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf)
        if buf.value:
            return buf.value
    except Exception:
        pass
    return fallback


def desktop_dir():
    return known_folder(0x0010, os.path.join(os.path.expanduser("~"), "Desktop"))


def start_menu_programs_dir():
    return known_folder(
        0x000B,
        os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs"),
    )


def make_shortcut(lnk_path, target, workdir, icon_path, description):
    """用系统自带 WScript.Shell 创建 .lnk（无需第三方库）。

    通过 -EncodedCommand 传递脚本，避免中文/引号在命令行参数里被破坏。
    """
    def q(value):
        return str(value).replace("'", "''")

    script = (
        "$ws = New-Object -ComObject WScript.Shell;"
        "$s = $ws.CreateShortcut('%s');"
        "$s.TargetPath = '%s';"
        "$s.WorkingDirectory = '%s';"
        "$s.IconLocation = '%s';"
        "$s.Description = '%s';"
        "$s.Save()"
    ) % (q(lnk_path), q(target), q(workdir), q(icon_path), q(description))
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
        check=True,
        creationflags=CREATE_NO_WINDOW,
    )


def write_registry(install_dir, icon_path):
    import winreg

    uninstall_exe = os.path.join(install_dir, "卸载.exe")
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\%s" % APP_ID
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_WRITE) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, icon_path)
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, install_dir)
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, '"%s" --uninstall "%s"'
                          % (uninstall_exe, install_dir))
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)


def remove_registry():
    import winreg

    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER,
                         r"Software\Microsoft\Windows\CurrentVersion\Uninstall\%s" % APP_ID)
    except FileNotFoundError:
        pass


# ---------------------------------------------------------------- 安装逻辑
def collect_files(app_src):
    files = []
    for dirpath, _dirnames, filenames in os.walk(app_src):
        for name in filenames:
            files.append(os.path.join(dirpath, name))
    return files


def install(install_dir, make_desktop=True, make_start_menu=True, progress=None):
    """执行安装，progress(fraction, message) 用于界面进度。"""
    app_src = resource("app")
    # index_src.html 只是打包用的源文件，不安装
    files = [f for f in collect_files(app_src) if os.path.basename(f) != "index_src.html"]
    total = len(files) + 6
    done = 0

    def step(msg):
        nonlocal done
        done += 1
        if progress:
            progress(min(done / total, 1.0), msg)

    ok, reason = is_writable_dir(install_dir)
    if not ok:
        raise InstallError("安装位置不可写：\n    %s\n\n%s\n\n请选择其他安装位置后再试。" % (install_dir, reason))

    for src in files:
        rel = os.path.relpath(src, app_src)
        dst = os.path.join(install_dir, rel)
        safe_copy(src, dst)
        step("正在复制 %s" % rel if len(rel) < 48 else "正在复制程序文件…")

    icon_path = os.path.join(install_dir, "app.ico")
    safe_copy(resource("app.ico"), icon_path)
    step("正在写入图标…")

    index_html = os.path.join(install_dir, "index.html")
    shortcut_target = index_html

    # 安装目录内放一份“卸载.exe”，供控制面板/开始菜单卸载
    try:
        shutil.copy2(sys.executable, os.path.join(install_dir, "卸载.exe"))
    except Exception:
        pass
    step("正在准备卸载程序…")

    desktop_lnk = os.path.join(desktop_dir(), "%s.lnk" % APP_NAME)
    if make_desktop:
        try:
            make_shortcut(desktop_lnk, shortcut_target, install_dir, icon_path,
                          "%s - 化工园区应急能力综合评估" % APP_NAME)
            step("正在创建桌面快捷方式…")
        except Exception:
            # 个别环境（受控文件夹访问、权限策略）可能拦截快捷方式写入，不中断安装
            _log_warning("创建桌面快捷方式失败：%s" % traceback.format_exc())
            step("桌面快捷方式创建失败（已跳过）")
    else:
        step("跳过桌面快捷方式")

    if make_start_menu:
        menu_lnk = os.path.join(start_menu_programs_dir(), "%s.lnk" % APP_NAME)
        try:
            os.makedirs(os.path.dirname(menu_lnk), exist_ok=True)
            make_shortcut(menu_lnk, shortcut_target, install_dir, icon_path,
                          "%s - 化工园区应急能力综合评估" % APP_NAME)
            step("正在创建开始菜单快捷方式…")
        except Exception:
            _log_warning("创建开始菜单快捷方式失败：%s" % traceback.format_exc())
            step("开始菜单快捷方式创建失败（已跳过）")
    else:
        step("跳过开始菜单快捷方式")

    try:
        write_registry(install_dir, icon_path)
        step("正在注册卸载信息…")
    except Exception:
        _log_warning("写入卸载注册表项失败：%s" % traceback.format_exc())
        step("卸载信息写入失败（已跳过）")

    step("安装完成")
    return index_html


def uninstall(install_dir):
    """删除快捷方式、注册表与安装目录（自身延迟删除）。"""
    icon_path = os.path.join(install_dir, "app.ico")
    for lnk in (
        os.path.join(desktop_dir(), "%s.lnk" % APP_NAME),
        os.path.join(start_menu_programs_dir(), "%s.lnk" % APP_NAME),
    ):
        try:
            os.remove(lnk)
        except FileNotFoundError:
            pass
    remove_registry()

    # 删除除自身外的全部内容，再由 cmd 延迟删除自身与目录
    self_exe = os.path.abspath(sys.executable)
    for name in os.listdir(install_dir):
        path = os.path.join(install_dir, name)
        if os.path.abspath(path).lower() == self_exe.lower():
            continue
        try:
            if os.path.isdir(path):
                shutil.rmtree(path, ignore_errors=True)
            else:
                os.remove(path)
        except Exception:
            pass

    cmd = 'ping -n 2 127.0.0.1 >nul & del /f /q "%s" & rmdir /s /q "%s"' % (self_exe, install_dir)
    subprocess.Popen(["cmd", "/c", cmd], creationflags=CREATE_NO_WINDOW)


# ---------------------------------------------------------------- 界面
class Wizard(tk.Tk):
    BG = "#f1f5f9"
    CARD = "#ffffff"
    ACCENT = "#2563eb"
    TEXT = "#0f172a"
    MUTED = "#64748b"

    def __init__(self):
        super().__init__()
        self.title("%s 安装向导" % APP_NAME)
        self.configure(bg=self.BG)
        self.resizable(False, False)
        self.geometry("640x520")
        try:
            self.iconbitmap(resource("app.ico"))
        except Exception:
            pass

        # 检测旧版本，决定「升级安装」还是「全新安装」
        self.installed_version, installed_dir = detect_installed()
        self.is_upgrade = bool(self.installed_version)
        start_dir = DEFAULT_DIR
        if installed_dir and os.path.isdir(installed_dir):
            start_dir = installed_dir
        self.mode_text = ("升级安装：%s → %s（%s）" % (self.installed_version, APP_VERSION, APP_GENERATION)
                          if self.is_upgrade
                          else "全新安装：%s（%s）" % (APP_VERSION, APP_GENERATION))

        self.install_dir = tk.StringVar(value=start_dir)
        self.make_desktop = tk.BooleanVar(value=True)
        self.make_start_menu = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value="")
        self.progress_value = tk.DoubleVar(value=0.0)
        self.launch_after = tk.BooleanVar(value=True)
        self.installed_index = None
        self._queue = None

        self._build_header()
        self.body = tk.Frame(self, bg=self.BG)
        self.body.pack(fill="both", expand=True, padx=28, pady=(0, 8))
        self._build_footer()

        self.pages = {}
        for name, builder in (("welcome", self._page_welcome),
                              ("path", self._page_path),
                              ("progress", self._page_progress),
                              ("done", self._page_done)):
            frame = tk.Frame(self.body, bg=self.BG)
            frame.place(relwidth=1, relheight=1)
            self.pages[name] = frame
            builder(frame)

        self.show("welcome")
        self.bind("<Return>", lambda e: self._on_enter())

    # ---------------- 通用构件
    def _build_header(self):
        head = tk.Frame(self, bg=self.BG)
        head.pack(fill="x", padx=28, pady=(22, 10))
        try:
            self._logo = tk.PhotoImage(file=resource("logo_64.png"))
            tk.Label(head, image=self._logo, bg=self.BG).pack(side="left", padx=(0, 14))
        except Exception:
            pass
        box = tk.Frame(head, bg=self.BG)
        box.pack(side="left", fill="x", expand=True)
        tk.Label(box, text=APP_NAME, bg=self.BG, fg=self.TEXT,
                 font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w")
        tk.Label(box, text="版本 %s（%s）   ·   %s" % (APP_VERSION, APP_GENERATION, PUBLISHER),
                 bg=self.BG, fg=self.MUTED, font=("Microsoft YaHei UI", 9)).pack(anchor="w", pady=(2, 0))

    def _build_footer(self):
        foot = tk.Frame(self, bg=self.BG)
        foot.pack(fill="x", padx=28, pady=14)
        self.btn_cancel = tk.Button(foot, text="取消", width=10, command=self.destroy,
                                    font=("Microsoft YaHei UI", 9))
        self.btn_cancel.pack(side="right")
        self.btn_next = tk.Button(foot, text="下一步 >", width=12, command=self._on_next,
                                  bg=self.ACCENT, fg="white", relief="flat",
                                  activebackground="#1d4ed8", activeforeground="white",
                                  font=("Microsoft YaHei UI", 9, "bold"))
        self.btn_next.pack(side="right", padx=(0, 10))
        self.btn_back = tk.Button(foot, text="< 上一步", width=10, command=self._on_back,
                                  font=("Microsoft YaHei UI", 9))

    def card(self, parent, **kw):
        frame = tk.Frame(parent, bg=self.CARD, highlightbackground="#e2e8f0",
                         highlightthickness=1, **kw)
        return frame

    def show(self, name):
        self.current = name
        for key, frame in self.pages.items():
            if key == name:
                frame.lift()
        self.btn_back.pack_forget()
        if name == "welcome":
            self.btn_next.config(text="下一步 >", state="normal", command=self._on_next)
            self.btn_cancel.config(text="取消", state="normal")
        elif name == "path":
            self.btn_back.pack(side="right", padx=(0, 10))
            self.btn_next.config(text="开始安装", state="normal", command=self._on_next)
            self.btn_cancel.config(text="取消", state="normal")
        elif name == "progress":
            self.btn_next.config(text="安装中…", state="disabled")
            self.btn_cancel.config(state="disabled")
        elif name == "done":
            self.btn_next.config(text="完成", state="normal", command=self._on_next)
            self.btn_cancel.config(text="关闭", state="normal")

    # ---------------- 页面
    def _page_welcome(self, p):
        card = self.card(p)
        card.pack(fill="both", expand=True)
        tk.Label(card, text="欢迎使用 %s 安装向导" % APP_NAME, bg=self.CARD, fg=self.TEXT,
                 font=("Microsoft YaHei UI", 12, "bold")).pack(anchor="w", padx=20, pady=(20, 6))
        tk.Label(card, text=self.mode_text, bg=self.CARD, fg="#1d4ed8",
                 font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", padx=20, pady=(0, 8))
        text = (
            "本向导将把「%s」%s到您的电脑，并自动创建桌面快捷方式。\n"
            "系统功能：项目与人员配置、AHP 指标权重、二级指标多人员打分、"
            "模糊综合评价与报告导出。\n"
            "程序安装在当前用户目录，无需管理员权限。"
        ) % (APP_NAME, "升级" if self.is_upgrade else "安装")
        tk.Label(card, text=text, bg=self.CARD, fg=self.TEXT, justify="left",
                 font=("Microsoft YaHei UI", 9), wraplength=540).pack(anchor="w", padx=20)

        tk.Label(card, text="本次更新要点", bg=self.CARD, fg=self.TEXT,
                 font=("Microsoft YaHei UI", 9, "bold")).pack(anchor="w", padx=20, pady=(12, 2))
        for item in CHANGELOG:
            tk.Label(card, text="· " + item, bg=self.CARD, fg=self.MUTED, justify="left",
                     anchor="w", wraplength=540,
                     font=("Microsoft YaHei UI", 8)).pack(anchor="w", padx=26)

    def _page_path(self, p):
        card = self.card(p)
        card.pack(fill="both", expand=True)
        tk.Label(card, text="选择安装位置", bg=self.CARD, fg=self.TEXT,
                 font=("Microsoft YaHei UI", 12, "bold")).pack(anchor="w", padx=20, pady=(20, 4))
        tk.Label(card, text=self.mode_text, bg=self.CARD, fg=self.MUTED,
                 font=("Microsoft YaHei UI", 9)).pack(anchor="w", padx=20, pady=(0, 10))
        row = tk.Frame(card, bg=self.CARD)
        row.pack(fill="x", padx=20)
        entry = tk.Entry(row, textvariable=self.install_dir, font=("Microsoft YaHei UI", 9),
                         relief="solid", bd=1)
        entry.pack(side="left", fill="x", expand=True, ipady=4)
        tk.Button(row, text="浏览…", command=self._browse, font=("Microsoft YaHei UI", 9),
                  width=8).pack(side="left", padx=(8, 0))
        self.path_hint = tk.Label(card, text="", bg=self.CARD, fg=self.MUTED,
                                  font=("Microsoft YaHei UI", 8), anchor="w", justify="left")
        self.path_hint.pack(anchor="w", fill="x", padx=20, pady=(4, 0))
        tk.Label(card, text="桌面快捷方式名称：%s" % APP_NAME, bg=self.CARD, fg=self.MUTED,
                 font=("Microsoft YaHei UI", 9)).pack(anchor="w", padx=20, pady=(14, 4))
        tk.Checkbutton(card, text="在桌面创建快捷方式", variable=self.make_desktop,
                       bg=self.CARD, fg=self.TEXT, activebackground=self.CARD,
                       font=("Microsoft YaHei UI", 9)).pack(anchor="w", padx=18)
        tk.Checkbutton(card, text="在开始菜单创建快捷方式", variable=self.make_start_menu,
                       bg=self.CARD, fg=self.TEXT, activebackground=self.CARD,
                       font=("Microsoft YaHei UI", 9)).pack(anchor="w", padx=18)

    def _page_progress(self, p):
        card = self.card(p)
        card.pack(fill="both", expand=True)
        tk.Label(card, text="正在安装…", bg=self.CARD, fg=self.TEXT,
                 font=("Microsoft YaHei UI", 12, "bold")).pack(anchor="w", padx=20, pady=(22, 14))
        self.bar = tk.Canvas(card, height=10, bg="#e2e8f0", highlightthickness=0)
        self.bar.pack(fill="x", padx=20)
        self._bar_fill = self.bar.create_rectangle(0, 0, 0, 10, fill=self.ACCENT, width=0)
        self.bar.bind("<Configure>", lambda e: self._draw_bar())
        tk.Label(card, textvariable=self.status, bg=self.CARD, fg=self.MUTED,
                 font=("Microsoft YaHei UI", 9)).pack(anchor="w", padx=20, pady=(12, 0))

    def _page_done(self, p):
        card = self.card(p)
        card.pack(fill="both", expand=True)
        tk.Label(card, text="安装完成", bg=self.CARD, fg="#047857",
                 font=("Microsoft YaHei UI", 12, "bold")).pack(anchor="w", padx=20, pady=(22, 10))
        self.done_title = card.winfo_children()[-1]
        self.done_text = tk.Label(card, text="", bg=self.CARD, fg=self.TEXT, justify="left",
                                  font=("Microsoft YaHei UI", 9), wraplength=520)
        self.done_text.pack(anchor="w", padx=20)
        tk.Checkbutton(card, text="完成后打开 %s" % APP_NAME, variable=self.launch_after,
                       bg=self.CARD, fg=self.TEXT, activebackground=self.CARD,
                       font=("Microsoft YaHei UI", 9)).pack(anchor="w", padx=18, pady=(16, 0))

    # ---------------- 交互
    def _draw_bar(self):
        width = self.bar.winfo_width()
        value = max(0.0, min(1.0, self.progress_value.get()))
        self.bar.coords(self._bar_fill, 0, 0, width * value, 10)

    def _check_path(self):
        """检查当前填写的安装位置，返回 (ok, 说明) 并更新提示文字。"""
        target = (self.install_dir.get() or "").strip().strip('"')
        if not target:
            return False, "请填写或选择安装位置"
        target = os.path.normpath(target)
        ok, reason = is_writable_dir(target)
        if ok:
            self.path_hint.config(text="✓ 该位置可写，可以安装", fg="#047857")
        else:
            self.path_hint.config(text="✗ " + reason + "（可点「浏览…」换一个位置）", fg="#b91c1c")
        return ok, reason

    def _browse(self):
        from tkinter import filedialog
        chosen = filedialog.askdirectory(title="选择安装位置",
                                         initialdir=self.install_dir.get() or DEFAULT_DIR)
        if chosen:
            self.install_dir.set(os.path.normpath(chosen))
            self._check_path()

    def _on_enter(self):
        if self.current in ("welcome", "done"):
            self._on_next()

    def _on_next(self):
        if self.current == "welcome":
            self.show("path")
            self.after(50, self._check_path)
        elif self.current == "path":
            from tkinter import messagebox
            target = (self.install_dir.get() or "").strip().strip('"')
            if not target:
                messagebox.showwarning("提示", "请选择安装位置。")
                return
            target = os.path.normpath(target)
            self.install_dir.set(target)
            ok, reason = self._check_path()
            if not ok:
                choice = messagebox.askyesnocancel(
                    "安装位置不可写",
                    "无法写入下列位置：\n    %s\n\n%s\n\n"
                    "可能原因：\n"
                    "· 安装程序是从聊天窗口 / 工具环境等受限环境启动的，"
                    "这类环境下只能写入特定目录\n"
                    "· 该目录被安全软件保护，或文件正被其它程序占用\n\n"
                    "请选择：\n"
                    "「是」= 重新选择安装位置\n"
                    "「否」= 改用默认位置：\n         %s\n"
                    "「取消」= 返回，不安装\n\n"
                    "提示：正常安装请在「文件资源管理器」中双击本安装包运行。"
                    % (target, reason, DEFAULT_DIR))
                if choice is None:
                    return
                if choice:
                    self._browse()
                else:
                    self.install_dir.set(DEFAULT_DIR)
                    self._check_path()
                return
            self.progress_value.set(0.0)
            self.status.set("准备安装…")
            self.show("progress")
            self.after(120, self._start_install)
        elif self.current == "done":
            if self.launch_after.get() and self.installed_index:
                try:
                    os.startfile(self.installed_index)
                except Exception:
                    pass
            self.destroy()

    def _on_back(self):
        if self.current == "path":
            self.show("welcome")

    def _start_install(self):
        target = self.install_dir.get()
        make_desktop = self.make_desktop.get()
        make_start = self.make_start_menu.get()

        def worker():
            try:
                index = install(target, make_desktop, make_start,
                                progress=lambda frac, msg: self.after(0, self._update_progress, frac, msg))
                self.after(0, self._install_ok, index)
            except Exception:
                err = traceback.format_exc()
                self.after(0, self._install_failed, err)

        threading.Thread(target=worker, daemon=True).start()

    def _update_progress(self, frac, msg):
        self.progress_value.set(frac)
        self.status.set(msg)
        self._draw_bar()

    def _install_ok(self, index):
        self.installed_index = index
        self.progress_value.set(1.0)
        self._draw_bar()
        lines = [
            "版本 %s（%s）%s成功。" % (APP_VERSION, APP_GENERATION,
                                       "升级" if self.is_upgrade else "安装"),
            "",
            "程序位置：",
            "    " + self.install_dir.get(),
            "",
        ]
        if self.make_desktop.get():
            lines.append("桌面快捷方式：%s" % APP_NAME)
        if self.make_start_menu.get():
            lines.append("开始菜单快捷方式：%s" % APP_NAME)
        self.done_text.config(text="\n".join(lines))
        self.done_title.config(text="升级完成" if self.is_upgrade else "安装完成")
        self.show("done")

    def _install_failed(self, tb):
        from tkinter import messagebox
        log_path = os.path.join(os.environ.get("TEMP") or ".", "chem_install_error.log")
        try:
            with open(log_path, "w", encoding="utf-8") as f:
                f.write(tb)
        except Exception:
            pass

        detail = ""
        if "InstallError:" in tb:
            part = tb.split("InstallError:", 1)[1]
            keep = []
            for line in part.splitlines():
                s = line.strip()
                if s.startswith("File ") or s.startswith("Traceback") or s.startswith("During handling"):
                    continue
                keep.append(line)
            detail = "\n".join(keep).strip()
        if not detail:
            lines = [l for l in str(tb).strip().splitlines() if l.strip()]
            detail = lines[-1] if lines else "未知错误"

        self.status.set("安装失败")
        self.btn_next.config(state="normal")
        self.btn_cancel.config(state="normal")
        messagebox.showerror(
            "安装失败",
            "安装没有完成。\n\n%s\n\n"
            "常见原因：\n"
            "· 目标目录没有写入权限\n"
            "· 文件正被浏览器或其它程序占用\n"
            "· 安装程序没有运行在当前用户的正常权限下"
            "（例如从受限/沙箱环境启动）\n\n"
            "建议：关闭占用程序后重试，或点「确定」返回上一步更换安装位置。\n\n"
            "详细信息：%s" % (detail, log_path))
        self.show("path")
        self.after(50, self._check_path)


# ---------------------------------------------------------------- 入口
def main():
    argv = [a for a in sys.argv[1:]]

    def arg_value(flag, default=None):
        if flag in argv:
            idx = argv.index(flag)
            if idx + 1 < len(argv):
                return argv[idx + 1]
        return default

    if "--selftest" in argv:
        # 自检：验证 tkinter / 图标 / 中文字体等 GUI 依赖是否随安装包正常解包
        try:
            probe = tk.Tk()
            probe.withdraw()
            probe.update()
            info = ["tk=%s" % tk.TkVersion, "tcl=%s" % probe.tk.call("info", "patchlevel")]
            try:
                ico = resource("app.ico")
                info.append("ico=%s exists=%s" % (ico, os.path.exists(ico)))
            except Exception as e:
                info.append("ico error: %s" % e)
            try:
                img = tk.PhotoImage(file=resource("logo_64.png"))
                info.append("logo=%dx%d" % (img.width(), img.height()))
            except Exception as e:
                info.append("logo error: %s" % e)
            w = Wizard()
            w.update()
            info.append("wizard=%s" % w.title())
            w.destroy()
            probe.destroy()
            print("SELFTEST OK: " + " | ".join(info))
            return 0
        except Exception:
            print("SELFTEST FAILED:\n" + traceback.format_exc())
            return 1

    if "--uninstall" in argv:
        target = arg_value("--uninstall") or DEFAULT_DIR
        try:
            uninstall(target)
        except Exception:
            pass
        ctypes.windll.user32.MessageBoxW(None, "已卸载 %s，安装目录正在删除。" % APP_NAME,
                                         APP_NAME, 0x40)
        return 0

    if "--silent" in argv:
        explicit = arg_value("--dir")
        if explicit:
            target = os.path.normpath(explicit)
        else:
            _ver, installed_dir = detect_installed()
            target = installed_dir if (installed_dir and os.path.isdir(installed_dir)) else DEFAULT_DIR
            target = os.path.normpath(target)
        try:
            install(target, make_desktop=True, make_start_menu=True)
            return 0
        except Exception:
            try:
                log_path = os.path.join(os.environ.get("TEMP") or ".", "chem_install_error.log")
                with open(log_path, "w", encoding="utf-8") as f:
                    f.write(traceback.format_exc())
            except Exception:
                pass
            return 1

    app = Wizard()
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
