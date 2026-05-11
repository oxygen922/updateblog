#!/bin/bash
# 启动脚本 - GitHub文章自动更新系统

echo "======================================"
echo "  GitHub文章自动更新系统"
echo "  启动中..."
echo "======================================"

# 切换到脚本所在目录
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR" || exit 1

echo "工作目录: $SCRIPT_DIR"

# 检查Python版本
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python版本: $python_version"

# 检查是否存在虚拟环境
if [ ! -d "venv" ]; then
    echo "创建虚拟环境..."
    python3 -m venv venv
fi

# 激活虚拟环境
echo "激活虚拟环境..."
source venv/bin/activate

# 安装依赖
echo "检查并安装依赖..."
pip install -r requirements.txt -q

# 创建必要的目录
mkdir -p logs temp config

# 设置环境变量（如果.env不存在）
if [ ! -f ".env" ]; then
    echo "创建.env配置文件..."
    cp .env.template .env
    echo "⚠️  请编辑.env文件配置API Keys"
    echo "======================================"
    exit 1
fi

# 启动应用
echo "======================================"
echo "启动服务..."
echo "访问地址: http://localhost:8000"
echo "按 Ctrl+C 停止服务"
echo "======================================"

uvicorn src.app:app --host 0.0.0.0 --port 8000 --reload
