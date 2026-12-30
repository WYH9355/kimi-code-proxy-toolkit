@echo off
setlocal
rem Double-click: ensure dedicated kernel (17890) is running, then launch Kimi Code Canary, no black window
wscript //nologo "%~dp0start-kimi.vbs"
exit /b 0
