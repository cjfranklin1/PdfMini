# PdfMini 1.3.0 — Windows x64 离线转换进程

组件目录 D:\Hermes\Codex\pdfmini\dist\docx，打包白名单相对 dist：docx/node.exe、docx/main.mjs、docx/pdfium.wasm、docx/NOTICE.txt、docx/licenses/**，保持层次，不要依赖 git 跟踪 exe。37 文件 100755797 字节。不捆 Python、Office、WSL、npm 或系统服务。

`"D:\Hermes\Codex\pdfmini\dist\docx\node.exe" "D:\Hermes\Codex\pdfmini\dist\docx\main.mjs" "D:\输入 合同.pdf" "D:\新 输出.docx"`

主程序用应用目录拼绝对路径，ProcessStartInfo.FileName 指向私有 node.exe，Arguments 逐个双引号包裹脚本和两个本地盘绝对路径，禁 shell、CreateNoWindow、清 NODE_OPTIONS/NODE_PATH，工作目录选可信位置，异步读双流，后台串行、限制时间。一次一进程，stdout 单行 UTF-8 JSON，code 与进程退出码一致；成功还须检查目标文件。status 为逐页状态，imagePages 是从 1 起的图片回退页，务必提示 warnings。无 JSON 或异常退出视为失败。

0 成功；2 参数；3 已存在；4 输入读取或签名错误；5 无可编辑正文（纯扫描/空白）；6 引擎、解析或校验失败；7 写入失败。输出父目录须存在、支持硬链接（本地 NTFS）；同目录独占临时文件完成写入和同步后创建目标硬链接，不覆盖。异常强杀可能遗留 .pdfmini-UUID.tmp，建议主调方使用专属任务目录。无 OCR，不把扫描页当作可编辑页。

WSL 构建：Node 24/npm、Python 3、curl、tar、patch，`nice -n 15 ionice -c3 taskset -c 0 bash tools/docx/build.sh /绝对路径/新目录`。仅构建联网。锁定 GenOffice bf8a650e9d46bd5562eb4cf93fc1e3df5ff81751 官方归档，F 五功能补丁（无 trace），npm registry 锁文件及 integrity；Node 官方 v24.18.0 win-x64 ZIP 对 SHASUMS256.txt，解包 exe 与本机相同才复用副本。GenOffice Apache-2.0 修改声明、上游 NOTICE、Node、EmbedPDF/PDFium、npm 许可见组件 NOTICE.txt 与 licenses/。独立 S 不在本组件，当前为逐页原生表；后续可在输出交付前移植 S 的保守合表判定并回归拒拼样本和编辑后分页。
