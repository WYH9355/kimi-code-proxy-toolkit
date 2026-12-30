' 无黑框启动 Kimi Code：确保专用内核在跑（17890），再拉起 Kimi Code Canary
Set sh = CreateObject("WScript.Shell")
base = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = base
sh.Run "pythonw """ & base & "\kimi-kernel.py"" start", 0, True
