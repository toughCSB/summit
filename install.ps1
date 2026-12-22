$ErrorActionPreference = "Stop"

$SrcDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Targets = @(
    (Join-Path $HOME ".agents\skills\summit"),
    (Join-Path $HOME ".claude\skills\summit")
)
if (Test-Path (Join-Path $HOME ".grok\skills")) {
    $Targets += (Join-Path $HOME ".grok\skills\summit")
}

foreach ($Target in $Targets) {
    if (Test-Path $Target) {
        Remove-Item -Recurse -Force $Target
    }
    New-Item -ItemType Directory -Force -Path (Join-Path $Target "references") | Out-Null
    New-Item -ItemType Directory -Force -Path (Join-Path $Target "scripts") | Out-Null

    Copy-Item (Join-Path $SrcDir "SKILL.md") (Join-Path $Target "SKILL.md") -Force
    Copy-Item (Join-Path $SrcDir "references\*.md") (Join-Path $Target "references\") -Force
    Copy-Item (Join-Path $SrcDir "scripts\*.py") (Join-Path $Target "scripts\") -Force
}

python -B -m unittest discover -s (Join-Path $Targets[0] "scripts") -p "test_*.py" -v
if ($LASTEXITCODE -ne 0) {
    throw "Summit unit tests failed."
}

Write-Host ""
Write-Host "Summit skill installed:"
Write-Host "  - Shared hub (AGY / Codex / OMO): $($Targets[0])"
Write-Host "  - Claude Code / Grok mirror:      $($Targets[1])"
