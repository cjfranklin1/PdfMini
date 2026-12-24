#!/usr/bin/env python3
"""打发布包：release/PdfMini-<ver>-win-x64.zip

用法：
    python3 tools/pack_release.py            # 版本号自动从 src/AssemblyInfo.cs 读
    python3 tools/pack_release.py 1.3.0      # 指定版本

打包前必须已经 build 过（dist/PdfMini.exe 是新的）。脚本会核对 exe 版本号是否
等于要打的版本，不符直接报错——防止把旧 exe 打进新包。
"""
import hashlib
import os
import re
from pathlib import Path
import subprocess
import tempfile
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RELEASE_DIR = os.path.join(ROOT, "release")

# 必带
CORE = ["dist/PdfMini.exe", "dist/pdfium.dll", "README.md", "CHANGELOG.md",
        "LICENSE", "NOTICE.md"]
# 逐项列出 licenses/**，更新依赖时同步清单，不打包额外文件。
DOCX = [
    "docx/node.exe", "docx/main.mjs", "docx/pdfium.wasm", "docx/NOTICE.txt",
    "docx/pdfmini-ocr.exe", "docx/OCR-NOTICES.txt",
    "docx/licenses/@embedpdf-pdfium@2.15.1-LICENSE",
    "docx/licenses/@embedpdf-pdfium@2.15.1-LICENSE.pdfium",
    "docx/licenses/@nodable-entities@3.1.0-entities.license",
    "docx/licenses/GenOffice-LICENSE",
    "docx/licenses/GenOffice-LICENSE-LOBE-ICONS.txt",
    "docx/licenses/GenOffice-LICENSE-LUCIDE.txt",
    "docx/licenses/GenOffice-LICENSE-SILERO-VAD.txt",
    "docx/licenses/GenOffice-LICENSE-UNICODE.txt",
    "docx/licenses/GenOffice-LICENSE-WORDNET.txt",
    "docx/licenses/GenOffice-NOTICE",
    "docx/licenses/anynum@1.0.1-LICENSE",
    "docx/licenses/bidi-js@1.0.3-LICENSE.txt",
    "docx/licenses/core-util-is@1.0.3-LICENSE",
    "docx/licenses/fast-xml-builder@1.3.2-LICENSE",
    "docx/licenses/fast-xml-parser@5.12.1-LICENSE",
    "docx/licenses/immediate@3.0.6-LICENSE.txt",
    "docx/licenses/inherits@2.0.4-LICENSE",
    "docx/licenses/is-unsafe@2.0.3-LICENSE",
    "docx/licenses/isarray@1.0.0-README.md",
    "docx/licenses/jszip@3.10.1-LICENSE.markdown",
    "docx/licenses/lie@3.3.0-license.md",
    "docx/licenses/node.txt",
    "docx/licenses/pako@1.0.11-LICENSE",
    "docx/licenses/path-expression-matcher@1.6.2-LICENSE",
    "docx/licenses/process-nextick-args@2.0.1-license.md",
    "docx/licenses/readable-stream@2.3.8-LICENSE",
    "docx/licenses/safe-buffer@5.1.2-LICENSE",
    "docx/licenses/setimmediate@1.0.5-LICENSE.txt",
    "docx/licenses/string_decoder@1.1.1-LICENSE",
    "docx/licenses/strnum@2.5.1-LICENSE",
    "docx/licenses/utif2@4.1.0-LICENSE",
    "docx/licenses/util-deprecate@1.0.2-LICENSE",
    "docx/licenses/xml-naming@0.3.1-LICENSE",
]


def detect_version():
    path = os.path.join(ROOT, "src", "AssemblyInfo.cs")
    with open(path, encoding="utf-8") as f:
        m = re.search(r'AssemblyFileVersion\("([\d.]+)"\)', f.read())
    if not m:
        raise SystemExit("读不到 AssemblyFileVersion，请手动指定版本号")
    return ".".join(m.group(1).split(".")[:3])


def exe_version(path):
    """使用 Windows 文件属性，避免误读引用程序集版本。"""
    ps = "powershell.exe"
    if os.name != "nt":
        ps = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
        path = subprocess.check_output(["wslpath", "-w", path], text=True).strip()
    literal = path.replace("'", "''")
    return subprocess.check_output(
        [ps, "-NoProfile", "-NonInteractive", "-Command",
         f"(Get-Item -LiteralPath '{literal}' -ErrorAction Stop).VersionInfo.FileVersion"],
        text=True, timeout=30).strip()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    ver = args[0] if args else detect_version()
    name = f"PdfMini-{ver}-win-x64.zip"
    out = os.path.join(RELEASE_DIR, name)

    if ver != detect_version():
        raise SystemExit("目标版本与 AssemblyFileVersion 不符")
    files = {rel.removeprefix("dist/"): Path(ROOT, rel) for rel in CORE}
    files.update({rel: Path(ROOT, "dist", rel) for rel in DOCX})
    for rel, p in files.items():
        if not p.is_file() or not p.stat().st_size or p.resolve() != p:
            raise SystemExit(f"缺失、为空或链接文件: {rel}")
    version = exe_version(str(files["PdfMini.exe"]))
    if version != ver + ".0":
        raise SystemExit(f"主程序版本 {version!r} 与 {ver} 不符，请重新 build")
    print(f"  dist/PdfMini.exe 版本: {version}")

    os.makedirs(RELEASE_DIR, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=RELEASE_DIR) as tmp:
        staged = os.path.join(tmp, name)
        with zipfile.ZipFile(staged, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for rel, p in files.items():
                z.write(p, rel)
        with zipfile.ZipFile(staged) as z:
            if z.namelist() != list(files) or z.testzip() is not None:
                raise SystemExit("压缩包清单或 CRC 校验失败")
        os.replace(staged, out)

    size = os.path.getsize(out)
    sha = hashlib.sha256(open(out, "rb").read()).hexdigest()

    shafile = os.path.join(RELEASE_DIR, "sha256.txt")
    lines = []
    if os.path.exists(shafile):
        with open(shafile, encoding="utf-8") as f:
            lines = [l for l in f.read().splitlines()
                     if l.strip() and name not in l]
    lines.append(f"{sha}  {name}")
    with open(shafile, "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(lines)) + "\n")

    print(f"  打包完成: release/{name}")
    print(f"  {size:,} bytes | {len(files)} 个文件")
    print(f"  sha256 {sha}")
    return out


if __name__ == "__main__":
    main()
