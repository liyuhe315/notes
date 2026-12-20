@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo 未检测到虚拟环境，正在创建并安装依赖...
  python -m venv .venv
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)

echo.
echo ============================================
echo   树洞已启动，请访问：
echo   http://127.0.0.1:3000/249210317/
echo   关闭此窗口即停止服务
echo ============================================
echo.
".venv\Scripts\python.exe" app.py
pause
