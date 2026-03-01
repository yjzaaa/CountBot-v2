"""
测试服务器启动脚本
用于 Playwright E2E 测试
"""

import sys
import os
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# 设置环境变量
os.environ["ENV"] = "test"
os.environ["LOG_LEVEL"] = "INFO"

# 启动应用
from backend.app import app
import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
        log_level="info",
        reload=False
    )
