"""从项目根目录启动 ../bigfive_service（需在 bigfive_service 目录下加载模型）。"""
import subprocess
import sys
from pathlib import Path

BIGFIVE_DIR = Path(__file__).resolve().parent.parent / "bigfive_service"

if not (BIGFIVE_DIR / "api.py").is_file():
    raise SystemExit(f"未找到大五人格服务：{BIGFIVE_DIR / 'api.py'}")

subprocess.run([sys.executable, "api.py"], cwd=BIGFIVE_DIR, check=True)
