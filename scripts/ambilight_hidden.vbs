' Hidden launcher for the Evnia Ambilight driver + Live Studio.
' Usage (autostart):  wscript.exe //B //NoLogo "<repo>\scripts\ambilight_hidden.vbs"
'
' Why not .venv\Scripts\pythonw.exe: the uv venv trampoline spawns the base *console* python.exe
' plus a conhost.exe, which is what produced the flashing window on 29 Nov. Instead we start the
' base interpreter's GUI-subsystem pythonw.exe (path from .venv\pyvenv.cfg "home") and hand it the
' venv packages via PYTHONPATH. wscript is itself GUI-subsystem, so no console exists anywhere.
' Single instance: Windows lets two ThreadingHTTPServer sockets share :8765 (SO_REUSEADDR),
' so the port is NOT a guard. Refuse to start if any interpreter already runs this repo's ambilight.py.
Option Explicit
Dim fso, sh, root, cfg, line, home, pyw, script, env, f, wmi, running
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
root = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))
cfg = root & "\.venv\pyvenv.cfg"
script = root & "\ambilight.py"
If Not fso.FileExists(cfg) Or Not fso.FileExists(script) Then WScript.Quit 2

Set wmi = GetObject("winmgmts:\\.\root\cimv2")
Set running = wmi.ExecQuery("SELECT ProcessId FROM Win32_Process WHERE CommandLine LIKE '%evnia-vlc-ambiglow%ambilight.py%' AND Name LIKE 'python%'")
If running.Count > 0 Then WScript.Quit 0

home = ""
Set f = fso.OpenTextFile(cfg, 1)
Do While Not f.AtEndOfStream
  line = f.ReadLine
  If LCase(Left(Trim(line), 4)) = "home" Then home = Trim(Mid(line, InStr(line, "=") + 1))
Loop
f.Close
pyw = home & "\pythonw.exe"
If home = "" Or Not fso.FileExists(pyw) Then WScript.Quit 3

Set env = sh.Environment("Process")
env("PYTHONPATH") = root & "\.venv\Lib\site-packages"
env("PYTHONUTF8") = "1"
sh.CurrentDirectory = root
sh.Run """" & pyw & """ """ & script & """", 0, False
