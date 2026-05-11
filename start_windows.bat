@echo off
REM 切换到脚本所在目录
cd /d "%~dp0"

echo ======================================
echo   GitHub文章自动更新系统
echo   启动中...
echo ======================================
echo.

echo 工作目录: %CD%
echo.

echo 正在启动服务...
echo 访问地址: http://localhost:8000
echo 按 Ctrl+C 停止服务
echo ======================================
echo.

python -m uvicorn src.app:app --host 0.0.0.0 --port 8000 --reload
