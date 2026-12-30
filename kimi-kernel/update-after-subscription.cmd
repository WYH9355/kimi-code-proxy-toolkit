@echo off
setlocal
rem FlClash 更新订阅后双击本文件：重新生成 home/config.yaml 并重启 Kimi 专用内核
cd /d "%~dp0"
python "%~dp0kimi-kernel.py" regen-restart
ping -n 3 127.0.0.1 >nul
