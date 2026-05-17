$ErrorActionPreference = "Stop"

python -m pytest -v

Push-Location frontend
try {
  npm run test
  npm run typecheck
  npm run build
  npm run e2e
}
finally {
  Pop-Location
}
