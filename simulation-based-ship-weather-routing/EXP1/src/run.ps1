$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
python run_full.py @args
exit $LASTEXITCODE
