"""Convenient one-command launcher for GameDealPulse."""
import os
import shutil
import uvicorn
from src.config import settings


def ensure_env_file():
    """Creates .env from .env.example if not present so the app starts immediately."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.join(base_dir, ".env")
    example_path = os.path.join(base_dir, ".env.example")
    if not os.path.exists(env_path) and os.path.exists(example_path):
        shutil.copyfile(example_path, env_path)
        print("Created default .env from .env.example")


if __name__ == "__main__":
    ensure_env_file()
    print(f"Starting {settings.app_name} at http://127.0.0.1:{settings.app_port}")
    uvicorn.run(
        "src.main:app",
        host="127.0.0.1",
        port=settings.app_port,
        reload=False,
    )
