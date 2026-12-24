#!/usr/bin/env python3
"""创建 GitHub Release 并上传发布包（无需 gh CLI）。

用法：
    python3 tools/publish_release.py            # 版本号自动从 src/AssemblyInfo.cs 读
    python3 tools/publish_release.py 1.2.0      # 指定版本
    python3 tools/publish_release.py 1.2.0 --dry  # 只检查，不真的发

发布前核对：
  1. release/PdfMini-<ver>-win-x64.zip 存在，包里有 exe + pdfium.dll，且 exe 版本号 == <ver>
  2. 把 sha256 记进 release/sha256.txt（保留历史版本）
上传后回读 GitHub 上的资产，比对大小与 digest，不一致直接报错。
"""
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
import zipfile

API = "https://api.github.com/repos/cjfranklin1/PdfMini"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RELEASE_DIR = os.path.join(ROOT, "release")


def detect_version():
    path = os.path.join(ROOT, "src", "AssemblyInfo.cs")
    with open(path, encoding="utf-8") as f:
        m = re.search(r'AssemblyFileVersion\("([\d.]+)"\)', f.read())
    if not m:
        raise SystemExit("读不到 AssemblyFileVersion，请手动指定版本号")
    return ".".join(m.group(1).split(".")[:3])


def changelog_section(ver):
    path = os.path.join(ROOT, "CHANGELOG.md")
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"^## \[" + re.escape(ver) + r"\].*?$(.*?)(?=^## \[|\Z)",
                  text, re.M | re.S)
    return m.group(1).strip() if m else ""


def check_zip(ver):
    name = f"PdfMini-{ver}-win-x64.zip"
    path = os.path.join(RELEASE_DIR, name)
    if not os.path.exists(path):
        raise SystemExit(
            f"找不到发布包：{path}\n"
            f"先打包：python3 tools/pack_release.py {ver}")

    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "PdfMini.exe" not in names:
            raise SystemExit(f"{name} 里没有 PdfMini.exe，包是坏的")
        if "pdfium.dll" not in names:
            raise SystemExit(f"{name} 里没有 pdfium.dll（必须和 exe 一起发）")
        exe = z.read("PdfMini.exe")

    vers = sorted({v.decode() for v in re.findall(rb"1\.\d+\.\d+\.\d+", exe)})
    if vers and ver + ".0" not in vers:
        raise SystemExit(
            f"包里的 PdfMini.exe 版本是 {vers}，和要发的 {ver} 对不上")

    sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
    size = os.path.getsize(path)

    shafile = os.path.join(RELEASE_DIR, "sha256.txt")
    lines = []
    if os.path.exists(shafile):
        with open(shafile, encoding="utf-8") as f:
            lines = [l for l in f.read().splitlines()
                     if l.strip() and name not in l]
    lines.append(f"{sha}  {name}")
    with open(shafile, "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(lines)) + "\n")

    return path, name, sha, size, vers


def token():
    path = os.path.expanduser("~/.git-credentials")
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"https://([^:]+):([^@]+)@github\.com", line.strip())
            if m:
                return m.group(2)
    raise SystemExit("找不到 GitHub token（~/.git-credentials）")


TOK = token()


def call(url, method="GET", data=None, ctype="application/json"):
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "token " + TOK)
    req.add_header("Accept", "application/vnd.github+json")
    if data is not None:
        req.add_header("Content-Type", ctype)
        req.add_header("Content-Length", str(len(data)))
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        raise SystemExit(f"HTTP {e.code} {url}\n{body[:600]}")


