import os
from pathlib import Path
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["STOCKPILOT_HOME"] = tempfile.mkdtemp(prefix="stockpilot-tests-")
os.environ.pop("DATABASE_URL", None)
