using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Linq;
using System.Reflection;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("LMU Spider Sense Setup")]
[assembly: AssemblyProduct("LMU Spider Sense")]
[assembly: AssemblyDescription("Le Mans Ultimate overlay based on TinyPedal")]
[assembly: AssemblyVersion("2.0.1.0")]
class Setup {
    static string T(string zh,string en) {
        return System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName=="zh"?zh:en;
    }
    const string Name = "LMU Spider Sense", Product = "LMU Spider Sense.exe";
    const string Reg = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\LMU Spider Sense";
    const string Run = @"Software\Microsoft\Windows\CurrentVersion\Run";
    static readonly string Root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs",Name);
    static readonly string App = Path.Combine(Root,Product);
    static readonly string Label = T("LMU 蜘蛛感应",Name);
    static readonly string Shortcut = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),Label+".lnk");
    static readonly string Desktop = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),Label+".lnk");
    static string Quote(string s) { return "\"" + s + "\""; }
    static void Link(string file,bool remove) {
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link = shell.CreateShortcut(file);
        if(File.Exists(file) && !String.Equals(link.TargetPath, App, StringComparison.OrdinalIgnoreCase))return;
        if(remove) { if(File.Exists(file)) File.Delete(file); return; }
        link.TargetPath=App; link.WorkingDirectory=Root; link.Description="LMU Spider Sense  -  Based on TinyPedal";
        link.Save();
    }
    static void CheckPath(string dir) {
        for(var d=new DirectoryInfo(dir); d!=null; d=d.Parent)
            if(d.Exists && (d.Attributes & FileAttributes.ReparsePoint)!=0) throw new IOException("Unexpected folder link: "+d.Name);
    }
    static void CheckClosed() {
        if(Process.GetProcessesByName(Name).Any()) throw new IOException(T("请先在系统托盘退出 LMU 蜘蛛感应，然后重试。","Quit LMU Spider Sense from the system tray and try again."));
    }
    static bool Yes(string text) {
        return MessageBox.Show(text,Name,MessageBoxButtons.YesNo,MessageBoxIcon.Question)==DialogResult.Yes;
    }
#if REMOVE
    static int Work(string[] args) {
        bool quiet=args.Contains("/quiet");
        if(!args.Contains("/cleanup")) {
            if(!quiet && !Yes(T("卸载 LMU 蜘蛛感应？将保留你的设置。","Uninstall LMU Spider Sense? Your settings will be kept.")))return 0;
            CheckClosed();
            string temp=Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString("N")+".exe");
            File.Copy(Application.ExecutablePath,temp);
            Process.Start(temp,"/cleanup"+(quiet?" /quiet":""));
            return 0;
        }
        CheckClosed();
        CheckPath(Root);
        if(!Directory.Exists(Root))return 0;
        using(var key=Registry.CurrentUser.OpenSubKey(Reg))
            if(key==null || (string)key.GetValue("InstallLocation")!=Root)throw new IOException("Unknown installation.");
        using(var key=Registry.CurrentUser.OpenSubKey(Run,true))
            if(key!=null && (string)key.GetValue(Name)==Quote(App)+" --startup")key.DeleteValue(Name,false);
        Link(Desktop,true);Link(Shortcut,true);
        using(var input=new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("files"))) {
            var dirs=new System.Collections.Generic.HashSet<string>();
            for(string entry;(entry=input.ReadLine())!=null;) {
                string file=Path.GetFullPath(Path.Combine(Root,entry));
                if(!file.StartsWith(Root+"\\",StringComparison.OrdinalIgnoreCase))throw new IOException("Invalid package path");
                string d=Path.GetDirectoryName(file);
                CheckPath(d);
                for(;d!=Root;d=Path.GetDirectoryName(d))dirs.Add(d);
                if(File.Exists(file))File.Delete(file);
            }
            foreach(string dir in dirs.OrderByDescending(x=>x.Length))
                if(Directory.Exists(dir)&&!Directory.EnumerateFileSystemEntries(dir).Any())Directory.Delete(dir);
        }
        for(int i=0;i<20;i++) {
            try {File.Delete(Path.Combine(Root,"Uninstall.exe"));break;}
            catch(IOException) {if(i==19)throw; System.Threading.Thread.Sleep(100);}
        }
        if(!Directory.EnumerateFileSystemEntries(Root).Any())Directory.Delete(Root);
        Registry.CurrentUser.DeleteSubKey(Reg,false);
        if(!quiet) MessageBox.Show(T("已卸载，设置已保留。","Uninstalled. Your settings were kept."),Name);
        return 0;
    }
