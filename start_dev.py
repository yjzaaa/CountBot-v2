#!/usr/bin/env python3
"""
CountBot 应用启动脚本
开发模式启动，支持热重载
前端以源码形式启动（Vite 开发服务器），支持本地网络 IP 监控
"""

import os
import sys
import subprocess
import signal
import atexit
import time
import threading
import re
from pathlib import Path

# Windows 平台强制 UTF-8 编码，避免 GBK 编码错误
if sys.platform == "win32":
    os.environ["PYTHONIOENCODING"] = "utf-8"
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleCP(65001)
        kernel32.SetConsoleOutputCP(65001)
    except Exception:
        pass

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# 全局变量
frontend_process = None
frontend_port = None


def install_dependencies(frontend_dir: Path, npm_cmd: str) -> bool:
    """安装前端依赖"""
    print(f"[前端] 正在安装依赖，请稍候...")
    try:
        result = subprocess.run(
            [npm_cmd, "install"],
            cwd=str(frontend_dir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore"
        )
        if result.returncode == 0:
            print(f"[前端] 依赖安装完成")
            return True
        else:
            print(f"[前端] 依赖安装失败: {result.stderr}")
            return False
    except Exception as e:
        print(f"[前端] 依赖安装出错: {e}")
        return False


def start_frontend_dev_server(frontend_dir: Path, npm_cmd: str) -> tuple[subprocess.Popen, int]:
    """启动前端 Vite 开发服务器（源码模式），返回进程和实际端口"""
    global frontend_port
    
    env = os.environ.copy()
    env["NODE_ENV"] = "development"
    
    # 使用 shell=True 在 Windows 上能更好地工作
    if sys.platform == "win32":
        process = subprocess.Popen(
            f"{npm_cmd} run dev",
            cwd=str(frontend_dir),
            env=env,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="ignore",
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
        )
    else:
        process = subprocess.Popen(
            [npm_cmd, "run", "dev"],
            cwd=str(frontend_dir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="ignore",
            preexec_fn=os.setsid
        )
    
    # 从输出中提取实际端口
    port = 5173  # 默认端口
    start_time = time.time()
    while time.time() - start_time < 30:  # 最多等待30秒
        line = process.stdout.readline()
        if line:
            line = line.strip()
            # 检测端口占用情况
            match = re.search(r'http://localhost:(\d+)/', line)
            if match:
                port = int(match.group(1))
                frontend_port = port
            # 输出前端日志
            if 'Local:' in line or 'Network:' in line or 'ready' in line.lower():
                print(f"[前端] {line}")
            elif 'error' in line.lower():
                print(f"[前端错误] {line}")
        # 检测到 ready 就可以继续了
        if 'ready' in line.lower():
            break
        time.sleep(0.1)
    
    # 继续在新线程中输出日志
    def stream_remaining():
        try:
            for line in iter(process.stdout.readline, ''):
                if line:
                    line = line.strip()
                    if 'error' in line.lower() or 'fail' in line.lower():
                        print(f"[前端错误] {line}")
        except:
            pass
    
    threading.Thread(target=stream_remaining, daemon=True).start()
    
    return process, port


def cleanup():
    """清理函数：停止前端进程"""
    global frontend_process
    if frontend_process and frontend_process.poll() is None:
        try:
            if sys.platform == "win32":
                frontend_process.terminate()
                frontend_process.wait(timeout=3)
            else:
                os.killpg(os.getpgid(frontend_process.pid), signal.SIGTERM)
        except Exception:
            try:
                frontend_process.kill()
            except:
                pass


def open_browser(url: str, delay: float = 2.0):
    """延迟打开浏览器"""
    def _open():
        import webbrowser
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:
            pass
    threading.Thread(target=_open, daemon=True).start()


def main():
    """启动应用（开发模式）"""
    import uvicorn
    from backend.utils.network import get_local_ips
    
    global frontend_process, frontend_port
    
    # 配置
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    
    # 获取本地 IP 地址
    local_ips = get_local_ips()
    
    # 注册清理函数
    atexit.register(cleanup)
    
    # 启动前端开发服务器（源码模式）
    frontend_dir = project_root / "frontend"
    actual_frontend_port = None
    
    if frontend_dir.exists() and (frontend_dir / "package.json").exists():
        print("=" * 60)
        print("启动前端开发服务器（源码模式）...")
        print("=" * 60)
        
        # 检测包管理器
        import shutil
        if (frontend_dir / "package-lock.json").exists():
            npm_cmd = "npm"
        elif (frontend_dir / "pnpm-lock.yaml").exists() and shutil.which("pnpm"):
            npm_cmd = "pnpm"
        elif (frontend_dir / "yarn.lock").exists() and shutil.which("yarn"):
            npm_cmd = "yarn"
        else:
            npm_cmd = "npm"
        
        # 检查是否需要安装依赖
        if not (frontend_dir / "node_modules").exists():
            if not install_dependencies(frontend_dir, npm_cmd):
                print("[前端] 依赖安装失败，将回退到静态文件模式")
        
        try:
            frontend_process, actual_frontend_port = start_frontend_dev_server(frontend_dir, npm_cmd)
            print(f"[前端] 开发服务器 PID: {frontend_process.pid}")
            if actual_frontend_port != 5173:
                print(f"[前端] 注意：端口 5173 被占用，实际使用端口 {actual_frontend_port}")
        except Exception as e:
            print(f"[前端] 启动失败: {e}")
            print("[前端] 将回退到静态文件模式")
    
    # 打印启动信息
    print("\n" + "=" * 60)
    print("CountBot 开发模式启动中...")
    print("=" * 60)
    
    try:
        print("服务器启动完成！")
        print("=" * 60)
        print(f"后端地址: http://localhost:{port}")
        
        if host in ["0.0.0.0", "::"]:
            if local_ips:
                for ip in local_ips:
                    print(f"Network: http://{ip}:{port}")
        else:
            if local_ips:
                print(f"提示: 如需从其他设备访问，请设置 HOST=0.0.0.0")
                print(f"可用网络 IP: {', '.join(local_ips)}")
        
        if actual_frontend_port:
            print("-" * 60)
            print(f"前端开发服务器: http://localhost:{actual_frontend_port}")
            # 自动打开浏览器
            open_browser(f"http://localhost:{actual_frontend_port}")
        
        print("-" * 60)
        print("热重载已启用 - 文件更改将自动重启")
        print("按下 Ctrl+C 停止服务器")
        print("=" * 60)
        
        # 故障排查提示
        if actual_frontend_port:
            print("\n[提示] 如果前端无法访问:")
            print("      1. 检查 Windows 防火墙是否阻止了 Node.js")
            print("      2. 尝试使用无痕模式访问")
            print(f"      3. 确认访问地址: http://localhost:{actual_frontend_port}")
            print()
        
        # 启动后端服务器（开发模式）
        uvicorn.run(
            "backend.app:app",
            host=host,
            port=port,
            reload=True,
            reload_dirs=["backend"],
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\nReceived keyboard interrupt")
    except Exception as e:
        print(f"\nServer error: {e}")
        raise
    finally:
        cleanup()
        print("Application shutdown complete")


if __name__ == "__main__":
    main()
