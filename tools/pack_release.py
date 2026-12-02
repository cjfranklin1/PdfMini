#!/usr/bin/env python3
"""打发布包：release/PdfMini-<ver>-win-x64.zip

用法：
    python3 tools/pack_release.py            # 版本号自动从 src/AssemblyInfo.cs 读
    python3 tools/pack_release.py 1.2.0      # 指定版本

打包前必须已经 build 过（dist/PdfMini.exe 是新的）。脚本会核对 exe 版本号是否
等于要打的版本，不符直接报错——防止把旧 exe 打进新包。
"""
import hashlib
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RELEASE_DIR = os.path.join(ROOT, "release")

# 必带
CORE = ["dist/PdfMini.exe", "dist/pdfium.dll", "README.md", "CHANGELOG.md",
        "LICENSE", "NOTICE.md"]
# 自检程序（跟历史发布包保持一致）
TOOLS = ["DlgShot.exe", "EngineTest.exe", "LinkTest.exe", "NupE2E.exe",
         "NupTest.exe", "UiTest.exe", "GrayTest.exe"]


def detect_version():
    path = os.path.join(ROOT, "src", "AssemblyInfo.cs")
    with open(path, encoding="utf-8") as f:
        m = re.search(r'AssemblyFileVersion\("([\d.]+)"\)', f.read())
    if not m:
        raise SystemExit("读不到 AssemblyFileVersion，请手动指定版本号")
    return ".".join(m.group(1).split(".")[:3])


def exe_version(path):
    """从 exe 资源段里捞 FileVersion 串（如 1.2.0.0）。"""
    with open(path, "rb") as f:
        data = f.read()
    return sorted({v.decode() for v in re.findall(rb"1\.\d+\.\d+\.\d+", data)})


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    ver = args[0] if args else detect_version()
    name = f"PdfMini-{ver}-win-x64.zip"
    out = os.path.join(RELEASE_DIR, name)

    exe = os.path.join(ROOT, "dist/PdfMini.exe")
    if not os.path.exists(exe):
        raise SystemExit("dist/PdfMini.exe 不存在，先跑 build.cmd")
    vers = exe_version(exe)
    if vers and ver + ".0" not in vers:
        raise SystemExit(
            f"dist/PdfMini.exe 的版本是 {vers}，和要打的 {ver} 不符\n"
            f"先把 src/AssemblyInfo.cs 改成 {ver}.0 并重新 build")
    print(f"  dist/PdfMini.exe 版本: {', '.join(vers) or '未识别'}")

    files = []
    for rel in CORE:
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            raise SystemExit(f"缺文件: {rel}")
        files.append(p)
    missing = []
    for t in TOOLS:
        p = os.path.join(ROOT, "dist", t)
        if os.path.exists(p):
            files.append(p)
        else:
            missing.append(t)
    if missing:
        print(f"  (跳过未构建的自检程序: {', '.join(missing)})")

    if os.path.exists(out):
        os.remove(out)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in files:
            z.write(f, os.path.basename(f))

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
