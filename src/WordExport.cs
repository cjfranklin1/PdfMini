using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using System.Xml;

namespace PdfMini
{
    internal sealed partial class MainForm
    {
        private ToolStripButton _wordButton;
        private WordJob _wordJob;
        private bool _closeAfterWord;

        private string WordProblem()
        {
            if (_s == null || _s.Count == 0) return "请先打开 PDF。";
            if (_s.Dirty || _s.BasePath == null) return "请先将页面改动另存为 PDF，再导出 Word。";
            return null;
        }

        private void WordClick(object sender, EventArgs args)
        {
            if (_wordJob != null) { CancelWord(); return; }
            string problem = WordProblem();
            if (problem != null) { MessageBox.Show(this, problem, "导出为 Word"); return; }
            using (SaveFileDialog dialog = new SaveFileDialog())
            {
                dialog.Title = "导出为 Word（请选择新文件，不覆盖）";
                dialog.Filter = "Word 文档 (*.docx)|*.docx";
                dialog.DefaultExt = "docx";
                dialog.OverwritePrompt = false;
                dialog.RestoreDirectory = true;
                dialog.InitialDirectory = Path.GetDirectoryName(_s.BasePath);
                dialog.FileName = Path.GetFileNameWithoutExtension(_s.BasePath) + ".docx";
                if (dialog.ShowDialog(this) != DialogResult.OK) return;
                StartWord(dialog.FileName, delegate(bool ok, string message) {
                    MessageBox.Show(this, message, "导出为 Word", MessageBoxButtons.OK,
                        ok ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
                });
            }
        }

        private void CancelWord()
        {
            _wordJob.Cancel();
            _wordButton.Text = "正在取消…";
            _wordButton.Enabled = false;
        }

        private bool StartWord(string target, Action<bool,string> notify)
        {
            if (_wordJob != null) return false;
            string problem = WordProblem();
            if (problem != null) { notify(false, problem); return false; }
            WordJob job = new WordJob(_s.BasePath, target, _s.Count);
            _wordJob = job;
            _wordButton.Text = "取消 Word 导出";
            _wordButton.ToolTipText = "正在转换：" + Path.GetFileName(_s.BasePath);
            BackgroundWorker worker = new BackgroundWorker();
            worker.DoWork += delegate(object s, DoWorkEventArgs e) { e.Result = job.Run(); };
            worker.RunWorkerCompleted += delegate(object s, RunWorkerCompletedEventArgs e) {
                worker.Dispose();
                _wordJob = null;
                _wordButton.Text = "导出为 Word…";
                _wordButton.Enabled = _s != null && _s.Count > 0;
                _wordButton.ToolTipText = "离线导出当前已保存的 PDF（不含 OCR）";
                if (_closeAfterWord) { _closeAfterWord = false; Close(); return; }
                if (e.Error is OperationCanceledException) { _lblMsg.Text = "已取消 Word 导出"; return; }
                notify(e.Error == null, e.Error == null ? (string)e.Result : "导出失败：" + e.Error.Message);
            };
            worker.RunWorkerAsync();
            return true;
        }
    }

    internal sealed class WordJob
    {
        private readonly string source, target;
        private readonly int pages;
        private int state; // 0 running, 1 cancelled, 2 committing
        internal volatile int ChildPid;
        internal int TimeoutMs = 600000;
        internal WordJob(string input, string output, int count)
        {
            source = input; target = output; pages = count;
        }
        internal void Cancel() { Interlocked.CompareExchange(ref state, 1, 0); }
        private void CheckCancel()
        {
            if (Volatile.Read(ref state) == 1) throw new OperationCanceledException();
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        private static extern bool CreateDirectory(string path, IntPtr security);

        private static bool Local(string path)
        {
            return path.Length > 3 && path[1] == ':' && path[2] == '\\' && path.IndexOf(':', 2) < 0
                && path.IndexOf('"') < 0 && new DriveInfo(path.Substring(0, 3)).DriveType != DriveType.Network;
        }

        internal string Run()
        {
            CheckCancel();
            if (!Local(source) || !Local(target) || !target.EndsWith(".docx", StringComparison.OrdinalIgnoreCase))
                throw new IOException("请使用本地磁盘的 PDF 和 .docx 路径。");
            if (File.Exists(target) || Directory.Exists(target)) throw new IOException("目标已存在，请换一个文件名。");
            string dir = Path.Combine(Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location), "docx");
            foreach (string file in new string[] { "node.exe", "main.mjs", "pdfium.wasm" })
                if (!File.Exists(Path.Combine(dir, file))) throw new IOException("转换组件缺失，请恢复完整的 docx 目录：" + file);
            string work = Path.Combine(Path.GetDirectoryName(target), ".pdfmini-" + Guid.NewGuid().ToString("N"));
            string output = Path.Combine(work, "out.docx");
            if (!CreateDirectory(work, IntPtr.Zero)) throw new IOException("无法创建临时目录，请检查路径长度和写权限。");
            try
            {
                Reply reply = ConvertFile(dir, output);
                CheckCancel();
                Validate(output);
                string message = "已导出 " + pages + " 页：\n" + target;
                if (reply.imagePages.Length > 0) message += "\n第 " + string.Join("、", reply.imagePages) + " 页以图片保留，文字不可编辑（无 OCR）。";
                if (reply.warnings.Length > 0) message += "\n" + string.Join("\n", reply.warnings);
                if (Interlocked.CompareExchange(ref state, 2, 0) != 0) throw new OperationCanceledException();
                File.Move(output, target); // Same volume, never replace a concurrent writer.
                return message;
            }
            finally
            {
                File.Delete(output);
                foreach (string tmp in Directory.GetFiles(work, ".pdfmini-*.tmp")) File.Delete(tmp);
                Directory.Delete(work);
            }
        }

