#Requires -Version 5.1
<#
.SYNOPSIS
    Pre-ship verification gate for this repo. One pass/fail pipeline.

.DESCRIPTION
    Runs, fail-fast:
      1. byte-compile      - every .py under app/ src/ scripts/ tests/ parses
      2. structure ratchet - fleet_ratchets.structure_ratchet: fails when a file passes
                             1,000 lines, a function 100 lines, a directory 40 modules
                             or src/ imports app/, beyond the committed baseline, or
                             when a root folder falls outside the declared shape.
                             Exit 3 = "not confirmed" (git unusable, unparseable file,
                             unknown shape): a failure, never a pass.
      3. instruction ratchet - fleet_ratchets.instruction_ratchet: fails when a prompt-audit
                             lint rule's hit count in CLAUDE.md / AGENTS.md / skills
                             rises above the committed baseline, or a file passes its
                             size cap. Exit 3 = "not confirmed" (git unusable, an
                             unreadable file, an unclosed fence): a failure, never a pass.
      4. doc refs ratchet  - fleet_ratchets.doc_refs_ratchet: fails when README.md, CLAUDE.md
                             or docs/**/*.md names a repo path, module or relative link
                             that does not exist, beyond the committed baseline. Exit 3 =
                             "not confirmed" (git unusable, a non-UTF-8 file, an unclosed
                             fence): a failure, never a pass.
      5. dead code ratchet - fleet_ratchets.dead_code_ratchet: fails when a Python function,
                             class or method that nothing refers to is not in the
                             committed baseline. Exit 3 = "not confirmed" (git unusable,
                             a .py file that does not parse): a failure, never a pass.
      6. static ratchet    - fleet_ratchets.static_ratchet: fails on a duplicated block, an
                             unused import or variable, or a likely-bug / security pattern
                             (jscpd + ruff) not in the committed baseline. Needs Node (npx)
                             and ruff in the venv. Exit 3 = "not confirmed" (no npx, ruff
                             missing, a detector that could not run): a failure, never a pass.
      7. docs ratchet      - fleet_ratchets.docs_ratchet: fails when README.md grows past its size
                             budget, or README.md / docs/**/*.md gains an issue reference, a
                             dated heading or a changelog heading, beyond the committed
                             baseline. Exit 3 = "not confirmed" (git unusable, a non-UTF-8
                             file, an unclosed fence): a failure, never a pass.
      8. comment ratchet   - fleet_ratchets.comment_ratchet: fails when a source file's count of
                             `#NNN` issue references in comments rises above the committed
                             baseline. Exit 3 = "not confirmed" (git unusable, a file that
                             cannot be scanned): a failure, never a pass.
      9. conventions ratchet - fleet_ratchets.conventions_ratchet: fails when a file's hit count
                             for an enabled rule (a spawn without CREATE_NO_WINDOW, a print()
                             in app/ or src/, a hardcoded drive path, a blocking subprocess
                             call without timeout=) rises above the
                             committed baseline. Exit 3 = "not confirmed" (git unusable, a
                             .py file that does not parse): a failure, never a pass.
     10. request budget ratchet - fleet_ratchets.request_budget_ratchet: fails when a file's
                             count for a polling or background-loop rule (a fixed-rate
                             poll, a poll under 2 s, a short unwatched server loop, a
                             default-pool call, a missing timing middleware) rises above
                             the committed baseline. Exit 3 = "not confirmed" (git
                             unusable, a file that cannot be read): a failure, never a pass.
     11. runtime write ratchet - fleet_ratchets.runtime_write_ratchet: fails when a Python
                             file gains a write target resolving under a code folder
                             beyond the committed baseline. Exit 3 = "not confirmed" (a
                             new target it cannot resolve): a failure, never a pass.
     11b. glossary ratchet - fleet_ratchets.glossary_ratchet: fails when a tracked file gains a
                             word the fleet glossary or GLOSSARY.md lists under _Avoid_, or a
                             glossary entry is malformed. Exit 3 = "not confirmed": a failure.
     11c. personal data ratchet - fleet_ratchets.personal_data_ratchet: fails when a tracked file
                             gains a local user path, an email address, the owner's handle or a
                             word from the machine-local term list, beyond the committed
                             baseline. Exit 3 = "not confirmed" (no term list to read): a failure.
     11d. port host ratchet - fleet_ratchets.port_host_ratchet: fails when a script or code file
                             gains a port or machine-local host literal beyond the committed
                             baseline. Exit 3 = "not confirmed": a failure, never a pass.
     11e. clean tree ratchet - fleet_ratchets.clean_tree_ratchet: runs scripts/smoke_start.py and
                             fails when that start changes `git status` beyond the committed
                             baseline. Exit 3 = "not confirmed" (the smoke did not run or
                             exit 0): a failure, never a pass.
     12. pytest          - the unit suite, bracketed by the runtime write probe
                             (--snapshot before, --probe after): fails on any untracked
                             or ignored file the tests left under a code folder

    Anchors to the repo root, so run it from anywhere:
      powershell -File scripts/verify-before-ship.ps1
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "[FAIL] .venv not found at $py" -ForegroundColor Red
    Write-Host "       Create it and run: $py -m pip install -r requirements.txt" -ForegroundColor Red
    exit 1
}

