using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Drawing.Printing;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

namespace PdfMini
{
    /// <summary>
    /// 黑白打印验证：同一份彩色 PDF 打印两次（彩色 / 黑白），
    /// 黑白输出的每个像素必须 R==G==B（灰度），彩色的必须有明显色彩。
    /// </summary>
    internal static class GrayTest
    {
        private static int _pass;
        private static int _fail;

        private static void Check(bool ok, string what)
        {
            if (ok) { _pass++; Console.WriteLine("  PASS  " + what); }
            else { _fail++; Console.WriteLine("  FAIL  " + what); }
        }

        private static void Pump(int ms)
        {
            DateTime end = DateTime.UtcNow.AddMilliseconds(ms);
            while (DateTime.UtcNow < end)
            {
                Application.DoEvents();
                System.Threading.Thread.Sleep(5);
            }
        }

        private static object GetField(object o, string name)
        {
            FieldInfo f = o.GetType().GetField(name, BindingFlags.NonPublic | BindingFlags.Instance);
            return f == null ? null : f.GetValue(o);
        }

        private static void SetField(object o, string name, object v)
        {
            FieldInfo f = o.GetType().GetField(name, BindingFlags.NonPublic | BindingFlags.Instance);
            if (f != null) f.SetValue(o, v);
        }

        private static object Call(object o, string name, params object[] args)
        {
            MethodInfo m = o.GetType().GetMethod(name, BindingFlags.NonPublic | BindingFlags.Instance);
            return m == null ? null : m.Invoke(o, args);
        }

        /// <summary>打印一页到 PDF 文件（用 Microsoft Print to PDF）。</summary>
        private static bool PrintTo(MainForm form, string outPdf, bool grayscale, int total)
        {
            if (File.Exists(outPdf)) File.Delete(outPdf);

            NupSettings cfg = new NupSettings();
            cfg.PerSheet = 1;
            cfg.Direction = NupDirection.Auto;
            cfg.GapMm = 0f;
            cfg.DrawBorder = false;
            cfg.OriginalSize = false;
            cfg.Grayscale = grayscale;
            cfg.PageFrom = 1;
            cfg.PageTo = 1;

            SetField(form, "_nup", cfg);
            SetField(form, "_printCursor", 0);
            SetField(form, "_printTo", 1);

            using (PrintDocument pd = new PrintDocument())
            {
                pd.PrinterSettings.PrinterName = "Microsoft Print to PDF";
                if (!pd.PrinterSettings.IsValid)
                {
                    Console.WriteLine("  (跳过打印：没有 Microsoft Print to PDF)");
                    return false;
                }
                pd.PrinterSettings.PrintToFile = true;
                pd.PrinterSettings.PrintFileName = Path.GetFullPath(outPdf);
                pd.DocumentName = "grayscale test";

                MethodInfo ph = typeof(MainForm).GetMethod("PrintNupPage",
                    BindingFlags.NonPublic | BindingFlags.Instance);
                if (ph == null) { Console.WriteLine("  PrintNupPage 不存在"); return false; }

                pd.PrintPage += (PrintPageEventHandler)Delegate.CreateDelegate(
                    typeof(PrintPageEventHandler), form, ph);
                pd.Print();
            }
            return File.Exists(outPdf);
        }

