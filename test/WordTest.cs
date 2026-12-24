// Run in a fresh copy of dist via tools/test-word.ps1. Never show a form or call a dialog.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

class WordTest
{
    const BindingFlags Flags = BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public;
    static Form form;
    static string dest;
    static ToolStripButton button;
    static object Field(object o, string n) { return o.GetType().GetField(n, Flags).GetValue(o); }
    static object Call(string n, params object[] a) { return form.GetType().GetMethod(n, Flags).Invoke(form, a); }
    static object Job { get { return Field(form, "_wordJob"); } }
    static void Check(bool ok, string name) { if (!ok) throw new Exception(name); Console.WriteLine("PASS " + name); }
    static string PathOf(string name) { return Path.Combine(dest, name); }
    static void Open(string name) { Call("OpenFile", PathOf(name + ".pdf")); Check(button.Enabled && !form.Visible, name + " opened hidden"); }
    static void Export(string name, string expected, bool success)
    {
        string output = PathOf(name + ".docx");
        bool? result = null;
        string message = "";
        int ui = Thread.CurrentThread.ManagedThreadId;
        Action<bool,string> notify = delegate(bool ok, string s) {
            if (ui != Thread.CurrentThread.ManagedThreadId) { Console.WriteLine("ERROR wrong thread"); Environment.Exit(2); }
            result = ok; message = s;
        };
        SynchronizationContext.SetSynchronizationContext(new WindowsFormsSynchronizationContext());
        bool started = (bool)Call("StartWord", output, notify);
        object job = Job;
        if (name == "dirty") { Check(!started && result == false && message.Contains(expected) && !File.Exists(output), name); return; }
        Check(started && !(bool)Call("StartWord", output, notify) && button.Text.Contains("取消"), name + " serial");
        if (name == "timeout") job.GetType().GetField("TimeoutMs", Flags).SetValue(job, 1);
        Stopwatch sw = Stopwatch.StartNew();
        bool acted = false;
        while (Job != null)
        {
            Application.DoEvents();
            if (sw.ElapsedMilliseconds > 45000) throw new TimeoutException(name);
            if (!acted && Job != null && (int)Field(job, "ChildPid") > 0)
            {
                if (name == "cancel") button.PerformClick();
                if (name == "race") File.WriteAllText(output, "keep");
                if (name == "close") {
                    FormClosingEventArgs args = new FormClosingEventArgs(CloseReason.UserClosing, false);
                    Call("OnFormClosing", args);
                    Check(args.Cancel, "deferred close");
                }
                acted = true;
            }
            Thread.Sleep(5);
        }
        int pid = (int)Field(job,"ChildPid");
        if (pid > 0) {
            try { using (Process p = Process.GetProcessById(pid)) if (!p.HasExited) throw new Exception("orphan"); }
            catch (ArgumentException) { }
        }
        Console.WriteLine("{0} pid={1} elapsed_ms={2} {3}",name,pid,sw.ElapsedMilliseconds,message);
        Check(Directory.GetFileSystemEntries(dest, ".pdfmini-*").Length == 0, name + " cleanup");
        if (name == "cancel" || name == "close") {
            Check(acted && result == null && !File.Exists(output) && (name == "close" ? form.IsDisposed : button.Enabled && ((ToolStripStatusLabel)Field(form,"_lblMsg")).Text.Contains("取消")), name); return;
        }
        if (name == "race" || name == "existing") Check(File.ReadAllText(output) == "keep", name + " no overwrite");
        else Check(File.Exists(output) == success, name + " output");
        Check(button.Enabled && result == success && message.Contains(expected), name + " feedback");
    }

    [STAThread] static int Main(string[] args)
    {
        try {
            Console.OutputEncoding = new System.Text.UTF8Encoding(false);
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
            Application.EnableVisualStyles();
            SynchronizationContext.SetSynchronizationContext(new WindowsFormsSynchronizationContext());
            dest = args[0];
            string exe = Path.Combine(Application.StartupPath,"PdfMini.exe");
            Assembly app = Assembly.LoadFrom(exe);
            Check(Environment.Is64BitProcess && Environment.OSVersion.Platform == PlatformID.Win32NT && app.GetName().Version.ToString() == "1.3.1.0" && FileVersionInfo.GetVersionInfo(exe).FileVersion == "1.3.1.0", "Windows x64 " + Environment.OSVersion + " " + exe + " 1.3.1.0");
            Type api = app.GetType("PdfMini.PdfApi");
            api.GetMethod("FPDF_InitLibrary").Invoke(null,null);
            form = (Form)Activator.CreateInstance(app.GetType("PdfMini.MainForm"),new object[] {null});
            button = (ToolStripButton)Field(form,"_wordButton");
            Check(!button.Enabled && button.Owner != null && button.Text == "导出为 Word…", "toolbar disabled initially");
            Open("中文 合同 test");
            if (args.Length > 1) { Export("missing", "组件缺失", false); Call("CloseSession"); form.Dispose(); }
            else {
                Export("中文 输出 test", "已导出", true);
                File.WriteAllText(PathOf("existing.docx"),"keep");
                Export("existing", "已存在", false);
                Export("race", "失败", false);
                Call("RotateSelected",90);
                Export("dirty", "另存", false);
                Open("pure"); Export("scan", "没有可编辑正文", false);
                Open("blank"); Export("blank", "没有可编辑正文", false);
                Open("mixed"); Export("mixed", "第 3 页以图片保留", true);
                Open("21-flow"); Export("cancel", "", false); Export("timeout", "超时", false);
                Export("21 flow", "已导出", true);
                Export("close", "", false);
            }
            api.GetMethod("FPDF_DestroyLibrary").Invoke(null,null);
            Console.WriteLine("ALL PASS"); return 0;
        } catch (Exception ex) { Console.WriteLine(ex); return 1; }
    }
}
