$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
python experiment.py @args
exit $LASTEXITCODE