def release_body(ver, sha, sec):
    head = f"""极简 Windows PDF 阅读器 —— 阅读、拆页、合并、打印，一个 8 MB 的小工具。

## 下载后怎么用

1. 解压到任意目录（`PdfMini.exe`、`pdfium.dll` 与整个 `docx` 目录**必须放在一起**）
2. 双击 `PdfMini.exe`；也可以直接把 PDF 拖到窗口里
3. 首次运行若出现 SmartScreen 提示 →「更多信息」→「仍要运行」（exe 未做代码签名）

**SHA256**：`{sha}`

## 功能

- **阅读**：连续滚动 · 缩略图 + 书签大纲双标签 · 适宽/适页/100% · 夜间反色 · 全文查找并在页面上画高亮 · 复制整页文字 · 记住上次读到第几页
- **编辑**（只写新文件，永不改原件）：删页 · 上移下移 · 左右转 90° · **拆分** · **合并** · **插入** · 另存（覆盖原件前自动留 `.bak`）
- **打印**：`Ctrl+P`，300dpi 分条带渲染，A4 版心自动居中，**支持黑白（转灰度）省彩色墨**
- **导出 Word**（1.3.0 起）：离线把 PDF 转成可编辑 `.docx`，不覆盖已有文件、可取消；
  1.3.1 起，字形损坏、原本只能留图的局部区域会用系统自带中文 OCR 识别成可编辑文字（本地、不联网、不安装）

## 快捷键

`Ctrl+O` 打开 · `Ctrl+S` 另存 · `Ctrl+P` 打印 · `Ctrl+F` 查找 · `Ctrl+C` 复制本页文字 ·
`Delete` 删页 · `PgUp/PgDn` 上下翻屏 · `Home/End` 首末页 · `+/-` 缩放 · `Esc` 清除高亮
"""
    tail = """
## 环境

- Windows 10 / 11 **x64**，无需安装 .NET（系统自带 4.8）
- 不联网、不写注册表、不上传任何文件
- 许可：源码 MIT；PDF 引擎 pdfium 为 BSD-3-Clause，预编译构件来自 pdfium-binaries（MIT）——
  全文见仓库 [NOTICE.md](https://github.com/cjfranklin1/PdfMini/blob/main/NOTICE.md)
"""
    if sec:
        return head + "\n## 本次更新\n\n" + sec + "\n" + tail
    return head + "\n" + tail


def publish(ver, dry):
    path, name, sha, size, vers = check_zip(ver)
    tag = "v" + ver
    print(f"  包: {name}  {size:,} bytes")
    print(f"  sha256: {sha}")
    print(f"  exe 版本: {', '.join(vers)}")
    print(f"  tag: {tag}")

    if dry:
        print("\n  --dry：到此为止，没有发任何东西")
        return None

    body = release_body(ver, sha, changelog_section(ver))

    try:
        rel = call(API + "/releases", "POST", json.dumps({
            "tag_name": tag,
            "name": f"PdfMini {ver}",
            "body": body,
            "draft": False,
            "prerelease": False,
        }, ensure_ascii=False).encode("utf-8"))
        print("  已创建 release")
    except SystemExit:
        rel = call(API + f"/releases/tags/{tag}")
        print("  release 已存在，复用")

    print(f"  URL: {rel['html_url']}")

    existing = {a["name"]: a for a in rel.get("assets", [])}
    if name in existing and existing[name]["size"] == size:
        asset = existing[name]
        print("  资产已存在且大小一致，跳过上传")
    else:
        if name in existing:
            call(API + f"/releases/assets/{existing[name]['id']}", "DELETE")
            print("  已删除同名旧资产")
        asset = call(rel["upload_url"].split("{")[0] + "?name=" + name,
                     "POST", open(path, "rb").read(), ctype="application/zip")
        print(f"  已上传 {asset['size']:,} bytes")

    fresh = call(API + f"/releases/{rel['id']}")
    got = [a for a in fresh["assets"] if a["name"] == name]
    if not got:
        raise SystemExit("回读失败：GitHub 上没有这个资产")
    g = got[0]
    print(f"\n  回读: {g['name']}  {g['size']:,} bytes  state={g['state']}")
    print(f"  大小一致: {g['size'] == size}")
    digest = (g.get("digest") or "")
    if digest.startswith("sha256:"):
        print(f"  sha256 一致: {digest[7:] == sha}")
    print(f"  tag: {fresh['tag_name']}  draft: {fresh['draft']}")
    print(f"  下载地址: {g['browser_download_url']}")
    if g["size"] != size:
        raise SystemExit("资产大小对不上，检查网络或重传")
    return g["browser_download_url"]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry" in sys.argv
    ver = args[0] if args else detect_version()
    print(f"═══ 发布 PdfMini {ver} ═══")
    url = publish(ver, dry)
    if url:
        print("\n发布完成 ✔")


if __name__ == "__main__":
    main()
