@echo off
rem day-len-github.bat — Đồng bộ TOÀN BỘ hệ thống lên GitHub của bạn (1 click)
rem Repo: https://github.com/huynhquocthang1805/tradingview.git
rem An toàn: .gitignore đã loại RISK.local.md, settings.local.json, nhật ký cá nhân.
cd /d "%~dp0"
where git >nul 2>nul || (echo [LOI] Chua cai Git for Windows & pause & exit /b 1)

rem Tam thoi doi ten .git cua repo con de day duoc noi dung day du
if exist "tradingview-mcp\.git" ren "tradingview-mcp\.git" ".git-vendor"

if not exist ".git" git init -b main
git add -A
git -c user.name="Thang Huynh" -c user.email="quocthanghuynh180504@gmail.com" commit -m "He thong giao dich OCB Invest — dong bo day du tu may" 
git remote remove origin 2>nul
git remote add origin https://github.com/huynhquocthang1805/tradingview.git
git push -u origin main --force
set PUSHERR=%ERRORLEVEL%

rem Tra lai .git cua repo con
if exist "tradingview-mcp\.git-vendor" ren "tradingview-mcp\.git-vendor" ".git"

if %PUSHERR%==0 (echo [OK] Da day toan bo len GitHub!) else (echo [LOI] Push that bai — dang nhap GitHub khi trinh duyet hien ra roi chay lai.)
pause
