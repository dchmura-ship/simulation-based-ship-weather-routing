"""Optional local Codex dependency bridge. Normal users use run.ps1 and .venv."""
import sys,runpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
script=sys.argv.pop(1);sys.argv[0]=script
runpy.run_path(script,run_name='__main__')
