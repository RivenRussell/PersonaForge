# PersonaForge MVP Release Checklist

## Automated Gates

- [ ] Backend tests pass: `D:\Anaconda\envs\personaforge\python.exe -m pytest -v`
- [ ] Backend security/privacy tests pass: `D:\Anaconda\envs\personaforge\python.exe -m pytest tests/security -v`
- [ ] Performance smoke tests pass: `D:\Anaconda\envs\personaforge\python.exe -m pytest tests/performance -v -m performance`
- [ ] Frontend tests pass: `npm.cmd run test`
- [ ] Frontend typecheck passes: `npm.cmd run typecheck`
- [ ] Frontend build passes: `npm.cmd run build`
- [ ] Playwright MVP E2E passes: `npm.cmd run e2e`
- [ ] Local provider mock path passes.
- [ ] Cloud provider mock path passes without real credentials or charges.
- [ ] Privacy log and API redaction checks pass.
- [ ] Persona data deletion closure passes.
- [ ] Golden question evaluation passes.
- [ ] Isolated real-data smoke passes: `PowerShell -ExecutionPolicy Bypass -File scripts\real-data-smoke.ps1 -Reset`

## Manual Acceptance

- [ ] 20-50 authorized real questions recorded and accepted.
- [ ] Real-data UI acceptance completed using `docs/release/real-data-acceptance.md`.
- [ ] Optional real cloud smoke completed or explicitly skipped.
- [ ] No P0/P1 bugs remain open.

## Product Boundary Notes

- PersonaForge does not decrypt WeChat databases.
- PersonaForge does not fine-tune, LoRA-train, distill, or otherwise train models.
- Cloud provider testing before real credentials are provided is accepted only through mock-mode tests.
