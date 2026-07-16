@echo off
rem chay-bao-cao.bat — chạy báo cáo sau phiên (đăng ký với Task Scheduler)
cd /d "%~dp0.."
python scripts\daily_report.py
