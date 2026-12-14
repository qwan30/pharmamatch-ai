param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Targets = @("dp-bootstrap"))
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:DBT_SEND_ANONYMOUS_USAGE_STATS = "false"
$tools = Join-Path $env:LOCALAPPDATA "Codex/brain/pharmamatch-wp01"
$env:PATH = "$tools/go/bin;$tools;$env:PATH"
Push-Location (Join-Path $PSScriptRoot "../..")
try {
    $makeProgram = Get-Command make -ErrorAction SilentlyContinue
    if (!$makeProgram) { $makeProgram = Get-Command mingw32-make }
    & $makeProgram.Source @Targets
    if ($LASTEXITCODE -ne 0) { throw "Data checks failed with exit code $LASTEXITCODE" }
} finally {
    Pop-Location
}
