param([switch]$Test, [string]$PythonPath)

$ErrorActionPreference = 'Stop'
$python = $null
$candidates = @($PythonPath) + @((Get-Command python -All -CommandType Application -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source))
foreach ($candidate in $candidates) {
    if (-not $candidate -or $candidate -like '*\Microsoft\WindowsApps\python.exe' -or -not (Test-Path -LiteralPath $candidate)) { continue }
    & $candidate -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>$null
    if ($LASTEXITCODE -eq 0) { $python = $candidate; break }
}
if (-not $python) { throw 'Python was not found. Install Python 3.11+ or provide -PythonPath.' }

Push-Location $PSScriptRoot
try {
    if ($Test) { & $python -m unittest -q } else { & $python server.py }
    exit $LASTEXITCODE
} finally { Pop-Location }
