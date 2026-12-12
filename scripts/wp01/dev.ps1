param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Targets = @("health"))
$ErrorActionPreference = "Stop"
$tools = Join-Path $env:LOCALAPPDATA "Codex/brain/pharmamatch-wp01"
$env:PATH = "$tools/go/bin;$tools;$tools/golangci-lint-2.16.0-windows-amd64;$env:USERPROFILE/go/bin;$env:PATH"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
Push-Location (Join-Path $PSScriptRoot "../..")
try {
    $makeProgram = Get-Command make -ErrorAction SilentlyContinue
    if (!$makeProgram) { $makeProgram = Get-Command mingw32-make }
    & $makeProgram.Source @Targets
    if ($LASTEXITCODE -ne 0) { throw "WP01 checks failed with exit code $LASTEXITCODE" }
} finally {
    Pop-Location
}
