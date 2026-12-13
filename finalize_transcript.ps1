$ErrorActionPreference = "Stop"

$RepoRoot = $PSScriptRoot
Set-Location $RepoRoot

$SessionId = "dabe8d07-e5a9-4477-a84b-dd04cde81615"
$SourceTranscript = Join-Path $env:USERPROFILE ".gemini\antigravity\brain\$SessionId\.system_generated\logs\transcript.jsonl"
$StageLogsDir = Join-Path $RepoRoot "agent-trace\antigravity\$SessionId\.system_generated\logs"
$DestTranscript = Join-Path $StageLogsDir "transcript.jsonl"
$LogFile = Join-Path $RepoRoot "log.txt"

Write-Host "=== Step 1: Refresh latest Antigravity session transcript ===" -ForegroundColor Cyan
if (-not (Test-Path $SourceTranscript)) {
    Write-Error "Source transcript not found: $SourceTranscript"
    exit 1
}
New-Item -ItemType Directory -Path $StageLogsDir -Force | Out-Null
Copy-Item -Path $SourceTranscript -Destination $DestTranscript -Force
Write-Host ("Copied complete transcript ({0:N0} bytes) to agent-trace/." -f (Get-Item $DestTranscript).Length)

Write-Host "`n=== Step 2: Secret & Credential Scan (log.txt + agent-trace/) ===" -ForegroundColor Cyan
$LeakFound = @'
import re, sys
from pathlib import Path

repo = Path(r"__REPO__")
env_path = repo / "code" / ".env"
secret_vals = []
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip().strip('"').strip("'")
        if "KEY" in k.upper() and len(v) > 8:
            secret_vals.append(v)

pat = re.compile(r"(gsk_[A-Za-z0-9]{10,}|AQ\.[A-Za-z0-9_\-]{10,}|AIza[A-Za-z0-9_\-]{10,}|sk-[A-Za-z0-9]{10,})")
targets = [repo / "log.txt"] + [p for p in (repo / "agent-trace").rglob("*") if p.is_file()]
hits = []
for p in targets:
    txt = p.read_text(encoding="utf-8", errors="ignore")
    if pat.search(txt) or any(sv in txt for sv in secret_vals):
        hits.append(str(p.relative_to(repo)))

if hits:
    print("ABORTING - Potential secret leak detected in:", hits)
    sys.exit(1)
print(f"Secret scan clean across {len(targets)} files (0 leaks).")
'@.Replace("__REPO__", $RepoRoot)

$LeakFound | python -
if ($LASTEXITCODE -ne 0) {
    Write-Error "Secret scan failed. Aborting before creating ZIP archives."
    exit 1
}

Write-Host "`n=== Step 3: Build agent-trace.zip and chat_transcript.zip ===" -ForegroundColor Cyan
foreach ($OldZip in @("agent-trace.zip", "chat_transcript.zip")) {
    if (Test-Path (Join-Path $RepoRoot $OldZip)) {
        Remove-Item (Join-Path $RepoRoot $OldZip) -Force
    }
}

python -m zipfile -c agent-trace.zip agent-trace/
if ($LASTEXITCODE -ne 0) { Write-Error "Failed creating agent-trace.zip"; exit 1 }

python -m zipfile -c chat_transcript.zip log.txt agent-trace.zip
if ($LASTEXITCODE -ne 0) { Write-Error "Failed creating chat_transcript.zip"; exit 1 }

Write-Host "`n=== Step 4: Integrity Check All Submission ZIPs ===" -ForegroundColor Cyan
foreach ($ZipName in @("code.zip", "agent-trace.zip", "chat_transcript.zip")) {
    if (-not (Test-Path (Join-Path $RepoRoot $ZipName))) {
        Write-Error "Missing expected archive: $ZipName"
        exit 1
    }
    python -m zipfile -t $ZipName
    if ($LASTEXITCODE -ne 0) { Write-Error "Integrity test failed: $ZipName"; exit 1 }
    Write-Host "  [OK] $ZipName passed zipfile -t" -ForegroundColor Green
}

Write-Host "`n=== Step 5: Verify chat_transcript.zip Root Entries ===" -ForegroundColor Cyan
python -m zipfile -l chat_transcript.zip

Write-Host "`n=== Ready-to-Upload Submission Checklist ===" -ForegroundColor Green
foreach ($Artifact in @("output.csv", "code.zip", "chat_transcript.zip")) {
    $Item = Get-Item (Join-Path $RepoRoot $Artifact)
    $MB = [Math]::Round($Item.Length / 1MB, 3)
    Write-Host ("  [READY] {0,-22} {1,8} MB ({2:N0} bytes)" -f $Artifact, $MB, $Item.Length)
}
