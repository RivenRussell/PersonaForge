$ErrorActionPreference = "Stop"

$Python = "D:\Anaconda\envs\personaforge\python.exe"

& $Python -m pytest -v
& $Python -m pytest tests/security -v
& $Python -m pytest tests/performance -v -m performance

Push-Location frontend
try {
    npm.cmd run test
    npm.cmd run typecheck
    npm.cmd run build
    npm.cmd run e2e
}
finally {
    Pop-Location
}