        /// <summary>返回 (最大通道偏差, 有色彩像素占比, 墨量)</summary>
        private static void Measure(string pdf, out int maxDev, out double coloredRatio, out int ink, out string png)
        {
            maxDev = 0; coloredRatio = 0; ink = 0; png = "";
            IntPtr h = PdfApi.FPDF_LoadDocument(PdfApi.Utf8Z(Path.GetFullPath(pdf)), null);
            if (h == IntPtr.Zero) return;
            try
            {
                IntPtr page = PdfApi.FPDF_LoadPage(h, 0);
                if (page == IntPtr.Zero) return;
                try
                {
                    Bitmap bmp = PdfApi.RenderPage(page, 96f / 72f, 0, false);
                    if (bmp == null) return;
                    int colored = 0, total = 0;
                    for (int y = 0; y < bmp.Height; y += 2)
                    {
                        for (int x = 0; x < bmp.Width; x += 2)
                        {
                            Color c = bmp.GetPixel(x, y);
                            int dev = Math.Max(Math.Abs(c.R - c.G), Math.Max(Math.Abs(c.G - c.B), Math.Abs(c.R - c.B)));
                            // 只看有墨的像素，白底不算
                            if (c.R > 245 && c.G > 245 && c.B > 245) continue;
                            total++;
                            if (dev > 12) colored++;
                            if (dev > maxDev) maxDev = dev;
                        }
                    }
                    ink = total;
                    coloredRatio = total == 0 ? 0 : colored / (double)total;

                    png = Path.ChangeExtension(pdf, ".png");
                    bmp.Save(png, ImageFormat.Png);
                    bmp.Dispose();
                }
                finally { PdfApi.FPDF_ClosePage(page); }
            }
            finally { PdfApi.FPDF_CloseDocument(h); }
        }

        [STAThread]
        private static int Main(string[] args)
        {
            string pdf = args.Length > 0 ? args[0] : "test\\gray_src.pdf";
            string outDir = args.Length > 1 ? args[1] : "test";
            if (!File.Exists(pdf)) { Console.WriteLine("找不到 " + pdf); return 2; }

            Console.WriteLine("═══ 黑白打印验证 ═══");
            Console.WriteLine("源: " + pdf + "\n");

            Application.EnableVisualStyles();
            PdfApi.FPDF_InitLibrary();

            MainForm form = new MainForm(null);
            form.StartPosition = FormStartPosition.Manual;
            form.Location = new Point(-6000, -6000);
            form.ShowInTaskbar = false;
            form.Show();
            Pump(500);

            Call(form, "OpenFile", Path.GetFullPath(pdf));
            Pump(1500);

            object sess = GetField(form, "_s");
            if (sess == null) { Check(false, "会话已建立"); form.Close(); return 1; }
            int total = (int)sess.GetType().GetProperty("Count").GetValue(sess, null);
            Check(total >= 1, "源文档已打开（" + total + " 页）");

            string offPdf = Path.Combine(outDir, "gray_off.pdf");
            string onPdf = Path.Combine(outDir, "gray_on.pdf");

            Check(PrintTo(form, offPdf, false, total), "彩色打印成功 → " + Path.GetFileName(offPdf));
            Check(PrintTo(form, onPdf, true, total), "黑白打印成功 → " + Path.GetFileName(onPdf));

            int devOff, devOn, inkOff, inkOn;
            double ratioOff, ratioOn;
            string pngOff, pngOn;
            Measure(offPdf, out devOff, out ratioOff, out inkOff, out pngOff);
            Measure(onPdf, out devOn, out ratioOn, out inkOn, out pngOn);

            Console.WriteLine("\n  彩色输出: 最大通道偏差=" + devOff + "  彩色像素占比=" + (ratioOff * 100).ToString("F1") + "%  墨量=" + inkOff);
            Console.WriteLine("  黑白输出: 最大通道偏差=" + devOn + "  彩色像素占比=" + (ratioOn * 100).ToString("F1") + "%  墨量=" + inkOn);

            Check(inkOff > 500, "彩色输出有实际内容（墨量 " + inkOff + "）");
            Check(inkOn > 500, "黑白输出有实际内容，不是空白（墨量 " + inkOn + "）");
            Check(ratioOff > 0.10, "彩色输出确实有颜色（" + (ratioOff * 100).ToString("F1") + "% 像素带色）");
            Check(devOn == 0, "黑白输出每个像素 R==G==B（最大偏差 " + devOn + "）");
            Check(ratioOn < 0.01, "黑白输出没有彩色像素（" + (ratioOn * 100).ToString("F2") + "%）");
            Check(Math.Abs(inkOn - inkOff) < inkOff * 0.35,
                "黑白没有丢内容（墨量 " + inkOn + " vs 彩色 " + inkOff + "）");

            form.Close();
            Pump(200);

            Console.WriteLine("\n═══════════════════════════════");
            Console.WriteLine("结果：" + _pass + " 通过 / " + _fail + " 失败");
            return _fail == 0 ? 0 : 1;
        }
    }
}
