# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 NIHAO

import base64
import ctypes
import csv
import io
import json
import os
import random
import shutil
import string
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import uuid
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog, messagebox
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageOps, ImageTk

try:
    import pygame
    HAS_PYGAME = True
except ImportError:
    HAS_PYGAME = False

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

APP_NAME = "简单的工具箱"
APP_VERSION = "1.0"


def _resource_path(name: str) -> str:
    """内置资源路径（打包后从临时解压目录读取）。"""
    base = getattr(sys, "_MEIPASS", None)
    if base is None:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, name)


def _app_dir() -> str:
    """exe / py 文件所在目录（打包后是 exe 目录，不是临时解压目录）。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = _app_dir()
ICON_PATH = _resource_path("icon.ico")
HISTORY_PATH = os.path.join(BASE_DIR, "password_history.json")
DOWNLOAD_HISTORY_PATH = os.path.join(BASE_DIR, "download_history.json")
MUSIC_DIR = os.path.join(BASE_DIR, "music")

AUDIO_EXTS = (".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac",
              ".mid", ".midi", ".wma", ".opus")
PLAYABLE_EXTS = (".mp3", ".wav", ".ogg", ".flac")
CONVERT_FORMATS = ["mp3", "wav", "ogg", "flac", "m4a", "aac"]


def _ensure_music_dir() -> str:
    try:
        os.makedirs(MUSIC_DIR, exist_ok=True)
    except Exception as e:
        try:
            print(f"创建 music 目录失败：{e}")
        except Exception:
            pass
    return MUSIC_DIR


def _init_pygame_mixer() -> bool:
    if not HAS_PYGAME:
        return False
    try:
        pygame.mixer.init()
        return True
    except Exception:
        return False


def _set_app_user_model_id() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "toolbox.app.v1.0"
        )
    except Exception:
        pass


_set_app_user_model_id()

try:
    RESAMPLE = Image.Resampling.LANCZOS
except AttributeError:
    RESAMPLE = Image.LANCZOS


def _enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    for awareness in (2, 1):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(awareness)
            return
        except Exception:
            continue
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _get_dpi_scale() -> float:
    if sys.platform != "win32":
        return 1.0
    try:
        return ctypes.windll.user32.GetDpiForSystem() / 96.0
    except Exception:
        pass
    try:
        hdc = ctypes.windll.user32.GetDC(0)
        dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)
        ctypes.windll.user32.ReleaseDC(0, hdc)
        return dpi / 96.0 if dpi else 1.0
    except Exception:
        return 1.0


_enable_dpi_awareness()


def _setup_fonts(root: tk.Misc, scale: float) -> None:
    if sys.platform == "win32":
        family = "Microsoft YaHei UI"
    elif sys.platform == "darwin":
        family = "PingFang SC"
    else:
        family = "Noto Sans CJK SC"

    base = 10

    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont",
                 "TkHeadingFont", "TkTooltipFont", "TkCaptionFont",
                 "TkSmallCaptionFont", "TkIconFont"):
        try:
            f = tkfont.nametofont(name)
            f.configure(family=family, size=base)
        except Exception:
            continue

    try:
        mono = tkfont.nametofont("TkFixedFont")
        mono.configure(
            family=("Consolas" if sys.platform == "win32" else "Menlo"),
            size=base,
        )
    except Exception:
        pass


IMAGE_FORMATS: Dict[str, str] = {
    "PNG":  ".png",
    "JPG":  ".jpg",
    "ICO":  ".ico",
    "WEBP": ".webp",
    "BMP":  ".bmp",
    "GIF":  ".gif",
}

RESOLUTION_PRESETS = [16, 64, 128, 256]

ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]

MORSE_MAP = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".",
    "F": "..-.", "G": "--.", "H": "....", "I": "..", "J": ".---",
    "K": "-.-", "L": ".-..", "M": "--", "N": "-.", "O": "---",
    "P": ".--.", "Q": "--.-", "R": ".-.", "S": "...", "T": "-",
    "U": "..-", "V": "...-", "W": ".--", "X": "-..-", "Y": "-.--",
    "Z": "--..",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
    "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.",
    ".": ".-.-.-", ",": "--..--", "?": "..--..", "'": ".----.",
    "!": "-.-.--", "/": "-..-.", "(": "-.--.", ")": "-.--.-",
    "&": ".-...", ":": "---...", ";": "-.-.-.", "=": "-...-",
    "+": ".-.-.", "-": "-....-", "_": "..--.-", '"': ".-..-.",
    "$": "...-..-", "@": ".--.-.",
}
MORSE_REVERSE = {v: k for k, v in MORSE_MAP.items()}

PASSWORD_MAX_LENGTH = 32

SYMBOL_POOL = "!@#$%^&*()-_=+[]{};:,.<>?/~"


def _unique_path(folder: str, stem: str, ext: str) -> str:
    path = os.path.join(folder, stem + ext)
    i = 1
    while os.path.exists(path):
        path = os.path.join(folder, f"{stem}_{i}{ext}")
        i += 1
    return path


def convert_image(
    src: str,
    out_dir: str,
    fmt: str,
    size: Optional[Tuple[int, int]] = None,
    keep_ratio: bool = True,
    quality: int = 92,
) -> str:
    fmt = fmt.upper()
    if fmt not in IMAGE_FORMATS:
        raise ValueError(f"不支持的格式: {fmt}")

    os.makedirs(out_dir, exist_ok=True)

    with Image.open(src) as im:
        img = ImageOps.exif_transpose(im)

        if size and size[0] > 0 and size[1] > 0:
            if keep_ratio:
                img.thumbnail(size, RESAMPLE)
            else:
                img = img.resize(size, RESAMPLE)

        stem = os.path.splitext(os.path.basename(src))[0]
        out_path = _unique_path(out_dir, stem, IMAGE_FORMATS[fmt])

        if fmt == "JPG":
            if img.mode in ("RGBA", "LA", "P"):
                img = img.convert("RGBA")
                bg = Image.new("RGB", img.size, (255, 255, 255))
                bg.paste(img, mask=img.split()[-1])
                img = bg
            else:
                img = img.convert("RGB")
            img.save(out_path, "JPEG", quality=quality, optimize=True, progressive=True)

        elif fmt == "ICO":
            img = img.convert("RGBA")
            w, h = img.size
            side = max(w, h)
            square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            square.paste(img, ((side - w) // 2, (side - h) // 2), img)
            if size:
                square.save(out_path, "ICO")
            else:
                square.save(out_path, "ICO", sizes=ICO_SIZES)

        elif fmt == "PNG":
            img.save(out_path, "PNG", optimize=True)

        elif fmt == "WEBP":
            img.save(out_path, "WEBP", quality=quality)

        elif fmt == "BMP":
            img.convert("RGB").save(out_path, "BMP")

        elif fmt == "GIF":
            img.convert("P", palette=Image.ADAPTIVE).save(out_path, "GIF")

    return out_path


UUID_NAMESPACES = {
    "DNS":  uuid.NAMESPACE_DNS,
    "URL":  uuid.NAMESPACE_URL,
    "OID":  uuid.NAMESPACE_OID,
    "X500": uuid.NAMESPACE_X500,
}


def generate_uuids(
    version: int = 4,
    count: int = 1,
    namespace: str = "DNS",
    name: str = "",
    uppercase: bool = False,
    with_hyphen: bool = True,
) -> List[str]:
    ns = UUID_NAMESPACES.get(namespace.upper(), uuid.NAMESPACE_DNS)
    result: List[str] = []
    for _ in range(max(1, count)):
        if version == 1:
            u = uuid.uuid1()
        elif version == 3:
            u = uuid.uuid3(ns, name or "toolbox")
        elif version == 5:
            u = uuid.uuid5(ns, name or "toolbox")
        else:
            u = uuid.uuid4()
        s = str(u)
        if not with_hyphen:
            s = s.replace("-", "")
        if uppercase:
            s = s.upper()
        result.append(s)
    return result


def generate_passwords(
    length: int = 16,
    count: int = 1,
    use_digits: bool = True,
    use_lower: bool = True,
    use_upper: bool = True,
    use_symbols: bool = False,
    exclude: str = "",
    require_each: bool = True,
) -> List[str]:
    groups: List[str] = []
    if use_digits:
        groups.append(string.digits)
    if use_lower:
        groups.append(string.ascii_lowercase)
    if use_upper:
        groups.append(string.ascii_uppercase)
    if use_symbols:
        groups.append(SYMBOL_POOL)

    if not groups:
        raise ValueError("至少要勾选一种字符类型")

    ex = set(exclude or "")
    groups = ["".join(c for c in g if c not in ex) for g in groups]
    groups = [g for g in groups if g]
    if not groups:
        raise ValueError("剔除忽略字符后字符池为空")

    pool = "".join(groups)
    length = max(1, min(PASSWORD_MAX_LENGTH, int(length)))
    rng = random.SystemRandom()

    out: List[str] = []
    for _ in range(max(1, count)):
        chars: List[str] = []
        if require_each and length >= len(groups):
            for g in groups:
                chars.append(rng.choice(g))
        while len(chars) < length:
            chars.append(rng.choice(pool))
        rng.shuffle(chars)
        out.append("".join(chars[:length]))
    return out


def json_to_csv(text: str) -> str:
    data = json.loads(text)
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise ValueError("JSON 顶层必须是对象或数组")
    if not data:
        return ""
    if not all(isinstance(d, dict) for d in data):
        raise ValueError("数组元素必须都是对象")
    fields: List[str] = []
    for d in data:
        for k in d.keys():
            if k not in fields:
                fields.append(k)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    for d in data:
        writer.writerow(d)
    return buf.getvalue()


def json_to_yaml(text: str) -> str:
    if not HAS_YAML:
        raise RuntimeError("需要安装 pyyaml：pip install pyyaml")
    data = json.loads(text)
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False, default_flow_style=False)


def text_to_morse(text: str) -> str:
    words = text.upper().split()
    out_words: List[str] = []
    for w in words:
        letters: List[str] = []
        for ch in w:
            if ch in MORSE_MAP:
                letters.append(MORSE_MAP[ch])
            else:
                letters.append("?")
        out_words.append(" ".join(letters))
    return " / ".join(out_words)


def morse_to_text(code: str) -> str:
    words = code.strip().split("/")
    out_words: List[str] = []
    for w in words:
        letters = w.strip().split()
        buf: List[str] = []
        for l in letters:
            if not l:
                continue
            buf.append(MORSE_REVERSE.get(l, "?"))
        out_words.append("".join(buf))
    return " ".join(out_words)


def _strip_data_uri(s: str) -> str:
    if s.startswith("data:") and "," in s:
        return s.split(",", 1)[1]
    return s


def caesar_shift_text(text: str, shift: int, decrypt: bool = False) -> str:
    if decrypt:
        shift = -shift
    out: List[str] = []
    for ch in text:
        if "a" <= ch <= "z":
            out.append(chr((ord(ch) - 97 + shift) % 26 + 97))
        elif "A" <= ch <= "Z":
            out.append(chr((ord(ch) - 65 + shift) % 26 + 65))
        else:
            out.append(ch)
    return "".join(out)


def text_to_utf8_bytes(text: str) -> str:
    return " ".join("0x{:02X}".format(b) for b in text.encode("utf-8"))


def utf8_bytes_to_text(raw: str) -> str:
    s = raw.strip().replace(",", " ").replace("\\x", " ").replace("0x", " ")
    parts = [p for p in s.split() if p]
    data = bytearray()
    for p in parts:
        data.append(int(p, 16))
    return bytes(data).decode("utf-8")


def text_to_unicode_escaped(text: str, use_u_plus: bool = False) -> str:
    out: List[str] = []
    for ch in text:
        cp = ord(ch)
        if cp > 0xFFFF:
            if use_u_plus:
                out.append("U+{:X}".format(cp))
            else:
                out.append("\\U{:08X}".format(cp))
        else:
            if use_u_plus:
                out.append("U+{:04X}".format(cp))
            else:
                out.append("\\u{:04X}".format(cp))
    return " ".join(out)


def unicode_escaped_to_text(raw: str) -> str:
    s = raw.strip()
    s = s.replace(",", " ").replace("\\u", " ").replace("\\U", " ")
    s = s.replace("U+", " ").replace("u+", " ")
    parts = [p for p in s.split() if p]
    out: List[str] = []
    for p in parts:
        p = p.strip().lstrip("\\uU+")
        if not p:
            continue
        out.append(chr(int(p, 16)))
    return "".join(out)


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(r))),
        max(0, min(255, int(g))),
        max(0, min(255, int(b))),
    )


def hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    s = hex_str.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        raise ValueError("颜色格式应为 #RRGGBB")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def rgb_to_hsl(r: int, g: int, b: int) -> Tuple[float, float, float]:
    r_, g_, b_ = r / 255.0, g / 255.0, b / 255.0
    mx, mn = max(r_, g_, b_), min(r_, g_, b_)
    l = (mx + mn) / 2.0
    if mx == mn:
        h = 0.0
        s = 0.0
    else:
        d = mx - mn
        s = d / (2.0 - mx - mn) if l > 0.5 else d / (mx + mn)
        if mx == r_:
            h = ((g_ - b_) / d + (6 if g_ < b_ else 0)) / 6.0
        elif mx == g_:
            h = ((b_ - r_) / d + 2) / 6.0
        else:
            h = ((r_ - g_) / d + 4) / 6.0
    return (h * 360.0, s * 100.0, l * 100.0)


def random_hex_color() -> str:
    r = random.randint(0, 255)
    g = random.randint(0, 255)
    b = random.randint(0, 255)
    return rgb_to_hex(r, g, b)


def get_temp_dir() -> str:
    return os.environ.get("TEMP") or os.environ.get("TMP") or \
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Temp")


def get_software_distribution_dir() -> str:
    return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                        "SoftwareDistribution", "Download")


def get_inet_cache_dir() -> str:
    local = os.environ.get("LOCALAPPDATA") or ""
    return os.path.join(local, "Microsoft", "Windows", "INetCache")


def get_recycle_info() -> Tuple[int, int]:
    if sys.platform != "win32":
        return (0, 0)
    try:
        import ctypes
        from ctypes import wintypes

        class SHQUERYRBINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("i64Size", ctypes.c_longlong),
                ("i64NumItems", ctypes.c_longlong),
            ]

        info = SHQUERYRBINFO()
        info.cbSize = ctypes.sizeof(SHQUERYRBINFO)
        res = ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info))
        if res != 0:
            return (0, 0)
        return (int(info.i64NumItems), int(info.i64Size))
    except Exception:
        return (0, 0)


def empty_recycle_bin() -> bool:
    if sys.platform != "win32":
        raise RuntimeError("仅支持 Windows")
    flags = 0x00000001 | 0x00000002 | 0x00000004
    res = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, flags)
    return res == 0


def clear_dir_contents(target_dir: str) -> Tuple[int, int, List[str]]:
    if not os.path.isdir(target_dir):
        raise FileNotFoundError(f"目录不存在：{target_dir}")

    ok = 0
    skip = 0
    errors: List[str] = []

    for name in os.listdir(target_dir):
        path = os.path.join(target_dir, name)
        try:
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path, ignore_errors=False)
            else:
                os.remove(path)
            ok += 1
        except PermissionError:
            skip += 1
        except FileNotFoundError:
            continue
        except Exception as e:
            errors.append(f"{name}: {e}")

    return (ok, skip, errors)


def clear_temp_dir() -> Tuple[int, int, List[str]]:
    return clear_dir_contents(get_temp_dir())


def dir_usage(target_dir: str) -> Tuple[int, int]:
    if not os.path.isdir(target_dir):
        return (0, 0)
    total = 0
    files = 0
    for root, _, fs in os.walk(target_dir):
        for f in fs:
            try:
                total += os.path.getsize(os.path.join(root, f))
                files += 1
            except OSError:
                pass
    return (files, total)


def restart_explorer() -> Tuple[bool, str]:
    if sys.platform != "win32":
        return (False, "仅支持 Windows")

    try:
        subprocess.run(
            ["taskkill", "/F", "/IM", "explorer.exe"],
            capture_output=True, creationflags=0x08000000
        )
    except Exception as e:
        return (False, f"结束 explorer.exe 失败：{e}")

    time.sleep(1.5)

    try:
        subprocess.Popen(["explorer.exe"], creationflags=0x08000000)
    except Exception as e:
        return (False, f"启动 explorer.exe 失败：{e}")

    return (True, "资源管理器已重载")


def list_music_files() -> List[str]:
    d = _ensure_music_dir()
    out: List[str] = []
    try:
        for name in os.listdir(d):
            if name.lower().endswith(AUDIO_EXTS):
                out.append(name)
    except Exception:
        pass
    out.sort(key=lambda s: s.lower())
    return out


def find_ffmpeg() -> Optional[str]:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    here = os.path.dirname(os.path.abspath(sys.argv[0]))
    for name in ("ffmpeg.exe", "ffmpeg"):
        p = os.path.join(here, name)
        if os.path.exists(p):
            return p
    return None


def convert_audio(src: str, out_dir: str, fmt: str) -> str:
    fmt = fmt.lower().lstrip(".")
    if fmt not in CONVERT_FORMATS:
        raise ValueError(f"不支持的输出格式：{fmt}")
    os.makedirs(out_dir, exist_ok=True)

    stem = os.path.splitext(os.path.basename(src))[0]
    out_path = _unique_path(out_dir, stem, "." + fmt)

    ffmpeg = find_ffmpeg()
    if ffmpeg:
        cmd = [ffmpeg, "-y", "-i", src, out_path]
        proc = subprocess.run(cmd, capture_output=True, creationflags=0x08000000)
        if proc.returncode != 0:
            raise RuntimeError(
                f"ffmpeg 转换失败：{proc.stderr.decode('utf-8', 'ignore')[:200]}"
            )
        return out_path

    raise RuntimeError(
        "未找到 ffmpeg。\n"
        "请将 ffmpeg.exe 放到本程序同目录，或加入系统 PATH 后重试。"
    )


def download_file(url: str, save_dir: str) -> str:
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("仅支持 http/https 网址")
    os.makedirs(save_dir, exist_ok=True)
    parsed = urllib.parse.urlparse(url)
    filename = os.path.basename(parsed.path) or "download"
    stem, ext = os.path.splitext(filename)
    if not stem:
        stem = "download"
    if not ext:
        ext = ".bin"
    out_path = _unique_path(save_dir, stem, ext)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    with open(out_path, "wb") as f:
        f.write(data)
    return out_path


class PasswordStore:
    def __init__(self, path: str):
        self.path = path
        self.items: List[Dict[str, str]] = []
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                self.items = [
                    {
                        "time": str(d.get("time", "")),
                        "purpose": str(d.get("purpose", "")),
                        "password": str(d.get("password", "")),
                    }
                    for d in data if isinstance(d, dict)
                ]
            else:
                self.items = []
        except Exception:
            self.items = []

    def save(self) -> None:
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.items, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def add_many(self, passwords: List[str], purpose: str) -> None:
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        for pw in passwords:
            self.items.append({"time": ts, "purpose": purpose, "password": pw})
        self.save()

    def remove_indices(self, indices: List[int]) -> None:
        for i in sorted(indices, reverse=True):
            if 0 <= i < len(self.items):
                self.items.pop(i)
        self.save()

    def clear(self) -> None:
        self.items = []
        self.save()


class DownloadStore:
    def __init__(self, path: str):
        self.path = path
        self.items: List[Dict[str, str]] = []
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                self.items = [
                    {
                        "time": str(d.get("time", "")),
                        "url": str(d.get("url", "")),
                        "file": str(d.get("file", "")),
                        "path": str(d.get("path", "")),
                    }
                    for d in data if isinstance(d, dict)
                ]
            else:
                self.items = []
        except Exception:
            self.items = []

    def save(self) -> None:
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.items, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def add(self, url: str, file_name: str, path: str) -> None:
        self.items.append({
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "url": url,
            "file": file_name,
            "path": path,
        })
        self.save()

    def remove_indices(self, indices: List[int]) -> None:
        for i in sorted(indices, reverse=True):
            if 0 <= i < len(self.items):
                self.items.pop(i)
        self.save()

    def clear(self) -> None:
        self.items = []
        self.save()


class ImagePage(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self.files: List[str] = []
        self._preview_img = None
        self._build()

    def _build(self) -> None:
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        left = ttk.Frame(self)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)

        fbox = ttk.LabelFrame(left, text="待转换文件", padding=6)
        fbox.grid(row=0, column=0, sticky="nsew")
        fbox.columnconfigure(0, weight=1)
        fbox.rowconfigure(0, weight=1)

        list_wrap = ttk.Frame(fbox)
        list_wrap.grid(row=0, column=0, sticky="nsew")
        list_wrap.columnconfigure(0, weight=1)
        list_wrap.rowconfigure(0, weight=1)

        self.file_list = tk.Listbox(list_wrap, selectmode=tk.EXTENDED, height=8,
                                    activestyle="none", exportselection=False)
        self.file_list.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(list_wrap, orient="vertical", command=self.file_list.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.file_list.config(yscrollcommand=sb.set)
        self.file_list.bind("<<ListboxSelect>>", self._on_select)

        btns = ttk.Frame(fbox)
        btns.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        ttk.Button(btns, text="添加图片", command=self._pick_files).pack(side="left")
        ttk.Button(btns, text="移除选中", command=self._remove_selected).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="清空", command=self._clear_files).pack(side="left", padx=(6, 0))

        opt = ttk.LabelFrame(left, text="输出设置", padding=6)
        opt.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        opt.columnconfigure(1, weight=1)
        opt.columnconfigure(3, weight=1)

        ttk.Label(opt, text="输出格式:").grid(row=0, column=0, sticky="w", pady=2)
        self.fmt_var = tk.StringVar(value="PNG")
        ttk.Combobox(opt, textvariable=self.fmt_var, values=list(IMAGE_FORMATS.keys()),
                     state="readonly", width=10).grid(row=0, column=1, sticky="w", pady=2)

        ttk.Label(opt, text="质量:").grid(row=0, column=2, sticky="e", padx=(10, 4), pady=2)
        self.quality_var = tk.IntVar(value=92)
        qwrap = ttk.Frame(opt)
        qwrap.grid(row=0, column=3, sticky="ew", pady=2)
        qwrap.columnconfigure(0, weight=1)
        self.quality_scale = ttk.Scale(qwrap, from_=10, to=100,
                                       variable=self.quality_var,
                                       orient="horizontal",
                                       command=self._on_quality)
        self.quality_scale.grid(row=0, column=0, sticky="ew")
        self.quality_label = ttk.Label(qwrap, text="92", width=4)
        self.quality_label.grid(row=0, column=1, padx=(4, 0))

        ttk.Label(opt, text="宽度(px):").grid(row=1, column=0, sticky="w", pady=2)
        self.w_var = tk.StringVar()
        ttk.Entry(opt, textvariable=self.w_var, width=8).grid(row=1, column=1, sticky="w", pady=2)

        ttk.Label(opt, text="高度(px):").grid(row=1, column=2, sticky="e", padx=(10, 4), pady=2)
        self.h_var = tk.StringVar()
        ttk.Entry(opt, textvariable=self.h_var, width=8).grid(row=1, column=3, sticky="w", pady=2)

        preset_box = ttk.Frame(opt)
        preset_box.grid(row=2, column=0, columnspan=4, sticky="w", pady=(4, 2))
        ttk.Label(preset_box, text="快捷分辨率:").pack(side="left")
        for n in RESOLUTION_PRESETS:
            ttk.Button(
                preset_box, text=f"{n}×{n}", width=8,
                command=lambda v=n: self._apply_preset(v),
            ).pack(side="left", padx=(4, 0))
        ttk.Button(preset_box, text="清除", width=6,
                   command=self._clear_preset).pack(side="left", padx=(8, 0))

        self.keep_ratio_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt, text="保持宽高比", variable=self.keep_ratio_var).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(4, 2))

        ttk.Label(opt, text="输出目录:").grid(row=4, column=0, sticky="w", pady=2)
        self.outdir_var = tk.StringVar()
        ttk.Entry(opt, textvariable=self.outdir_var).grid(
            row=4, column=1, columnspan=2, sticky="ew", pady=2)
        ttk.Button(opt, text="浏览…", command=self._pick_outdir).grid(
            row=4, column=3, sticky="e", padx=(4, 0), pady=2)

        ttk.Button(left, text="开始转换", command=self._do_convert).grid(
            row=2, column=0, sticky="ew", pady=(8, 0), ipady=4)

        right = ttk.Frame(self)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)

        pbox = ttk.LabelFrame(right, text="预览", padding=6)
        pbox.grid(row=0, column=0, sticky="nsew")
        pbox.columnconfigure(0, weight=1)
        pbox.rowconfigure(0, weight=1)

        self.preview_label = ttk.Label(pbox, text="选择图片后显示预览",
                                       anchor="center", relief="sunken")
        self.preview_label.grid(row=0, column=0, sticky="nsew")

        lbox = ttk.LabelFrame(right, text="日志", padding=6)
        lbox.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        lbox.columnconfigure(0, weight=1)
        lbox.rowconfigure(0, weight=1)

        self.log_text = tk.Text(lbox, height=8, wrap="word", state="disabled")
        self.log_text.grid(row=0, column=0, sticky="nsew")
        lsb = ttk.Scrollbar(lbox, orient="vertical", command=self.log_text.yview)
        lsb.grid(row=0, column=1, sticky="ns")
        self.log_text.config(yscrollcommand=lsb.set)

    def _on_quality(self, value):
        self.quality_label.config(text=str(int(float(value))))

    def _apply_preset(self, n: int) -> None:
        self.w_var.set(str(n))
        self.h_var.set(str(n))

    def _clear_preset(self) -> None:
        self.w_var.set("")
        self.h_var.set("")

    def _pick_files(self):
        paths = filedialog.askopenfilenames(
            title="选择图片",
            filetypes=[
                ("图片文件", "*.png *.jpg *.jpeg *.ico *.bmp *.webp *.gif"),
                ("所有文件", "*.*"),
            ],
        )
        for p in paths:
            if p not in self.files:
                self.files.append(p)
        self._refresh_files()
        if paths:
            self.file_list.selection_clear(0, "end")
            self.file_list.selection_set("end")
            self._show_preview(self.files[-1])

    def _remove_selected(self):
        sel = list(self.file_list.curselection())
        if not sel or not self.files:
            return
        for i in sorted(sel, reverse=True):
            if 0 <= i < len(self.files):
                self.files.pop(i)
        self._refresh_files()
        if self.files:
            self._show_preview(self.files[-1])
        else:
            self._preview_img = None
            self.preview_label.config(image="", text="选择图片后显示预览")

    def _clear_files(self):
        self.files.clear()
        self._refresh_files()
        self._preview_img = None
        self.preview_label.config(image="", text="选择图片后显示预览")

    def _refresh_files(self):
        self.file_list.delete(0, "end")
        if not self.files:
            return
        for i, f in enumerate(self.files, 1):
            try:
                kb = os.path.getsize(f) / 1024
            except OSError:
                kb = 0
            self.file_list.insert("end", f"{i}. {os.path.basename(f)}  ({kb:.0f} KB)")

    def _on_select(self, event):
        sel = self.file_list.curselection()
        if sel:
            self._show_preview(self.files[sel[0]])

    def _show_preview(self, path: str):
        try:
            with Image.open(path) as im:
                im = ImageOps.exif_transpose(im).convert("RGBA")
                im.thumbnail((440, 280), RESAMPLE)
                self._preview_img = ImageTk.PhotoImage(im)
            self.preview_label.config(image=self._preview_img, text="")
        except Exception as e:
            self._preview_img = None
            self.preview_label.config(image="", text=f"预览失败: {e}")

    def _pick_outdir(self):
        d = filedialog.askdirectory(title="选择输出目录")
        if d:
            self.outdir_var.set(d)

    def _log(self, text: str):
        self.log_text.config(state="normal")
        self.log_text.insert("end", text + "\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def _do_convert(self):
        if not self.files:
            messagebox.showwarning(APP_NAME, "请先添加要转换的图片")
            return

        fmt = self.fmt_var.get()
        quality = int(self.quality_var.get())
        keep_ratio = bool(self.keep_ratio_var.get())
        out_dir_global = self.outdir_var.get().strip()

        size = None
        try:
            w = int(self.w_var.get()) if self.w_var.get().strip() else 0
            h = int(self.h_var.get()) if self.h_var.get().strip() else 0
            if w > 0 and h > 0:
                size = (w, h)
        except ValueError:
            messagebox.showerror(APP_NAME, "宽度/高度必须是整数")
            return

        self._log(f"── 开始转换 → {fmt} ──")
        ok = fail = 0
        for src in list(self.files):
            try:
                out_dir = out_dir_global or os.path.dirname(src) or "."
                out = convert_image(src, out_dir, fmt, size, keep_ratio, quality)
                self._log(f"✓ {os.path.basename(src)}  →  {os.path.basename(out)}")
                ok += 1
            except Exception as e:
                self._log(f"✗ {os.path.basename(src)}  失败: {e}")
                fail += 1
        self._log(f"── 完成: 成功 {ok} / 失败 {fail} ──")
        messagebox.showinfo(APP_NAME, f"转换完成\n成功 {ok} 个，失败 {fail} 个")


class UuidPage(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self._build()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=0)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        cfg = ttk.LabelFrame(self, text="生成参数", padding=10)
        cfg.grid(row=0, column=0, sticky="nsw", padx=(0, 6))
        cfg.columnconfigure(1, weight=1)

        ttk.Label(cfg, text="版本:").grid(row=0, column=0, sticky="w", pady=3)
        self.ver_var = tk.StringVar(value="v4 (随机)")
        ver_cb = ttk.Combobox(cfg, textvariable=self.ver_var, state="readonly", width=14,
                              values=["v4 (随机)", "v1 (时间戳)", "v3 (MD5)", "v5 (SHA-1)"])
        ver_cb.grid(row=0, column=1, sticky="w", pady=3)
        ver_cb.bind("<<ComboboxSelected>>", lambda e: self._on_version_change())

        ttk.Label(cfg, text="数量:").grid(row=1, column=0, sticky="w", pady=3)
        self.count_var = tk.StringVar(value="1")
        ttk.Entry(cfg, textvariable=self.count_var, width=16).grid(
            row=1, column=1, sticky="w", pady=3)

        ttk.Label(cfg, text="命名空间:").grid(row=2, column=0, sticky="w", pady=3)
        self.ns_var = tk.StringVar(value="DNS")
        self.ns_cb = ttk.Combobox(cfg, textvariable=self.ns_var, state="readonly", width=14,
                                  values=list(UUID_NAMESPACES.keys()))
        self.ns_cb.grid(row=2, column=1, sticky="w", pady=3)

        ttk.Label(cfg, text="名称:").grid(row=3, column=0, sticky="w", pady=3)
        self.name_var = tk.StringVar(value="hello")
        self.name_entry = ttk.Entry(cfg, textvariable=self.name_var, width=16)
        self.name_entry.grid(row=3, column=1, sticky="w", pady=3)

        self.upper_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(cfg, text="大写", variable=self.upper_var).grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(8, 2))

        self.hyphen_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(cfg, text="保留连字符", variable=self.hyphen_var).grid(
            row=5, column=0, columnspan=2, sticky="w", pady=2)

        ttk.Button(cfg, text="生成 UUID", command=self._generate).grid(
            row=6, column=0, columnspan=2, sticky="ew", pady=(12, 0), ipady=4)

        self._on_version_change()

        res = ttk.LabelFrame(self, text="生成结果（单击任意行即复制）", padding=6)
        res.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        res.columnconfigure(0, weight=1)
        res.rowconfigure(0, weight=1)

        list_wrap = ttk.Frame(res)
        list_wrap.grid(row=0, column=0, sticky="nsew")
        list_wrap.columnconfigure(0, weight=1)
        list_wrap.rowconfigure(0, weight=1)

        self.out_list = tk.Listbox(
            list_wrap, height=18, font="TkFixedFont", activestyle="none",
            exportselection=False, selectmode=tk.SINGLE,
        )
        self.out_list.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(list_wrap, orient="vertical", command=self.out_list.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.out_list.config(yscrollcommand=sb.set)
        self.out_list.bind("<ButtonRelease-1>", self._on_list_click)

        btns = ttk.Frame(res)
        btns.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(btns, text="复制全部", command=self._copy_all).pack(side="left")
        ttk.Button(btns, text="清空", command=self._clear).pack(side="left", padx=(6, 0))

    def _on_version_change(self):
        need = self.ver_var.get().startswith(("v3", "v5"))
        state = "normal" if need else "disabled"
        self.ns_cb.config(state="readonly" if need else "disabled")
        self.name_entry.config(state=state)

    def _on_list_click(self, event):
        lb = event.widget
        index = lb.nearest(event.y)
        if index < 0 or index >= lb.size():
            return
        bbox = lb.bbox(index)
        if not bbox:
            return
        _, y, _, h = bbox
        if not (y <= event.y <= y + h):
            return
        lb.selection_clear(0, "end")
        lb.selection_set(index)
        value = lb.get(index)
        self.clipboard_clear()
        self.clipboard_append(value)
        self._toast(f"已复制 UUID：{value}")

    def _generate(self):
        ver_map = {"v4": 4, "v1": 1, "v3": 3, "v5": 5}
        ver = ver_map.get(self.ver_var.get()[:2], 4)
        try:
            count = max(1, min(1000, int(self.count_var.get().strip() or "1")))
        except ValueError:
            messagebox.showerror(APP_NAME, "数量必须是整数")
            return
        try:
            results = generate_uuids(
                version=ver,
                count=count,
                namespace=self.ns_var.get(),
                name=self.name_var.get().strip(),
                uppercase=bool(self.upper_var.get()),
                with_hyphen=bool(self.hyphen_var.get()),
            )
        except Exception as e:
            messagebox.showerror(APP_NAME, str(e))
            return

        self.out_list.delete(0, "end")
        for s in results:
            self.out_list.insert("end", s)
        if results:
            self.out_list.selection_set(0)
        self._toast(f"已生成 {len(results)} 个 UUID")

    def _copy_all(self):
        n = self.out_list.size()
        if n == 0:
            return
        values = [self.out_list.get(i) for i in range(n)]
        self.clipboard_clear()
        self.clipboard_append("\n".join(values))
        self._toast(f"已复制 {n} 条 UUID 到剪贴板")

    def _clear(self):
        self.out_list.delete(0, "end")


class PasswordPage(ttk.Frame):
    def __init__(self, master, store: PasswordStore):
        super().__init__(master, padding=10)
        self.store = store
        self._build()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=0)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        cfg = ttk.LabelFrame(self, text="生成规则", padding=10)
        cfg.grid(row=0, column=0, sticky="nsw", padx=(0, 6))
        cfg.columnconfigure(1, weight=1)

        ttk.Label(cfg, text="长度:").grid(row=0, column=0, sticky="w", pady=3)
        lwrap = ttk.Frame(cfg)
        lwrap.grid(row=0, column=1, sticky="ew", pady=3)
        lwrap.columnconfigure(0, weight=1)
        self.len_var = tk.IntVar(value=16)
        self.len_scale = ttk.Scale(lwrap, from_=4, to=PASSWORD_MAX_LENGTH,
                                   variable=self.len_var,
                                   orient="horizontal", command=self._on_len)
        self.len_scale.grid(row=0, column=0, sticky="ew")
        self.len_label = ttk.Label(lwrap, text="16", width=4)
        self.len_label.grid(row=0, column=1, padx=(4, 0))

        ttk.Label(cfg, text="字符集:").grid(row=1, column=0, sticky="nw", pady=(8, 2))

        sw = ttk.Frame(cfg)
        sw.grid(row=1, column=1, sticky="w", pady=(8, 2))
        self.digit_var = tk.BooleanVar(value=True)
        self.lower_var = tk.BooleanVar(value=True)
        self.upper_var = tk.BooleanVar(value=False)
        self.symbol_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(sw, text="数字 0-9", variable=self.digit_var).grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(sw, text="小写 a-z", variable=self.lower_var).grid(row=0, column=1, sticky="w", padx=(10, 0))
        ttk.Checkbutton(sw, text="大写 A-Z", variable=self.upper_var).grid(row=1, column=0, sticky="w")
        ttk.Checkbutton(sw, text="符号 !@#$", variable=self.symbol_var).grid(row=1, column=1, sticky="w", padx=(10, 0))

        ttk.Label(cfg, text="忽略字符:").grid(row=2, column=0, sticky="w", pady=(8, 2))
        self.exclude_var = tk.StringVar()
        ttk.Entry(cfg, textvariable=self.exclude_var, width=18).grid(
            row=2, column=1, sticky="ew", pady=(8, 2))
        ttk.Label(cfg, text="（逐字符剔除，如 0O1lI）", foreground="#888").grid(
            row=3, column=0, columnspan=2, sticky="w")

        ttk.Label(cfg, text="数量:").grid(row=4, column=0, sticky="w", pady=(8, 2))
        self.count_var = tk.StringVar(value="1")
        ttk.Entry(cfg, textvariable=self.count_var, width=18).grid(
            row=4, column=1, sticky="w", pady=(8, 2))

        ttk.Label(cfg, text="用途:").grid(row=5, column=0, sticky="w", pady=(8, 2))
        self.purpose_var = tk.StringVar()
        ttk.Entry(cfg, textvariable=self.purpose_var, width=18).grid(
            row=5, column=1, sticky="ew", pady=(8, 2))
        ttk.Label(cfg, text="（写入历史记录，便于日后查找）", foreground="#888").grid(
            row=6, column=0, columnspan=2, sticky="w")

        self.require_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(cfg, text="每类字符至少出现一次", variable=self.require_var).grid(
            row=7, column=0, columnspan=2, sticky="w", pady=(6, 2))

        ttk.Button(cfg, text="生成密码", command=self._generate).grid(
            row=8, column=0, columnspan=2, sticky="ew", pady=(12, 0), ipady=4)

        res = ttk.LabelFrame(self, text="生成结果（单击任意行即复制）", padding=6)
        res.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        res.columnconfigure(0, weight=1)
        res.rowconfigure(0, weight=1)

        list_wrap = ttk.Frame(res)
        list_wrap.grid(row=0, column=0, sticky="nsew")
        list_wrap.columnconfigure(0, weight=1)
        list_wrap.rowconfigure(0, weight=1)

        self.out_list = tk.Listbox(
            list_wrap, height=18, font="TkFixedFont", activestyle="none",
            exportselection=False, selectmode=tk.SINGLE,
        )
        self.out_list.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(list_wrap, orient="vertical", command=self.out_list.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.out_list.config(yscrollcommand=sb.set)
        self.out_list.bind("<ButtonRelease-1>", self._on_list_click)

        btns = ttk.Frame(res)
        btns.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(btns, text="复制全部", command=self._copy_all).pack(side="left")
        ttk.Button(btns, text="清空", command=self._clear).pack(side="left", padx=(6, 0))

    def _on_len(self, value):
        v = int(float(value))
        if v > PASSWORD_MAX_LENGTH:
            v = PASSWORD_MAX_LENGTH
            self.len_scale.set(v)
        self.len_label.config(text=str(v))

    def _on_list_click(self, event):
        lb = event.widget
        index = lb.nearest(event.y)
        if index < 0 or index >= lb.size():
            return
        bbox = lb.bbox(index)
        if not bbox:
            return
        _, y, _, h = bbox
        if not (y <= event.y <= y + h):
            return
        lb.selection_clear(0, "end")
        lb.selection_set(index)
        value = lb.get(index)
        self.clipboard_clear()
        self.clipboard_append(value)
        self._toast(f"已复制密码：{value}")

    def _generate(self):
        try:
            count = max(1, min(500, int(self.count_var.get().strip() or "1")))
        except ValueError:
            messagebox.showerror(APP_NAME, "数量必须是整数")
            return

        purpose = self.purpose_var.get().strip()

        try:
            pws = generate_passwords(
                length=int(self.len_var.get()),
                count=count,
                use_digits=bool(self.digit_var.get()),
                use_lower=bool(self.lower_var.get()),
                use_upper=bool(self.upper_var.get()),
                use_symbols=bool(self.symbol_var.get()),
                exclude=self.exclude_var.get().strip(),
                require_each=bool(self.require_var.get()),
            )
        except Exception as e:
            messagebox.showerror(APP_NAME, str(e))
            return

        self.out_list.delete(0, "end")
        for s in pws:
            self.out_list.insert("end", s)
        if pws:
            self.out_list.selection_set(0)

        self.store.add_many(pws, purpose)
        self._toast(f"已生成 {len(pws)} 条密码并写入历史")

    def _copy_all(self):
        n = self.out_list.size()
        if n == 0:
            return
        values = [self.out_list.get(i) for i in range(n)]
        self.clipboard_clear()
        self.clipboard_append("\n".join(values))
        self._toast(f"已复制 {n} 条密码到剪贴板")

    def _clear(self):
        self.out_list.delete(0, "end")


class HistoryPage(ttk.Frame):
    def __init__(self, master, store: PasswordStore):
        super().__init__(master, padding=10)
        self.store = store
        self._build()
        self.refresh()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(top, text="历史生成的密码（单击密码列即复制）",
                  foreground="#666").pack(side="left")
        self.count_label = ttk.Label(top, text="", foreground="#666")
        self.count_label.pack(side="right")

        wrap = ttk.LabelFrame(self, text="历史记录", padding=6)
        wrap.grid(row=1, column=0, sticky="nsew")
        wrap.columnconfigure(0, weight=1)
        wrap.rowconfigure(0, weight=1)

        cols = ("time", "purpose", "password")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings",
                                 selectmode="extended")
        self.tree.heading("time", text="时间")
        self.tree.heading("purpose", text="用途")
        self.tree.heading("password", text="密码")
        self.tree.column("time", width=170, anchor="w", stretch=False)
        self.tree.column("purpose", width=220, anchor="w", stretch=True)
        self.tree.column("password", width=320, anchor="w", stretch=True)
        self.tree.grid(row=0, column=0, sticky="nsew")

        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.tree.config(yscrollcommand=sb.set)

        self.tree.bind("<ButtonRelease-1>", self._on_tree_click)
        self.tree.bind("<Double-1>", lambda e: self._copy_selected())

        btns = ttk.Frame(self)
        btns.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(btns, text="复制选中", command=self._copy_selected).pack(side="left")
        ttk.Button(btns, text="删除选中", command=self._delete_selected).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="刷新", command=self.refresh).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="清空全部", command=self._clear_all).pack(side="right")

    def refresh(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        for i, item in enumerate(self.store.items):
            self.tree.insert(
                "", "end", iid=str(i),
                values=(item.get("time", ""),
                        item.get("purpose", ""),
                        item.get("password", "")),
            )
        self.count_label.config(text=f"共 {len(self.store.items)} 条")

    def _on_tree_click(self, event):
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        column = self.tree.identify_column(event.x)
        if column != "#3":
            return
        try:
            idx = int(iid)
        except ValueError:
            return
        if not (0 <= idx < len(self.store.items)):
            return
        value = self.store.items[idx].get("password", "")
        if not value:
            return
        self.clipboard_clear()
        self.clipboard_append(value)
        self._toast(f"已复制密码：{value}")

    def _selected_indices(self) -> List[int]:
        out = []
        for iid in self.tree.selection():
            try:
                out.append(int(iid))
            except ValueError:
                continue
        return out

    def _copy_selected(self):
        indices = self._selected_indices()
        if not indices:
            messagebox.showinfo(APP_NAME, "请先选择要复制的记录")
            return
        lines = []
        for i in indices:
            if 0 <= i < len(self.store.items):
                it = self.store.items[i]
                purpose = it.get("purpose", "")
                pw = it.get("password", "")
                lines.append(f"{purpose}\t{pw}" if purpose else pw)
        if lines:
            self.clipboard_clear()
            self.clipboard_append("\n".join(lines))
            self._toast(f"已复制 {len(lines)} 条到剪贴板")

    def _delete_selected(self):
        indices = self._selected_indices()
        if not indices:
            return
        if not messagebox.askyesno(APP_NAME, f"确定删除选中的 {len(indices)} 条记录？"):
            return
        self.store.remove_indices(indices)
        self.refresh()

    def _clear_all(self):
        if not self.store.items:
            return
        if not messagebox.askyesno(APP_NAME, "确定清空全部历史记录？此操作不可恢复。"):
            return
        self.store.clear()
        self.refresh()


class JsonPage(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self._build()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ttk.Label(top, text="JSON 工具：格式化 / 压缩 / 校验 / 转 YAML / 转 CSV",
                  foreground="#666").pack(side="left")

        left = ttk.LabelFrame(self, text="输入", padding=6)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)
        self.input_text = tk.Text(left, wrap="none")
        self.input_text.grid(row=0, column=0, sticky="nsew")
        sb1 = ttk.Scrollbar(left, orient="vertical", command=self.input_text.yview)
        sb1.grid(row=0, column=1, sticky="ns")
        self.input_text.config(yscrollcommand=sb1.set)

        right = ttk.LabelFrame(self, text="输出", padding=6)
        right.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        self.output_text = tk.Text(right, wrap="none")
        self.output_text.grid(row=0, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(right, orient="vertical", command=self.output_text.yview)
        sb2.grid(row=0, column=1, sticky="ns")
        self.output_text.config(yscrollcommand=sb2.set)

        btns = ttk.Frame(self)
        btns.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(btns, text="格式化", command=self._format).pack(side="left")
        ttk.Button(btns, text="压缩", command=self._compress).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="校验", command=self._validate).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="转 YAML", command=self._to_yaml).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="转 CSV", command=self._to_csv).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="复制输出", command=self._copy_output).pack(side="right")
        ttk.Button(btns, text="清空", command=self._clear).pack(side="right", padx=(0, 6))

    def _get_input(self) -> str:
        return self.input_text.get("1.0", "end").strip()

    def _set_output(self, text: str) -> None:
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", text)

    def _format(self):
        raw = self._get_input()
        if not raw:
            return
        try:
            data = json.loads(raw)
            self._set_output(json.dumps(data, ensure_ascii=False, indent=2))
            self._toast("JSON 格式化完成")
        except Exception as e:
            self._set_output(f"错误：{e}")
            self._toast("JSON 格式化失败")

    def _compress(self):
        raw = self._get_input()
        if not raw:
            return
        try:
            data = json.loads(raw)
            self._set_output(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
            self._toast("JSON 压缩完成")
        except Exception as e:
            self._set_output(f"错误：{e}")
            self._toast("JSON 压缩失败")

    def _validate(self):
        raw = self._get_input()
        if not raw:
            return
        try:
            json.loads(raw)
            self._set_output("JSON 合法 ✓")
            self._toast("JSON 校验通过")
        except Exception as e:
            self._set_output(f"JSON 非法：{e}")
            self._toast("JSON 校验失败")

    def _to_yaml(self):
        raw = self._get_input()
        if not raw:
            return
        try:
            self._set_output(json_to_yaml(raw))
            self._toast("已转换为 YAML")
        except Exception as e:
            self._set_output(f"错误：{e}")
            self._toast("转 YAML 失败")

    def _to_csv(self):
        raw = self._get_input()
        if not raw:
            return
        try:
            self._set_output(json_to_csv(raw))
            self._toast("已转换为 CSV")
        except Exception as e:
            self._set_output(f"错误：{e}")
            self._toast("转 CSV 失败")

    def _copy_output(self):
        text = self.output_text.get("1.0", "end").strip()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._toast("已复制输出到剪贴板")

    def _clear(self):
        self.input_text.delete("1.0", "end")
        self.output_text.delete("1.0", "end")


class Base64Page(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self._build()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ttk.Label(top, text="Base64：文字 / 图片 编解码",
                  foreground="#666").pack(side="left")

        left = ttk.LabelFrame(self, text="输入", padding=6)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)
        self.input_text = tk.Text(left, wrap="none")
        self.input_text.grid(row=0, column=0, sticky="nsew")
        sb1 = ttk.Scrollbar(left, orient="vertical", command=self.input_text.yview)
        sb1.grid(row=0, column=1, sticky="ns")
        self.input_text.config(yscrollcommand=sb1.set)

        right = ttk.LabelFrame(self, text="输出", padding=6)
        right.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        self.output_text = tk.Text(right, wrap="none")
        self.output_text.grid(row=0, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(right, orient="vertical", command=self.output_text.yview)
        sb2.grid(row=0, column=1, sticky="ns")
        self.output_text.config(yscrollcommand=sb2.set)

        btns = ttk.Frame(self)
        btns.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(btns, text="文字 → Base64", command=self._text_encode).pack(side="left")
        ttk.Button(btns, text="Base64 → 文字", command=self._text_decode).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="图片 → Base64", command=self._image_encode).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="Base64 → 图片", command=self._image_decode).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="复制输出", command=self._copy_output).pack(side="right")
        ttk.Button(btns, text="清空", command=self._clear).pack(side="right", padx=(0, 6))

    def _get_input(self) -> str:
        return self.input_text.get("1.0", "end").strip()

    def _set_output(self, text: str) -> None:
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", text)

    def _text_encode(self):
        raw = self.input_text.get("1.0", "end")
        if not raw.strip():
            return
        try:
            b = raw.encode("utf-8")
            self._set_output(base64.b64encode(b).decode("ascii"))
            self._toast("文字已编码为 Base64")
        except Exception as e:
            self._set_output(f"错误：{e}")

    def _text_decode(self):
        raw = self._get_input()
        if not raw:
            return
        try:
            s = _strip_data_uri(raw)
            b = base64.b64decode(s)
            text = b.decode("utf-8")
            self._set_output(text)
            self._toast("Base64 已解码为文字")
        except Exception as e:
            self._set_output(f"错误：{e}")

    def _image_encode(self):
        path = filedialog.askopenfilename(
            title="选择图片",
            filetypes=[
                ("图片文件", "*.png *.jpg *.jpeg *.ico *.bmp *.webp *.gif"),
                ("所有文件", "*.*"),
            ],
        )
        if not path:
            return
        try:
            with open(path, "rb") as f:
                b = f.read()
            ext = os.path.splitext(path)[1].lower().lstrip(".")
            mime = {
                "jpg": "jpeg", "jpeg": "jpeg", "png": "png",
                "gif": "gif", "bmp": "bmp", "webp": "webp", "ico": "x-icon",
            }.get(ext, "octet-stream")
            s = base64.b64encode(b).decode("ascii")
            self._set_output(f"data:image/{mime};base64,{s}")
            self._toast(f"图片已编码为 Base64（{len(s)} 字符）")
        except Exception as e:
            self._set_output(f"错误：{e}")

    def _image_decode(self):
        raw = self._get_input()
        if not raw:
            return
        try:
            s = _strip_data_uri(raw)
            b = base64.b64decode(s)
            out_path = filedialog.asksaveasfilename(
                title="保存图片",
                initialfile="decoded.png",
                defaultextension=".png",
                filetypes=[
                    ("PNG", "*.png"), ("JPG", "*.jpg"), ("BMP", "*.bmp"),
                    ("所有文件", "*.*"),
                ],
            )
            if not out_path:
                return
            with open(out_path, "wb") as f:
                f.write(b)
            self._set_output(f"已保存到：{out_path}")
            self._toast(f"Base64 已解码为图片：{os.path.basename(out_path)}")
        except Exception as e:
            self._set_output(f"错误：{e}")

    def _copy_output(self):
        text = self.output_text.get("1.0", "end").strip()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._toast("已复制输出到剪贴板")

    def _clear(self):
        self.input_text.delete("1.0", "end")
        self.output_text.delete("1.0", "end")


class MorsePage(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self._build()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ttk.Label(top, text="摩斯电码：文字 ⇄ 摩斯（字母间用空格，单词间用 /）",
                  foreground="#666").pack(side="left")

        left = ttk.LabelFrame(self, text="输入", padding=6)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)
        self.input_text = tk.Text(left, wrap="word")
        self.input_text.grid(row=0, column=0, sticky="nsew")
        sb1 = ttk.Scrollbar(left, orient="vertical", command=self.input_text.yview)
        sb1.grid(row=0, column=1, sticky="ns")
        self.input_text.config(yscrollcommand=sb1.set)

        right = ttk.LabelFrame(self, text="输出", padding=6)
        right.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        self.output_text = tk.Text(right, wrap="word")
        self.output_text.grid(row=0, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(right, orient="vertical", command=self.output_text.yview)
        sb2.grid(row=0, column=1, sticky="ns")
        self.output_text.config(yscrollcommand=sb2.set)

        btns = ttk.Frame(self)
        btns.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(btns, text="文字 → 摩斯", command=self._to_morse).pack(side="left")
        ttk.Button(btns, text="摩斯 → 文字", command=self._to_text).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="复制输出", command=self._copy_output).pack(side="right")
        ttk.Button(btns, text="清空", command=self._clear).pack(side="right", padx=(0, 6))

    def _get_input(self) -> str:
        return self.input_text.get("1.0", "end").strip()

    def _set_output(self, text: str) -> None:
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", text)

    def _to_morse(self):
        raw = self._get_input()
        if not raw:
            return
        try:
            self._set_output(text_to_morse(raw))
            self._toast("已转换为摩斯电码")
        except Exception as e:
            self._set_output(f"错误：{e}")

    def _to_text(self):
        raw = self._get_input()
        if not raw:
            return
        try:
            self._set_output(morse_to_text(raw))
            self._toast("摩斯电码已解码为文字")
        except Exception as e:
            self._set_output(f"错误：{e}")

    def _copy_output(self):
        text = self.output_text.get("1.0", "end").strip()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._toast("已复制输出到剪贴板")

    def _clear(self):
        self.input_text.delete("1.0", "end")
        self.output_text.delete("1.0", "end")


class DownloadPage(ttk.Frame):
    def __init__(self, master, store: DownloadStore):
        super().__init__(master, padding=10)
        self.store = store
        self._build()
        self.refresh()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.LabelFrame(self, text="快速下载", padding=10)
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(1, weight=1)

        ttk.Label(top, text="网址:").grid(row=0, column=0, sticky="w")
        self.url_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.url_var).grid(
            row=0, column=1, columnspan=3, sticky="ew", padx=(6, 0))

        ttk.Label(top, text="保存到:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.dir_var = tk.StringVar(value=os.path.join(BASE_DIR, "downloads"))
        ttk.Entry(top, textvariable=self.dir_var).grid(
            row=1, column=1, columnspan=2, sticky="ew", padx=(6, 0), pady=(6, 0))
        ttk.Button(top, text="浏览…", command=self._pick_dir).grid(
            row=1, column=3, sticky="e", padx=(6, 0), pady=(6, 0))

        ttk.Button(top, text="开始下载", command=self._do_download).grid(
            row=2, column=0, columnspan=4, sticky="ew", pady=(8, 0), ipady=4)

        rec = ttk.LabelFrame(self, text="下载记录", padding=6)
        rec.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        rec.columnconfigure(0, weight=1)
        rec.rowconfigure(0, weight=1)

        cols = ("time", "url", "file", "path")
        self.tree = ttk.Treeview(rec, columns=cols, show="headings", selectmode="extended")
        self.tree.heading("time", text="时间")
        self.tree.heading("url", text="网址")
        self.tree.heading("file", text="文件名")
        self.tree.heading("path", text="保存位置")
        self.tree.column("time", width=150, anchor="w", stretch=False)
        self.tree.column("url", width=300, anchor="w", stretch=True)
        self.tree.column("file", width=160, anchor="w", stretch=False)
        self.tree.column("path", width=300, anchor="w", stretch=True)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(rec, orient="vertical", command=self.tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.tree.config(yscrollcommand=sb.set)

        self.tree.bind("<Double-1>", lambda e: self._open_location())

        rbtns = ttk.Frame(self)
        rbtns.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        ttk.Button(rbtns, text="打开文件位置", command=self._open_location).pack(side="left")
        ttk.Button(rbtns, text="复制网址", command=self._copy_url).pack(side="left", padx=(6, 0))
        ttk.Button(rbtns, text="删除选中", command=self._delete_selected).pack(side="left", padx=(6, 0))
        ttk.Button(rbtns, text="刷新", command=self.refresh).pack(side="left", padx=(6, 0))
        ttk.Button(rbtns, text="清空记录", command=self._clear_all).pack(side="right")

    def _pick_dir(self):
        d = filedialog.askdirectory(title="选择保存目录")
        if d:
            self.dir_var.set(d)

    def _do_download(self):
        url = self.url_var.get().strip()
        save_dir = self.dir_var.get().strip() or os.path.join(BASE_DIR, "downloads")
        if not url:
            messagebox.showwarning(APP_NAME, "请先输入要下载的网址")
            return

        try:
            out_path = download_file(url, save_dir)
        except Exception:
            messagebox.showerror(APP_NAME, "很抱歉了，我们好像暂时无法这么做呢")
            self._toast("下载失败")
            return

        file_name = os.path.basename(out_path)
        self.store.add(url, file_name, out_path)
        self.refresh()
        self._toast(f"已下载：{file_name}")
        messagebox.showinfo(APP_NAME, f"下载完成\n文件：{file_name}\n位置：{out_path}")

    def refresh(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        for i, item in enumerate(self.store.items):
            self.tree.insert(
                "", "end", iid=str(i),
                values=(item.get("time", ""),
                        item.get("url", ""),
                        item.get("file", ""),
                        item.get("path", "")),
            )

    def _selected_indices(self) -> List[int]:
        out = []
        for iid in self.tree.selection():
            try:
                out.append(int(iid))
            except ValueError:
                continue
        return out

    def _open_location(self):
        indices = self._selected_indices()
        if not indices:
            messagebox.showinfo(APP_NAME, "请先选择一条记录")
            return
        i = indices[0]
        if not (0 <= i < len(self.store.items)):
            return
        path = self.store.items[i].get("path", "")
        if not path or not os.path.exists(path):
            messagebox.showwarning(APP_NAME, "文件不存在或已被删除")
            return
        folder = os.path.dirname(path)
        try:
            if sys.platform == "win32":
                os.startfile(folder)
            elif sys.platform == "darwin":
                os.system(f'open "{folder}"')
            else:
                os.system(f'xdg-open "{folder}"')
        except Exception as e:
            messagebox.showerror(APP_NAME, f"无法打开文件夹：{e}")

    def _copy_url(self):
        indices = self._selected_indices()
        if not indices:
            return
        urls = []
        for i in indices:
            if 0 <= i < len(self.store.items):
                urls.append(self.store.items[i].get("url", ""))
        if urls:
            self.clipboard_clear()
            self.clipboard_append("\n".join(urls))
            self._toast(f"已复制 {len(urls)} 条网址")

    def _delete_selected(self):
        indices = self._selected_indices()
        if not indices:
            return
        if not messagebox.askyesno(APP_NAME, f"确定删除选中的 {len(indices)} 条下载记录？"):
            return
        self.store.remove_indices(indices)
        self.refresh()

    def _clear_all(self):
        if not self.store.items:
            return
        if not messagebox.askyesno(APP_NAME, "确定清空全部下载记录？此操作不可恢复。"):
            return
        self.store.clear()
        self.refresh()


class CaesarPage(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self._build()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ttk.Label(top, text="凯撒密码：文字加密 / 解密（按字母表位移）",
                  foreground="#666").pack(side="left")

        left = ttk.LabelFrame(self, text="输入", padding=6)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)
        self.input_text = tk.Text(left, wrap="word")
        self.input_text.grid(row=0, column=0, sticky="nsew")
        sb1 = ttk.Scrollbar(left, orient="vertical", command=self.input_text.yview)
        sb1.grid(row=0, column=1, sticky="ns")
        self.input_text.config(yscrollcommand=sb1.set)

        right = ttk.LabelFrame(self, text="输出", padding=6)
        right.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        self.output_text = tk.Text(right, wrap="word")
        self.output_text.grid(row=0, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(right, orient="vertical", command=self.output_text.yview)
        sb2.grid(row=0, column=1, sticky="ns")
        self.output_text.config(yscrollcommand=sb2.set)

        mid = ttk.Frame(self)
        mid.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Label(mid, text="位移量:").pack(side="left")
        self.shift_var = tk.StringVar(value="3")
        ttk.Entry(mid, textvariable=self.shift_var, width=8).pack(
            side="left", padx=(6, 12))

        btns = ttk.Frame(self)
        btns.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Button(btns, text="加密", command=self._encrypt).pack(side="left")
        ttk.Button(btns, text="解密", command=self._decrypt).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="复制输出", command=self._copy_output).pack(side="right")
        ttk.Button(btns, text="清空", command=self._clear).pack(side="right", padx=(0, 6))

    def _get_shift(self) -> Optional[int]:
        try:
            return int(self.shift_var.get().strip() or "3")
        except ValueError:
            messagebox.showerror(APP_NAME, "位移量必须是整数")
            return None

    def _set_output(self, text: str) -> None:
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", text)

    def _encrypt(self):
        raw = self.input_text.get("1.0", "end").rstrip("\n")
        if not raw:
            return
        shift = self._get_shift()
        if shift is None:
            return
        try:
            self._set_output(caesar_shift_text(raw, shift, decrypt=False))
            self._toast(f"已加密（位移 {shift}）")
        except Exception as e:
            self._set_output(f"错误：{e}")

    def _decrypt(self):
        raw = self.input_text.get("1.0", "end").rstrip("\n")
        if not raw:
            return
        shift = self._get_shift()
        if shift is None:
            return
        try:
            self._set_output(caesar_shift_text(raw, shift, decrypt=True))
            self._toast(f"已解密（位移 {shift}）")
        except Exception as e:
            self._set_output(f"错误：{e}")

    def _copy_output(self):
        text = self.output_text.get("1.0", "end").strip()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._toast("已复制输出到剪贴板")

    def _clear(self):
        self.input_text.delete("1.0", "end")
        self.output_text.delete("1.0", "end")


class Utf8Page(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self._build()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ttk.Label(top, text="UTF-8 编解码：文字 ⇄ UTF-8 字节序列",
                  foreground="#666").pack(side="left")

        left = ttk.LabelFrame(self, text="输入", padding=6)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)
        self.input_text = tk.Text(left, wrap="word")
        self.input_text.grid(row=0, column=0, sticky="nsew")
        sb1 = ttk.Scrollbar(left, orient="vertical", command=self.input_text.yview)
        sb1.grid(row=0, column=1, sticky="ns")
        self.input_text.config(yscrollcommand=sb1.set)

        right = ttk.LabelFrame(self, text="输出", padding=6)
        right.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        self.output_text = tk.Text(right, wrap="word")
        self.output_text.grid(row=0, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(right, orient="vertical", command=self.output_text.yview)
        sb2.grid(row=0, column=1, sticky="ns")
        self.output_text.config(yscrollcommand=sb2.set)

        btns = ttk.Frame(self)
        btns.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(btns, text="文字 → UTF-8", command=self._encode).pack(side="left")
        ttk.Button(btns, text="UTF-8 → 文字", command=self._decode).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="复制输出", command=self._copy_output).pack(side="right")
        ttk.Button(btns, text="清空", command=self._clear).pack(side="right", padx=(0, 6))

    def _set_output(self, text: str) -> None:
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", text)

    def _encode(self):
        raw = self.input_text.get("1.0", "end").rstrip("\n")
        if not raw:
            return
        try:
            self._set_output(text_to_utf8_bytes(raw))
            self._toast("已编码为 UTF-8 字节序列")
        except Exception as e:
            self._set_output(f"错误：{e}")

    def _decode(self):
        raw = self.input_text.get("1.0", "end").strip()
        if not raw:
            return
        try:
            self._set_output(utf8_bytes_to_text(raw))
            self._toast("已解码为文字")
        except Exception as e:
            self._set_output(f"错误：{e}")

    def _copy_output(self):
        text = self.output_text.get("1.0", "end").strip()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._toast("已复制输出到剪贴板")

    def _clear(self):
        self.input_text.delete("1.0", "end")
        self.output_text.delete("1.0", "end")


class UnicodePage(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self._build()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ttk.Label(top, text="Unicode 转码：文字 ⇄ Unicode 转义序列",
                  foreground="#666").pack(side="left")

        left = ttk.LabelFrame(self, text="输入", padding=6)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)
        self.input_text = tk.Text(left, wrap="word")
        self.input_text.grid(row=0, column=0, sticky="nsew")
        sb1 = ttk.Scrollbar(left, orient="vertical", command=self.input_text.yview)
        sb1.grid(row=0, column=1, sticky="ns")
        self.input_text.config(yscrollcommand=sb1.set)

        right = ttk.LabelFrame(self, text="输出", padding=6)
        right.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        self.output_text = tk.Text(right, wrap="word")
        self.output_text.grid(row=0, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(right, orient="vertical", command=self.output_text.yview)
        sb2.grid(row=0, column=1, sticky="ns")
        self.output_text.config(yscrollcommand=sb2.set)

        opt = ttk.Frame(self)
        opt.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.u_plus_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opt, text="使用 U+ 格式（否则用 \\uXXXX）",
                        variable=self.u_plus_var).pack(side="left")

        btns = ttk.Frame(self)
        btns.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(btns, text="文字 → Unicode",
                   command=self._encode).pack(side="left")
        ttk.Button(btns, text="Unicode → 文字",
                   command=self._decode).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="复制输出",
                   command=self._copy_output).pack(side="right")
        ttk.Button(btns, text="清空",
                   command=self._clear).pack(side="right", padx=(0, 6))

    def _set_output(self, text: str) -> None:
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", text)

    def _encode(self):
        raw = self.input_text.get("1.0", "end").rstrip("\n")
        if not raw:
            return
        try:
            self._set_output(
                text_to_unicode_escaped(raw, use_u_plus=bool(self.u_plus_var.get()))
            )
            self._toast("已转换为 Unicode 转义序列")
        except Exception as e:
            self._set_output(f"错误：{e}")

    def _decode(self):
        raw = self.input_text.get("1.0", "end").strip()
        if not raw:
            return
        try:
            self._set_output(unicode_escaped_to_text(raw))
            self._toast("Unicode 已解码为文字")
        except Exception as e:
            self._set_output(f"错误：{e}")

    def _copy_output(self):
        text = self.output_text.get("1.0", "end").strip()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._toast("已复制输出到剪贴板")

    def _clear(self):
        self.input_text.delete("1.0", "end")
        self.output_text.delete("1.0", "end")


class ColorPage(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self._updating = False
        self._build()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ttk.Label(top, text="16 进制颜色：左边调色，右边显示颜色代码",
                  foreground="#666").pack(side="left")

        left = ttk.LabelFrame(self, text="调色", padding=10)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        left.columnconfigure(1, weight=1)

        self.r_var = tk.IntVar(value=233)
        self.g_var = tk.IntVar(value=30)
        self.b_var = tk.IntVar(value=99)

        self._make_slider(left, 0, "R", self.r_var)
        self._make_slider(left, 1, "G", self.g_var)
        self._make_slider(left, 2, "B", self.b_var)

        preview_box = ttk.LabelFrame(left, text="预览", padding=6)
        preview_box.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        preview_box.columnconfigure(0, weight=1)

        self.preview = tk.Canvas(preview_box, height=120, highlightthickness=1,
                                 highlightbackground="#888", bd=0)
        self.preview.grid(row=0, column=0, sticky="ew")
        self.preview.bind("<Configure>", lambda e: self._draw_preview())

        btns = ttk.Frame(left)
        btns.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        ttk.Button(btns, text="随机颜色",
                   command=self._random).pack(side="left")
        ttk.Button(btns, text="复制 HEX",
                   command=self._copy_hex).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="应用 HEX",
                   command=self._apply_hex).pack(side="left", padx=(6, 0))

        entry_box = ttk.Frame(left)
        entry_box.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        entry_box.columnconfigure(1, weight=1)
        ttk.Label(entry_box, text="HEX:").grid(row=0, column=0, sticky="w")
        self.hex_entry_var = tk.StringVar(value="#E91E63")
        ttk.Entry(entry_box, textvariable=self.hex_entry_var).grid(
            row=0, column=1, sticky="ew", padx=(6, 0))

        right = ttk.LabelFrame(self, text="颜色代码", padding=10)
        right.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        right.columnconfigure(1, weight=1)

        self.hex_var = tk.StringVar()
        self.rgb_var = tk.StringVar()
        self.hsl_var = tk.StringVar()
        self.rgb255_var = tk.StringVar()

        self._make_code_row(right, 0, "HEX", self.hex_var)
        self._make_code_row(right, 1, "RGB", self.rgb_var)
        self._make_code_row(right, 2, "RGB 255", self.rgb255_var)
        self._make_code_row(right, 3, "HSL", self.hsl_var)

        cbtns = ttk.Frame(right)
        cbtns.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        ttk.Button(cbtns, text="复制全部",
                   command=self._copy_all).pack(side="left")

        self._update_from_rgb()

    def _make_slider(self, parent, row, label, var):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        scale = ttk.Scale(parent, from_=0, to=255, variable=var,
                          orient="horizontal",
                          command=lambda v, r=row: self._on_slider(r))
        scale.grid(row=row, column=1, sticky="ew", pady=3, padx=(6, 6))
        entry = ttk.Entry(parent, textvariable=var, width=5)
        entry.grid(row=row, column=2, sticky="w", pady=3)
        entry.bind("<Return>", lambda e: self._update_from_rgb())
        entry.bind("<FocusOut>", lambda e: self._update_from_rgb())

    def _make_code_row(self, parent, row, label, var):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=4)
        entry = ttk.Entry(parent, textvariable=var, state="readonly")
        entry.grid(row=row, column=1, sticky="ew", pady=4, padx=(6, 6))
        ttk.Button(parent, text="复制",
                   command=lambda v=var: self._copy_var(v)).grid(
            row=row, column=2, sticky="e", pady=4)

    def _on_slider(self, _row):
        self._update_from_rgb()

    def _update_from_rgb(self):
        if self._updating:
            return
        self._updating = True
        try:
            r = int(self.r_var.get())
            g = int(self.g_var.get())
            b = int(self.b_var.get())
        except Exception:
            r = g = b = 0
        r = max(0, min(255, r))
        g = max(0, min(255, g))
        b = max(0, min(255, b))

        self.r_var.set(r)
        self.g_var.set(g)
        self.b_var.set(b)

        hex_str = rgb_to_hex(r, g, b)
        h, s, l = rgb_to_hsl(r, g, b)

        self.hex_var.set(hex_str)
        self.rgb_var.set(f"rgb({r}, {g}, {b})")
        self.rgb255_var.set(f"{r}, {g}, {b}")
        self.hsl_var.set(f"hsl({h:.0f}, {s:.1f}%, {l:.1f}%)")
        self.hex_entry_var.set(hex_str)

        self._draw_preview()
        self._updating = False

    def _draw_preview(self):
        c = self.preview
        c.delete("all")
        w = c.winfo_width() or 200
        h = c.winfo_height() or 120
        color = self.hex_var.get() or "#000000"
        c.create_rectangle(0, 0, w, h, fill=color, outline=color)

        try:
            r, g, b = hex_to_rgb(color)
            brightness = 0.299 * r + 0.587 * g + 0.114 * b
            fg = "#000000" if brightness > 128 else "#FFFFFF"
        except Exception:
            fg = "#FFFFFF"
        c.create_text(w / 2, h / 2, text=color, fill=fg,
                      font=("Consolas", 16, "bold"))

    def _random(self):
        color = random_hex_color()
        self._set_hex(color)

    def _apply_hex(self):
        s = self.hex_entry_var.get().strip()
        try:
            self._set_hex(s)
        except Exception as e:
            messagebox.showerror(APP_NAME, f"颜色格式不正确：{e}")

    def _set_hex(self, hex_str: str):
        r, g, b = hex_to_rgb(hex_str)
        self.r_var.set(r)
        self.g_var.set(g)
        self.b_var.set(b)
        self._update_from_rgb()

    def _copy_var(self, var):
        text = var.get()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._toast(f"已复制：{text}")

    def _copy_hex(self):
        text = self.hex_var.get()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._toast(f"已复制 HEX：{text}")

    def _copy_all(self):
        lines = [
            f"HEX: {self.hex_var.get()}",
            f"RGB: {self.rgb_var.get()}",
            f"RGB 255: {self.rgb255_var.get()}",
            f"HSL: {self.hsl_var.get()}",
        ]
        self.clipboard_clear()
        self.clipboard_append("\n".join(lines))
        self._toast("已复制全部颜色代码")


class MusicPage(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self._mixer_ready = _init_pygame_mixer()
        self._current_index: Optional[int] = None
        self._paused = False
        self._check_job = None
        self._build()
        self.refresh()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(top, text="音乐盒：内置播放器，直接在程序里播放 music 文件夹的音乐",
                  foreground="#666").pack(side="left")

        if not HAS_PYGAME:
            warn = ttk.Label(
                top,
                text="  （未安装 pygame，播放功能不可用，请运行：python -m pip install pygame）",
                foreground="#C62828",
            )
            warn.pack(side="left")
        elif not self._mixer_ready:
            warn = ttk.Label(
                top,
                text="  （音频设备初始化失败，请检查系统音频驱动）",
                foreground="#C62828",
            )
            warn.pack(side="left")

        path_box = ttk.Frame(self)
        path_box.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        path_box.columnconfigure(1, weight=1)
        ttk.Label(path_box, text="music 目录:").grid(row=0, column=0, sticky="w")
        self.dir_var = tk.StringVar(value=_ensure_music_dir())
        ttk.Entry(path_box, textvariable=self.dir_var).grid(
            row=0, column=1, sticky="ew", padx=(6, 0))
        ttk.Button(path_box, text="打开文件夹",
                   command=self._open_folder).grid(
            row=0, column=2, padx=(6, 0))
        ttk.Button(path_box, text="刷新列表",
                   command=self.refresh).grid(
            row=0, column=3, padx=(6, 0))

        body = ttk.Frame(self)
        body.grid(row=2, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)

        left = ttk.LabelFrame(body, text="识别到的音乐", padding=6)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)

        list_wrap = ttk.Frame(left)
        list_wrap.grid(row=0, column=0, sticky="nsew")
        list_wrap.columnconfigure(0, weight=1)
        list_wrap.rowconfigure(0, weight=1)

        self.music_list = tk.Listbox(list_wrap, selectmode=tk.SINGLE,
                                     activestyle="none", exportselection=False)
        self.music_list.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(list_wrap, orient="vertical",
                           command=self.music_list.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.music_list.config(yscrollcommand=sb.set)
        self.music_list.bind("<Double-1>", lambda e: self._play_selected())

        ctrl = ttk.Frame(left)
        ctrl.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(ctrl, text="播放", command=self._play_selected).pack(side="left")
        ttk.Button(ctrl, text="暂停/继续", command=self._toggle_pause).pack(side="left", padx=(6, 0))
        ttk.Button(ctrl, text="停止", command=self._stop).pack(side="left", padx=(6, 0))
        ttk.Button(ctrl, text="上一首", command=self._prev).pack(side="left", padx=(6, 0))
        ttk.Button(ctrl, text="下一首", command=self._next).pack(side="left", padx=(6, 0))

        vol = ttk.Frame(left)
        vol.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        vol.columnconfigure(1, weight=1)
        ttk.Label(vol, text="音量:").grid(row=0, column=0, sticky="w")
        self.volume_var = tk.DoubleVar(value=0.8)
        self.volume_scale = ttk.Scale(vol, from_=0.0, to=1.0,
                                      variable=self.volume_var,
                                      orient="horizontal",
                                      command=self._on_volume)
        self.volume_scale.grid(row=0, column=1, sticky="ew", padx=(6, 6))
        self.volume_label = ttk.Label(vol, text="80%", width=5)
        self.volume_label.grid(row=0, column=2)

        self.now_var = tk.StringVar(value="未播放")
        ttk.Label(left, textvariable=self.now_var,
                  foreground="#666").grid(row=3, column=0, sticky="w", pady=(6, 0))

        right = ttk.LabelFrame(body, text="音乐转格式", padding=6)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        right.columnconfigure(1, weight=1)

        ttk.Label(right, text="源文件:").grid(row=0, column=0, sticky="w", pady=3)
        self.src_var = tk.StringVar()
        ttk.Entry(right, textvariable=self.src_var).grid(
            row=0, column=1, columnspan=2, sticky="ew", padx=(6, 0))
        ttk.Button(right, text="选择…",
                   command=self._pick_src).grid(row=0, column=3, padx=(6, 0))

        ttk.Label(right, text="输出格式:").grid(row=1, column=0, sticky="w", pady=3)
        self.fmt_var = tk.StringVar(value="mp3")
        ttk.Combobox(right, textvariable=self.fmt_var,
                     values=CONVERT_FORMATS, state="readonly",
                     width=10).grid(row=1, column=1, sticky="w", padx=(6, 0))

        ttk.Label(right, text="输出目录:").grid(row=2, column=0, sticky="w", pady=3)
        self.out_var = tk.StringVar(value=_ensure_music_dir())
        ttk.Entry(right, textvariable=self.out_var).grid(
            row=2, column=1, columnspan=2, sticky="ew", padx=(6, 0))
        ttk.Button(right, text="选择…",
                   command=self._pick_out).grid(row=2, column=3, padx=(6, 0))

        ttk.Button(right, text="开始转换", command=self._do_convert).grid(
            row=3, column=0, columnspan=4, sticky="ew", pady=(10, 0), ipady=4)

        ttk.Label(
            right,
            text="提示：转格式依赖 ffmpeg。\n"
                 "请把 ffmpeg.exe 放到本程序同目录，或加入系统 PATH。",
            foreground="#888",
            justify="left",
        ).grid(row=4, column=0, columnspan=4, sticky="w", pady=(8, 0))

        log_box = ttk.LabelFrame(self, text="日志", padding=6)
        log_box.grid(row=3, column=0, sticky="nsew", pady=(8, 0))
        log_box.columnconfigure(0, weight=1)
        log_box.rowconfigure(0, weight=1)
        self.log_text = tk.Text(log_box, height=8, wrap="word", state="disabled")
        self.log_text.grid(row=0, column=0, sticky="nsew")
        lsb = ttk.Scrollbar(log_box, orient="vertical", command=self.log_text.yview)
        lsb.grid(row=0, column=1, sticky="ns")
        self.log_text.config(yscrollcommand=lsb.set)

    def _log(self, text: str):
        self.log_text.config(state="normal")
        self.log_text.insert("end", text + "\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def _open_folder(self):
        d = self.dir_var.get().strip() or _ensure_music_dir()
        os.makedirs(d, exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(d)
            elif sys.platform == "darwin":
                os.system(f'open "{d}"')
            else:
                os.system(f'xdg-open "{d}"')
        except Exception as e:
            messagebox.showerror(APP_NAME, f"无法打开文件夹：{e}")

    def refresh(self):
        d = self.dir_var.get().strip() or _ensure_music_dir()
        self.dir_var.set(d)
        os.makedirs(d, exist_ok=True)
        files = list_music_files()
        self.music_list.delete(0, "end")
        for name in files:
            self.music_list.insert("end", name)
        self._log(f"刷新列表：共 {len(files)} 个音乐文件")

    def _selected_index(self) -> Optional[int]:
        sel = self.music_list.curselection()
        if not sel:
            return None
        return int(sel[0])

    def _play_path(self, path: str, name: str, index: int):
        if not self._mixer_ready:
            messagebox.showwarning(
                APP_NAME,
                "内置播放器未就绪。\n请先运行：python -m pip install pygame\n"
                "然后重启程序。"
            )
            return

        ext = os.path.splitext(path)[1].lower()
        if ext not in PLAYABLE_EXTS:
            messagebox.showwarning(
                APP_NAME,
                f"内置播放器暂不支持 {ext} 格式。\n"
                "支持的格式：mp3 / wav / ogg / flac。\n"
                "可以先用右侧“音乐转格式”转成 mp3 再播放。"
            )
            return

        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(float(self.volume_var.get()))
            pygame.mixer.music.play()
            self._current_index = index
            self._paused = False
            self.now_var.set(f"正在播放：{name}")
            self._log(f"▶ 正在播放：{name}")
            self._toast(f"正在播放：{name}")
            self._start_check_job()
        except Exception as e:
            self._log(f"✗ 播放失败：{e}")
            messagebox.showerror(APP_NAME, f"播放失败：{e}")

    def _play_selected(self):
        i = self._selected_index()
        if i is None:
            messagebox.showinfo(APP_NAME, "请先选择一首音乐")
            return
        name = self.music_list.get(i)
        d = self.dir_var.get().strip() or _ensure_music_dir()
        path = os.path.join(d, name)
        if not os.path.exists(path):
            messagebox.showwarning(APP_NAME, "文件不存在，请刷新列表")
            return
        self._play_path(path, name, i)

    def _toggle_pause(self):
        if not self._mixer_ready:
            return
        try:
            if pygame.mixer.music.get_busy():
                if self._paused:
                    pygame.mixer.music.unpause()
                    self._paused = False
                    self.now_var.set("已继续播放")
                    self._log("继续播放")
                else:
                    pygame.mixer.music.pause()
                    self._paused = True
                    self.now_var.set("已暂停")
                    self._log("已暂停")
        except Exception as e:
            self._log(f"暂停/继续失败：{e}")

    def _stop(self):
        if self._mixer_ready:
            try:
                pygame.mixer.music.stop()
            except Exception:
                pass
        self._current_index = None
        self._paused = False
        self.now_var.set("未播放")
        self._log("已停止")

    def _prev(self):
        n = self.music_list.size()
        if n == 0:
            return
        i = self._selected_index()
        if i is None or i <= 0:
            i = 0
        else:
            i -= 1
        self.music_list.selection_clear(0, "end")
        self.music_list.selection_set(i)
        self._play_selected()

    def _next(self):
        n = self.music_list.size()
        if n == 0:
            return
        i = self._selected_index()
        if i is None or i >= n - 1:
            i = n - 1
        else:
            i += 1
        self.music_list.selection_clear(0, "end")
        self.music_list.selection_set(i)
        self._play_selected()

    def _on_volume(self, value):
        try:
            v = float(value)
        except Exception:
            v = 0.8
        self.volume_label.config(text=f"{int(v * 100)}%")
        if self._mixer_ready:
            try:
                pygame.mixer.music.set_volume(v)
            except Exception:
                pass

    def _start_check_job(self):
        if self._check_job is not None:
            try:
                self.after_cancel(self._check_job)
            except Exception:
                pass
        self._check_job = self.after(1000, self._check_playing)

    def _check_playing(self):
        self._check_job = None
        if not self._mixer_ready:
            return
        try:
            busy = pygame.mixer.music.get_busy()
        except Exception:
            busy = False

        if not busy and not self._paused and self._current_index is not None:
            n = self.music_list.size()
            if n > 0:
                nxt = (self._current_index + 1) % n
                self.music_list.selection_clear(0, "end")
                self.music_list.selection_set(nxt)
                self._play_selected()
                return

        if busy or self._paused:
            self._check_job = self.after(1000, self._check_playing)

    def _pick_src(self):
        path = filedialog.askopenfilename(
            title="选择音乐文件",
            filetypes=[
                ("音频文件", "*.mp3 *.wav *.ogg *.flac *.m4a *.aac *.mid *.midi *.wma *.opus"),
                ("所有文件", "*.*"),
            ],
        )
        if path:
            self.src_var.set(path)

    def _pick_out(self):
        d = filedialog.askdirectory(title="选择输出目录")
        if d:
            self.out_var.set(d)

    def _do_convert(self):
        src = self.src_var.get().strip()
        if not src or not os.path.exists(src):
            messagebox.showwarning(APP_NAME, "请先选择源文件")
            return
        fmt = self.fmt_var.get().strip().lower()
        out_dir = self.out_var.get().strip() or _ensure_music_dir()
        try:
            out = convert_audio(src, out_dir, fmt)
        except Exception as e:
            self._log(f"✗ 转换失败：{e}")
            messagebox.showerror(APP_NAME, f"转换失败：{e}")
            return
        self._log(f"✓ 转换完成：{os.path.basename(out)}")
        self._toast(f"转换完成：{os.path.basename(out)}")
        messagebox.showinfo(APP_NAME, f"转换完成\n{out}")
        self.refresh()


class SpeedUpPage(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self._build()

    def _toast(self, msg: str) -> None:
        try:
            top = self.winfo_toplevel()
            if hasattr(top, "set_status"):
                top.set_status(msg)
        except Exception:
            pass

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        top = ttk.Frame(self)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(
            top,
            text="电脑加速：清空回收站 / 临时文件 / 更新缓存 / INetCache，或重载资源管理器（操作前均需二次确认）",
            foreground="#666",
        ).pack(side="left")

        outer = ttk.Frame(self)
        outer.grid(row=1, column=0, sticky="nsew")
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(0, weight=1)

        canvas = tk.Canvas(outer, highlightthickness=0, bd=0)
        canvas.grid(row=0, column=0, sticky="nsew")

        vbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        vbar.grid(row=0, column=1, sticky="ns")
        canvas.configure(yscrollcommand=vbar.set)

        wrap = ttk.Frame(canvas)
        wrap_id = canvas.create_window((0, 0), window=wrap, anchor="nw")

        def _on_wrap_config(event):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def _on_canvas_config(event):
            canvas.itemconfigure(wrap_id, width=event.width)

        wrap.bind("<Configure>", _on_wrap_config)
        canvas.bind("<Configure>", _on_canvas_config)

        def _on_mousewheel(event):
            canvas.yview_scroll(int(-event.delta / 120), "units")

        def _bind_wheel(_):
            canvas.bind_all("<MouseWheel>", _on_mousewheel)

        def _unbind_wheel(_):
            canvas.unbind_all("<MouseWheel>")

        canvas.bind("<Enter>", _bind_wheel)
        canvas.bind("<Leave>", _unbind_wheel)

        wrap.columnconfigure(0, weight=1)

        rb_box = ttk.LabelFrame(wrap, text="回收站", padding=10)
        rb_box.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        rb_box.columnconfigure(0, weight=1)

        self.rb_info_var = tk.StringVar(value="点击右侧“刷新信息”查看当前回收站内容")
        ttk.Label(rb_box, textvariable=self.rb_info_var).grid(
            row=0, column=0, sticky="w")

        rb_btns = ttk.Frame(rb_box)
        rb_btns.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(rb_btns, text="刷新信息",
                   command=self._refresh_recycle_info).pack(side="left")
        ttk.Button(rb_btns, text="清空回收站",
                   command=self._empty_recycle).pack(side="left", padx=(6, 0))

        tmp_box = ttk.LabelFrame(wrap, text="临时文件", padding=10)
        tmp_box.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        tmp_box.columnconfigure(0, weight=1)
        tmp_box.columnconfigure(1, weight=1)

        self.tmp_path_var = tk.StringVar(value=get_temp_dir())
        ttk.Label(tmp_box, text="目录:").grid(row=0, column=0, sticky="w")
        ttk.Entry(tmp_box, textvariable=self.tmp_path_var).grid(
            row=0, column=1, sticky="ew", padx=(6, 0))

        self.tmp_info_var = tk.StringVar(value="点击右侧“刷新信息”查看当前临时文件占用")
        ttk.Label(tmp_box, textvariable=self.tmp_info_var).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))

        tmp_btns = ttk.Frame(tmp_box)
        tmp_btns.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Button(tmp_btns, text="刷新信息",
                   command=self._refresh_temp_info).pack(side="left")
        ttk.Button(tmp_btns, text="清空临时文件",
                   command=self._clear_temp).pack(side="left", padx=(6, 0))

        wu_box = ttk.LabelFrame(wrap, text="Windows 更新缓存（SoftwareDistribution\\Download）", padding=10)
        wu_box.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        wu_box.columnconfigure(0, weight=1)
        wu_box.columnconfigure(1, weight=1)

        self.wu_path_var = tk.StringVar(value=get_software_distribution_dir())
        ttk.Label(wu_box, text="目录:").grid(row=0, column=0, sticky="w")
        ttk.Entry(wu_box, textvariable=self.wu_path_var).grid(
            row=0, column=1, sticky="ew", padx=(6, 0))

        self.wu_info_var = tk.StringVar(value="点击右侧“刷新信息”查看更新缓存占用")
        ttk.Label(wu_box, textvariable=self.wu_info_var).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))

        wu_btns = ttk.Frame(wu_box)
        wu_btns.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Button(wu_btns, text="刷新信息",
                   command=self._refresh_wu_info).pack(side="left")
        ttk.Button(wu_btns, text="清空更新缓存",
                   command=self._clear_wu).pack(side="left", padx=(6, 0))

        ic_box = ttk.LabelFrame(wrap, text="INetCache 缓存（AppData\\Local\\Microsoft\\Windows\\INetCache）", padding=10)
        ic_box.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        ic_box.columnconfigure(0, weight=1)
        ic_box.columnconfigure(1, weight=1)

        self.ic_path_var = tk.StringVar(value=get_inet_cache_dir())
        ttk.Label(ic_box, text="目录:").grid(row=0, column=0, sticky="w")
        ttk.Entry(ic_box, textvariable=self.ic_path_var).grid(
            row=0, column=1, sticky="ew", padx=(6, 0))

        self.ic_info_var = tk.StringVar(value="点击右侧“刷新信息”查看 INetCache 占用")
        ttk.Label(ic_box, textvariable=self.ic_info_var).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))

        ic_btns = ttk.Frame(ic_box)
        ic_btns.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Button(ic_btns, text="刷新信息",
                   command=self._refresh_ic_info).pack(side="left")
        ttk.Button(ic_btns, text="清空 INetCache",
                   command=self._clear_ic).pack(side="left", padx=(6, 0))

        ex_box = ttk.LabelFrame(wrap, text="重载资源管理器", padding=10)
        ex_box.grid(row=4, column=0, sticky="ew")
        ex_box.columnconfigure(0, weight=1)

        ttk.Label(
            ex_box,
            text="重启 explorer.exe，用于修复任务栏 / 桌面卡死、图标不刷新等问题。",
            foreground="#666",
        ).grid(row=0, column=0, sticky="w")

        ex_btns = ttk.Frame(ex_box)
        ex_btns.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(ex_btns, text="重载资源管理器",
                   command=self._restart_explorer).pack(side="left")

        log_box = ttk.LabelFrame(self, text="日志", padding=6)
        log_box.grid(row=2, column=0, sticky="nsew", pady=(8, 0))
        log_box.columnconfigure(0, weight=1)
        log_box.rowconfigure(0, weight=1)
        self.log_text = tk.Text(log_box, height=10, wrap="word", state="disabled")
        self.log_text.grid(row=0, column=0, sticky="nsew")
        lsb = ttk.Scrollbar(log_box, orient="vertical", command=self.log_text.yview)
        lsb.grid(row=0, column=1, sticky="ns")
        self.log_text.config(yscrollcommand=lsb.set)

        self._refresh_recycle_info()
        self._refresh_temp_info()
        self._refresh_wu_info()
        self._refresh_ic_info()

    def _log(self, text: str):
        self.log_text.config(state="normal")
        self.log_text.insert("end", text + "\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def _human(self, n: int) -> str:
        units = ["B", "KB", "MB", "GB", "TB"]
        f = float(n)
        for u in units:
            if f < 1024:
                return f"{f:.2f} {u}"
            f /= 1024
        return f"{f:.2f} PB"

    def _refresh_recycle_info(self):
        try:
            count, size = get_recycle_info()
            self.rb_info_var.set(
                f"当前回收站：{count} 个文件，约 {self._human(size)}")
        except Exception as e:
            self.rb_info_var.set(f"读取失败：{e}")

    def _empty_recycle(self):
        if sys.platform != "win32":
            messagebox.showinfo(APP_NAME, "仅支持 Windows")
            return

        count, size = get_recycle_info()
        msg = (
            "确定要清空回收站吗？\n\n"
            f"当前回收站：{count} 个文件，约 {self._human(size)}\n"
            "清空后无法恢复。"
        )
        if not messagebox.askyesno(APP_NAME, msg):
            self._log("取消清空回收站")
            return

        if not messagebox.askyesno(APP_NAME, "确定要删除这些文件吗，回收站的文件会永久消失（真的很久！）"):
            self._log("取消清空回收站")
            return

        try:
            ok = empty_recycle_bin()
        except Exception as e:
            self._log(f"清空回收站失败：{e}")
            messagebox.showerror(APP_NAME, f"清空回收站失败：{e}")
            return

        if ok:
            self._log("✓ 已清空回收站")
            self._toast("已清空回收站")
            messagebox.showinfo(APP_NAME, "回收站清空成功")
        else:
            self._log("清空回收站失败")
            messagebox.showerror(APP_NAME, "清空回收站失败")

        self._refresh_recycle_info()

    def _refresh_temp_info(self):
        temp_dir = self.tmp_path_var.get().strip() or get_temp_dir()
        try:
            files, total = dir_usage(temp_dir)
            self.tmp_info_var.set(
                f"当前临时文件：{files} 个文件，约 {self._human(total)}")
        except Exception as e:
            self.tmp_info_var.set(f"读取失败：{e}")

    def _clear_temp(self):
        temp_dir = self.tmp_path_var.get().strip() or get_temp_dir()
        if not os.path.isdir(temp_dir):
            messagebox.showerror(APP_NAME, f"目录不存在：{temp_dir}")
            return

        msg = (
            "确定要清空temp吗？\n\n"
            f"目录：{temp_dir}\n"
            "正在运行的文件会自动跳过。"
        )
        if not messagebox.askyesno(APP_NAME, msg):
            self._log("取消清空临时文件")
            return

        if not messagebox.askyesno(APP_NAME, "确定要删除这些文件吗，temp的文件会永久消失（真的很久！）"):
            self._log("取消清空临时文件")
            return

        try:
            ok, skip, errors = clear_dir_contents(temp_dir)
        except Exception as e:
            self._log(f"清空临时文件失败：{e}")
            messagebox.showerror(APP_NAME, f"清空临时文件失败：{e}")
            return

        self._log(f"✓ 临时文件清理完成：成功 {ok} 项，跳过 {skip} 项，失败 {len(errors)} 项")
        for err in errors[:20]:
            self._log(f"  - {err}")

        self._toast(f"临时文件清理完成：成功 {ok}，跳过 {skip}，失败 {len(errors)}")
        messagebox.showinfo(
            APP_NAME,
            f"临时文件清理完成\n成功：{ok}\n跳过（被占用）：{skip}\n失败：{len(errors)}"
        )
        self._refresh_temp_info()

    def _refresh_wu_info(self):
        wu_dir = self.wu_path_var.get().strip() or get_software_distribution_dir()
        try:
            files, total = dir_usage(wu_dir)
            self.wu_info_var.set(
                f"当前更新缓存：{files} 个文件，约 {self._human(total)}")
        except Exception as e:
            self.wu_info_var.set(f"读取失败：{e}")

    def _clear_wu(self):
        wu_dir = self.wu_path_var.get().strip() or get_software_distribution_dir()
        if not os.path.isdir(wu_dir):
            messagebox.showerror(APP_NAME, f"目录不存在：{wu_dir}")
            return

        msg = (
            "确定要清空 Windows 更新缓存吗？\n\n"
            f"目录：{wu_dir}\n"
            "正在运行的文件会自动跳过。\n"
            "建议在系统没有正在安装更新时清理。"
        )
        if not messagebox.askyesno(APP_NAME, msg):
            self._log("取消清空更新缓存")
            return

        if not messagebox.askyesno(APP_NAME, "确定要删除这些文件吗，更新缓存的文件会永久消失（真的很久！）"):
            self._log("取消清空更新缓存")
            return

        try:
            ok, skip, errors = clear_dir_contents(wu_dir)
        except PermissionError:
            self._log("清空更新缓存失败：权限不足，请用管理员身份运行")
            messagebox.showerror(
                APP_NAME,
                "清空更新缓存失败：权限不足。\n请右键以管理员身份运行本程序后再试。"
            )
            return
        except Exception as e:
            self._log(f"清空更新缓存失败：{e}")
            messagebox.showerror(APP_NAME, f"清空更新缓存失败：{e}")
            return

        self._log(f"✓ 更新缓存清理完成：成功 {ok} 项，跳过 {skip} 项，失败 {len(errors)} 项")
        for err in errors[:20]:
            self._log(f"  - {err}")

        self._toast(f"更新缓存清理完成：成功 {ok}，跳过 {skip}，失败 {len(errors)}")
        messagebox.showinfo(
            APP_NAME,
            f"更新缓存清理完成\n成功：{ok}\n跳过（被占用）：{skip}\n失败：{len(errors)}"
        )
        self._refresh_wu_info()

    def _refresh_ic_info(self):
        ic_dir = self.ic_path_var.get().strip() or get_inet_cache_dir()
        try:
            files, total = dir_usage(ic_dir)
            self.ic_info_var.set(
                f"当前 INetCache：{files} 个文件，约 {self._human(total)}")
        except Exception as e:
            self.ic_info_var.set(f"读取失败：{e}")

    def _clear_ic(self):
        ic_dir = self.ic_path_var.get().strip() or get_inet_cache_dir()
        if not os.path.isdir(ic_dir):
            messagebox.showerror(APP_NAME, f"目录不存在：{ic_dir}")
            return

        msg = (
            "确定要清空 INetCache 吗？\n\n"
            f"目录：{ic_dir}\n"
            "正在运行的文件会自动跳过。"
        )
        if not messagebox.askyesno(APP_NAME, msg):
            self._log("取消清空 INetCache")
            return

        if not messagebox.askyesno(APP_NAME, "确定要删除这些文件吗，INetCache 的文件会永久消失（真的很久！）"):
            self._log("取消清空 INetCache")
            return

        try:
            ok, skip, errors = clear_dir_contents(ic_dir)
        except Exception as e:
            self._log(f"清空 INetCache 失败：{e}")
            messagebox.showerror(APP_NAME, f"清空 INetCache 失败：{e}")
            return

        self._log(f"✓ INetCache 清理完成：成功 {ok} 项，跳过 {skip} 项，失败 {len(errors)} 项")
        for err in errors[:20]:
            self._log(f"  - {err}")

        self._toast(f"INetCache 清理完成：成功 {ok}，跳过 {skip}，失败 {len(errors)}")
        messagebox.showinfo(
            APP_NAME,
            f"INetCache 清理完成\n成功：{ok}\n跳过（被占用）：{skip}\n失败：{len(errors)}"
        )
        self._refresh_ic_info()

    def _restart_explorer(self):
        if sys.platform != "win32":
            messagebox.showinfo(APP_NAME, "仅支持 Windows")
            return

        msg = (
            "确定要重载资源管理器吗？\n\n"
            "将结束 explorer.exe 并重新启动。\n"
            "任务栏和桌面会短暂消失，属于正常现象。\n"
            "如果正在复制文件，建议先等复制完成。"
        )
        if not messagebox.askyesno(APP_NAME, msg):
            self._log("取消重载资源管理器")
            return

        if not messagebox.askyesno(APP_NAME, "确定要重载资源管理器吗，桌面和任务栏会短暂消失（真的很久！）"):
            self._log("取消重载资源管理器")
            return

        self._log("正在重载资源管理器...")
        ok, info = restart_explorer()

        if ok:
            self._log(f"✓ {info}")
            self._toast("资源管理器已重载")
            messagebox.showinfo(APP_NAME, "资源管理器已重载")
        else:
            self._log(f"✗ {info}")
            messagebox.showerror(APP_NAME, f"重载资源管理器失败：{info}")


class App(tk.Tk):
    def __init__(self):
        super().__init__()

        self._scale = _get_dpi_scale()

        try:
            self.tk.call("tk", "scaling", (96.0 / 72.0) * self._scale)
        except Exception:
            pass

        _setup_fonts(self, self._scale)

        self.title(f"{APP_NAME}  v{APP_VERSION}")
        w = int(1080 * self._scale)
        h = int(700 * self._scale)
        self.geometry(f"{w}x{h}")
        self.minsize(int(950 * self._scale), int(600 * self._scale))

        try:
            style = ttk.Style(self)
            for name in ("vista", "winnative", "clam", "default"):
                if name in style.theme_names():
                    style.theme_use(name)
                    break
        except Exception:
            pass

        try:
            if os.path.exists(ICON_PATH):
                self.iconbitmap(ICON_PATH)
        except Exception:
            pass

        _ensure_music_dir()

        self.pw_store = PasswordStore(HISTORY_PATH)
        self.dl_store = DownloadStore(DOWNLOAD_HISTORY_PATH)

        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(self, textvariable=self.status_var, anchor="w",
                  relief="sunken", padding=(8, 3)).pack(side="bottom", fill="x")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=10, pady=(10, 6))
        self._nb = nb

        self._img_page = ImagePage(nb)
        self._uuid_page = UuidPage(nb)
        self._pwd_page = PasswordPage(nb, self.pw_store)
        self._hist_page = HistoryPage(nb, self.pw_store)
        self._json_page = JsonPage(nb)
        self._b64_page = Base64Page(nb)
        self._morse_page = MorsePage(nb)
        self._dl_page = DownloadPage(nb, self.dl_store)
        self._caesar_page = CaesarPage(nb)
        self._utf8_page = Utf8Page(nb)
        self._unicode_page = UnicodePage(nb)
        self._color_page = ColorPage(nb)
        self._music_page = MusicPage(nb)
        self._speed_page = SpeedUpPage(nb)

        nb.add(self._img_page, text="  图片转换  ")
        nb.add(self._uuid_page, text="  UUID 生成  ")
        nb.add(self._pwd_page, text="  密码生成  ")
        nb.add(self._hist_page, text="  历史密码  ")
        nb.add(self._json_page, text="  JSON 工具  ")
        nb.add(self._b64_page, text="  Base64  ")
        nb.add(self._morse_page, text="  摩斯电码  ")
        nb.add(self._dl_page, text="  快速下载  ")
        nb.add(self._caesar_page, text="  凯撒密码  ")
        nb.add(self._utf8_page, text="  UTF-8  ")
        nb.add(self._unicode_page, text="  Unicode  ")
        nb.add(self._color_page, text="  颜色代码  ")
        nb.add(self._music_page, text="  音乐盒  ")
        nb.add(self._speed_page, text="  电脑加速  ")

        nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        self._status_job = None

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self):
        try:
            if HAS_PYGAME:
                pygame.mixer.music.stop()
                pygame.mixer.quit()
        except Exception:
            pass
        self.destroy()

    def set_status(self, text: str) -> None:
        self.status_var.set(text)
        if self._status_job:
            try:
                self.after_cancel(self._status_job)
            except Exception:
                pass
        self._status_job = self.after(4000, lambda: self.status_var.set("就绪"))

    def _on_tab_changed(self, event):
        try:
            current = self._nb.nametowidget(self._nb.select())
        except Exception:
            return
        if current is self._hist_page:
            self._hist_page.refresh()
        elif current is self._dl_page:
            self._dl_page.refresh()


def main():
    App().mainloop()


if __name__ == "__main__":
    main()