#else
    static void Extract(string dir) {
        using(var archive=new ZipArchive(Assembly.GetExecutingAssembly().GetManifestResourceStream("payload"),ZipArchiveMode.Read)) {
            foreach(var entry in archive.Entries) {
                string file=Path.GetFullPath(Path.Combine(dir,entry.FullName));
                if(!file.StartsWith(dir+"\\",StringComparison.OrdinalIgnoreCase))throw new IOException("Invalid package path");
                Directory.CreateDirectory(Path.GetDirectoryName(file));
                using(var output=File.Open(file,FileMode.CreateNew,FileAccess.Write))
                using(var input=entry.Open())input.CopyTo(output);
            }
        }
        if(!File.Exists(Path.Combine(dir,Product))) throw new IOException("Incomplete package.");
    }
    static int Work(string[] args) {
        if(!Environment.Is64BitOperatingSystem)throw new IOException("64-bit Windows is required.");
        if(args.Contains("/verify")) {
            string tmp=Path.Combine(Path.GetTempPath(),"HUD-"+Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(tmp);
            try{
                Extract(tmp);
                var info=new ProcessStartInfo(Path.Combine(tmp,Product),"--self-check"){WorkingDirectory=tmp,UseShellExecute=false};
                info.EnvironmentVariables["LOCALAPPDATA"]=tmp;
                info.EnvironmentVariables["QT_QPA_PLATFORM"]="offscreen";
                using(var app=Process.Start(info)){app.WaitForExit();return app.ExitCode;}
            }finally{Directory.Delete(tmp,true);}
        }
        bool quiet=args.Contains("/quiet");
        if(!quiet&&!Yes(T("为当前用户安装 LMU 蜘蛛感应 2.0.1？\n\n"+Root+"\n\n基于 TinyPedal  ·  GPL v3 或更高版本\n附源代码和许可证，将添加开始菜单和桌面快捷方式。","Install LMU Spider Sense 2.0.1 for this account?\n\n"+Root+"\n\nBased on TinyPedal  ·  GPL v3 or later\nIncludes source and license notices. Adds Start menu and desktop shortcuts."))) return 0;
        CheckClosed();CheckPath(Root);
        if(Directory.Exists(Root))throw new IOException(T("安装目录已存在，请先在 Windows 设置中卸载旧版本。将保留你的设置。","Installation folder already exists. Uninstall the previous version in Windows Settings first. Your HUD settings will be kept."));
        string staging=Root+"-"+Guid.NewGuid().ToString("N");
        Directory.CreateDirectory(staging);
        try {Extract(staging); Directory.Move(staging,Root);}
        finally {if(Directory.Exists(staging))Directory.Delete(staging,true);}
        using(var key=Registry.CurrentUser.CreateSubKey(Reg)) {
            key.SetValue("DisplayName",T("LMU 蜘蛛感应",Name)); key.SetValue("DisplayIcon",App);
            key.SetValue("DisplayVersion","2.0.1"); key.SetValue("InstallLocation",Root);
            key.SetValue("UninstallString",Quote(Path.Combine(Root,"Uninstall.exe")));
            key.SetValue("NoModify",1); key.SetValue("NoRepair",1);
        }
        Link(Shortcut,false); Link(Desktop,false);
        if(!quiet&&Yes(T("安装完成。现在启动 LMU 蜘蛛感应并在系统托盘运行吗？","Installation complete. Start LMU Spider Sense in the system tray now?")))
            Process.Start(new ProcessStartInfo(App){WorkingDirectory=Root});
        return 0;
    }
#endif
    [STAThread] static int Main(string[] args) {
        try {return Work(args);}
        catch(Exception e) {
            if(!args.Contains("/quiet")&&!args.Contains("/verify"))MessageBox.Show(e.Message,Name,MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
}
