Import("env")
import runpy
from pathlib import Path

script = Path(env.subst("$PROJECT_DIR")) / "tools" / "prepara_schede.py"
runpy.run_path(str(script))["prepare"]()
