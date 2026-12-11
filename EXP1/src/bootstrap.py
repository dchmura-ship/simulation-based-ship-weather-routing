"""Prefer bundled dependencies; append local additions without shadowing them."""
import sys, runpy
from pathlib import Path
script=sys.argv.pop(1)
sys.argv[0]=script
runpy.run_path(script,run_name='__main__')
