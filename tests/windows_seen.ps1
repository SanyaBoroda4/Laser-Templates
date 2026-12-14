# For tests/test_courier.py: what could be a console or terminal window on the screen right now.
# Prints one line each: "window:<class>:<handle>" for every visible top-level console or Windows Terminal window, and
# "process:<name>:<id>" for every Windows Terminal process and every console host that is not headless.
# Plain ASCII, Windows PowerShell 5.1.
Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class WindowsSeen {
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    public static List<string> List() {
        var found = new List<string>();
        EnumWindows((h, l) => {
            if (IsWindowVisible(h)) {
                var s = new StringBuilder(256);
                GetClassName(h, s, 256);
                var c = s.ToString();
                if (c == "ConsoleWindowClass" || c == "CASCADIA_HOSTING_WINDOW_CLASS") { found.Add("window:" + c + ":" + h.ToInt64()); }
            }
            return true;
        }, IntPtr.Zero);
        return found;
    }
}
"@
foreach ($w in [WindowsSeen]::List()) { $w }
foreach ($p in (Get-Process -Name OpenConsole, WindowsTerminal -ErrorAction SilentlyContinue)) { "process:" + $p.ProcessName + ":" + $p.Id }
