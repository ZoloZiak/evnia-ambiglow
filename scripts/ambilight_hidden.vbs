' Hidden launcher for the Evnia Ambilight driver + Live Studio.
' Usage (autostart):  wscript.exe //B //NoLogo "<repo>\scripts\ambilight_hidden.vbs"
' wscript is a GUI-subsystem host, so no console is ever allocated; Run(..., 0, False)
' starts the venv pythonw.exe hidden and returns immediately.
' A second instance exits on its own: ambilight.py binds 127.0.0.1:8765 first and fails if it is taken.
Option Explicit
Dim fso, sh, root, pyw, script
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
root = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))
pyw = root & "\.venv\Scripts\pythonw.exe"
script = root & "\ambilight.py"
If Not fso.FileExists(pyw) Or Not fso.FileExists(script) Then WScript.Quit 2
sh.CurrentDirectory = root
sh.Run """" & pyw & """ """ & script & """", 0, False