. (Join-Path $PSScriptRoot "box_lock_gate.ps1"); Enter-BoxLockGate

function Invoke-Stage {
    param([string]$Name, [scriptblock]$Body)
    Write-Host ""
    Write-Host ">> $Name" -ForegroundColor Cyan
    & $Body
    # Any non-zero exit fails the gate, including the ratchet's exit 3 ("not confirmed").
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[FAIL] $Name (exit $LASTEXITCODE)" -ForegroundColor Red
        exit 1
    }
    Write-Host "[PASS] $Name" -ForegroundColor Green
}

Invoke-Stage "byte-compile"      { & $py -m compileall -q app src scripts tests }
Invoke-Stage "structure ratchet" { & $py -m fleet_ratchets.structure_ratchet }
Invoke-Stage "instruction ratchet" { & $py -m fleet_ratchets.instruction_ratchet }
Invoke-Stage "doc refs ratchet" { & $py -m fleet_ratchets.doc_refs_ratchet }
Invoke-Stage "dead code ratchet" { & $py -m fleet_ratchets.dead_code_ratchet }
Invoke-Stage "static ratchet" { & $py -m fleet_ratchets.static_ratchet }
Invoke-Stage "docs ratchet" { & $py -m fleet_ratchets.docs_ratchet }
Invoke-Stage "comment ratchet" { & $py -m fleet_ratchets.comment_ratchet }
Invoke-Stage "conventions ratchet" { & $py -m fleet_ratchets.conventions_ratchet }
Invoke-Stage "design lint ratchet" { & $py -m fleet_ratchets.design_lint_ratchet }
Invoke-Stage "request budget ratchet" { & $py -m fleet_ratchets.request_budget_ratchet }
Invoke-Stage "runtime write ratchet" { & $py -m fleet_ratchets.runtime_write_ratchet }
Invoke-Stage "glossary ratchet" { & $py -m fleet_ratchets.glossary_ratchet }
Invoke-Stage "personal data ratchet" { & $py -m fleet_ratchets.personal_data_ratchet }
Invoke-Stage "security ratchet" { & $py -m fleet_ratchets.security_ratchet }
Invoke-Stage "port host ratchet" { & $py -m fleet_ratchets.port_host_ratchet }
Invoke-Stage "clean tree ratchet" { & $py -m fleet_ratchets.clean_tree_ratchet }
# Runtime write probe, first half: what already sits untracked or ignored under
# the code folders, so the probe after the tests names only what they wrote.
$runtimeSnapshot = Join-Path ([IO.Path]::GetTempPath()) "runtime-write-snapshot-$PID.json"
Invoke-Stage "runtime write probe (snapshot)" { & $py -m fleet_ratchets.runtime_write_ratchet --snapshot $runtimeSnapshot }
Invoke-Stage "pytest"            { & $py -m pytest }
Invoke-Stage "runtime write probe" { & $py -m fleet_ratchets.runtime_write_ratchet --probe $runtimeSnapshot }

Write-Host ""
Write-Host "GATE-RESULT: PASS" -ForegroundColor Green
Write-Host "[PASS] all checks green - safe to ship." -ForegroundColor Green
