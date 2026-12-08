import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path(os.getenv("STOCKPILOT_HOME", ROOT / "runtime")).resolve()
RUNTIME.mkdir(parents=True, exist_ok=True)
for folder in ("datasets", "runs", "models"):
    (RUNTIME / folder).mkdir(exist_ok=True)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///" + (RUNTIME / "registry.db").as_posix())
SEED = 20261205
HORIZON = 28
