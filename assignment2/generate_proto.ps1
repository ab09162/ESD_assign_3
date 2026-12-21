$python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
if (Test-Path $python) {
    & $python -c "import sys, grpc_tools; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)" 2>$null
    if ($LASTEXITCODE -eq 0) {
        & $python -m assignment2.generate_proto
        exit $LASTEXITCODE
    }
}

Write-Host "Using the Python 3.12 Docker image to generate protobuf code."
docker compose --profile tools run --rm proto-generator
exit $LASTEXITCODE
