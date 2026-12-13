' Hidden launcher for the Evnia Ambilight Studio desktop app.
' Starts the base GUI-subsystem interpreter with the venv packages on PYTHONPATH,
' so no console window ever appears. The venv's own pythonw.exe is a byte copy
' of python.exe (no GUI subsystem), which is why this uses the uv base pythonw.
Option Explicit
Dim fso, sh, root, cfg, line, home, pyw, script, env, f

Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
root = fso.GetParentFolderName(WScript.ScriptFullName)
script = root & "\studio_app.py"
If Not fso.FileExists(script) Then WScript.Quit 2

' Base interpreter path from the venv's pyvenv.cfg "home"
home = ""
Set f = fso.OpenTextFile(root & "\.venv\pyvenv.cfg", 1)
Do While Not f.AtEndOfStream
  line = f.ReadLine
  If LCase(Left(Trim(line), 4)) = "home" Then home = Trim(Mid(line, InStr(line, "=") + 1))
Loop
f.Close
If home = "" Then WScript.Quit 3
pyw = home & "\pythonw.exe"
If Not fso.FileExists(pyw) Then WScript.Quit 4

' Single instance: refuse if an app instance is already running
Set wmi = GetObject("winmgmts:\\.\root\cimv2")
Set running = wmi.ExecQuery( _
  "SELECT ProcessId FROM Win32_Process WHERE CommandLine LIKE '%studio_app.py%' AND Name LIKE 'python%'")
If running.Count > 0 Then WScript.Quit 0

Set env = sh.Environment("Process")
env("PYTHONPATH") = root & "\.venv\Lib\site-packages"
env("PYTHONUTF8") = "1"
sh.CurrentDirectory = root
sh.Run """" & pyw & """ """ & script & """", 0, False
