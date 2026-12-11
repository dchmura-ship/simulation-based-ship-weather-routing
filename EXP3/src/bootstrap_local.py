"""Local dependency bridge; a conventional virtualenv can run main.py directly."""
import sys,runpy,os
from pathlib import Path
root=Path(__file__).resolve().parent
if os.name=='nt':
    dll=root/'vendor'/'runtime'
    if dll.exists():_dll_handle=os.add_dll_directory(str(dll))
sys.path.insert(0,str(root))
script=sys.argv.pop(1);sys.argv[0]=script
runpy.run_path(script,run_name='__main__')
