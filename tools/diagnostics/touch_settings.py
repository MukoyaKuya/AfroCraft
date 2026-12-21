
from pathlib import Path

settings_path = Path(__file__).resolve().parents[2] / "config" / "settings" / "base.py"
settings_path.touch()
print(f"Touched {settings_path}")