        private sealed class Reply
        {
            public int? code { get; set; }
            public int pid { get; set; }
            public int pages { get; set; }
            public string platform { get; set; }
            public string arch { get; set; }
            public string version { get; set; }
            public int[] imagePages { get; set; }
            public string[] warnings { get; set; }
            public string[] status { get; set; }
        }

        private Reply ConvertFile(string dir, string output)
        {
            ProcessStartInfo si = new ProcessStartInfo(Path.Combine(dir, "node.exe"));
            si.Arguments = "\"" + Path.Combine(dir, "main.mjs") + "\" \"" + source + "\" \"" + output + "\"";
            si.WorkingDirectory = dir;
            si.CreateNoWindow = true;
            si.UseShellExecute = false;
            si.RedirectStandardOutput = si.RedirectStandardError = true;
            si.StandardOutputEncoding = si.StandardErrorEncoding = Encoding.UTF8;
            si.EnvironmentVariables.Remove("NODE_OPTIONS");
            si.EnvironmentVariables.Remove("NODE_PATH");
            si.EnvironmentVariables["PATH"] = "";
            using (Process p = Process.Start(si))
            {
                try
                {
                    ChildPid = p.Id;
                    Stopwatch clock = Stopwatch.StartNew();
                    var stdout = p.StandardOutput.ReadToEndAsync();
                    var stderr = p.StandardError.ReadToEndAsync();
                    if (!p.HasExited) p.PriorityClass = ProcessPriorityClass.BelowNormal;
                    while (!p.WaitForExit(80))
                    {
                        CheckCancel();
                        if (clock.ElapsedMilliseconds >= TimeoutMs) throw new TimeoutException("转换超时，请拆分 PDF 后重试。");
                    }
                    CheckCancel();
                    stderr.Wait();
                    string json = stdout.Result.Trim();
                    if (json.Length == 0 || json.Contains("\n")) throw new InvalidDataException("转换组件未返回有效结果。");
                    Reply reply = new JavaScriptSerializer().Deserialize<Reply>(json);
                    if (reply == null || reply.pid != ChildPid || reply.code != p.ExitCode || reply.platform != "win32" ||
                        reply.arch != "x64" || reply.version != "1.3.0") throw new InvalidDataException("转换组件响应或版本不匹配。");
                    switch (p.ExitCode)
                    {
                        case 0: break;
                        case 2: throw new IOException("转换路径参数无效。");
                        case 3: throw new IOException("输出文件已存在。");
                        case 4: throw new IOException("无法读取源 PDF，请检查文件是否可用。");
                        case 5: throw new IOException("没有可编辑正文（纯扫描或空白 PDF，不支持 OCR）。");
                        case 7: throw new IOException("写入失败，请检查本地 NTFS 磁盘空间及权限。");
                        default: throw new IOException("无法解析或校验文档，请检查 PDF 是否加密或损坏。");
                    }
                    if (reply.pages != pages || reply.status == null || reply.status.Length != pages ||
                        reply.warnings == null || reply.imagePages == null) throw new InvalidDataException("转换页数或状态不符。");
                    return reply;
                }
                finally
                {
                    if (!p.HasExited)
                    {
                        try { p.Kill(); } catch (InvalidOperationException) { if (!p.HasExited) throw; }
                        p.WaitForExit();
                    }
                }
            }
        }

        private void Validate(string path)
        {
            using (ZipArchive zip = new ZipArchive(File.OpenRead(path), ZipArchiveMode.Read))
            {
                ZipArchiveEntry doc = zip.GetEntry("word/document.xml");
                if (doc == null || zip.GetEntry("[Content_Types].xml") == null || zip.GetEntry("_rels/.rels") == null)
                    throw new InvalidDataException("Word 文件结构不完整。");
                bool body = false, text = false;
                using (Stream stream = doc.Open())
                using (XmlReader xml = XmlReader.Create(stream, new XmlReaderSettings { XmlResolver = null, DtdProcessing = DtdProcessing.Prohibit }))
                {
                    while (xml.Read())
                    {
                        CheckCancel();
                        if (xml.NodeType != XmlNodeType.Element || xml.NamespaceURI != "http://schemas.openxmlformats.org/wordprocessingml/2006/main") continue;
                        if (xml.LocalName == "body") body = true;
                        if (body && xml.LocalName == "t" && !string.IsNullOrWhiteSpace(xml.ReadString())) text = true;
                    }
                }
                if (!text) throw new InvalidDataException("Word 文件中没有可编辑正文。");
            }
        }
    }
}
