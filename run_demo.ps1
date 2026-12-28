# Offline demo: mock agents + fake test runner. Add -FailOnce to see the healing loop.
param([switch]$FailOnce)
Set-Location -Path $PSScriptRoot
$vpy = if (Test-Path ".\.venv\Scripts\python.exe") { ".\.venv\Scripts\python.exe" } else { "python" }
if ($FailOnce) { $env:QE_DEMO_FAIL_ONCE = "1"; Remove-Item "samples\demo-framework\target" -Recurse -Force -ErrorAction SilentlyContinue }
& $vpy -m qe_agent --config qe_config.demo.json run DEMO-1 --no-publish
Remove-Item Env:\QE_DEMO_FAIL_ONCE -ErrorAction SilentlyContinue
