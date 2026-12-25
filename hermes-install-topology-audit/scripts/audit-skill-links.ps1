# Audit skill-library symlinks/junctions across all client skill roots.
# Usage: pwsh -NoProfile -File audit-skill-links.ps1 [-ExtraRoots <path>...]
# Checks every direct child of each root: link type, alive (SKILL.md reachable),
# and whether target points under the truth root (~/.cc-switch/skills).
param([string[]]$ExtraRoots = @())
$ErrorActionPreference = 'Continue'
$u = $env:USERPROFILE
$roots = @(
  "$env:LOCALAPPDATA\hermes\skills",
  "$u\.claude\skills",
  "$env:APPDATA\Code\User\skills",
  "$u\.copilot\skills"
) + $ExtraRoots
$truthPattern = '*\.cc-switch\skills\*'
$good = 0; $dead = 0; $mispointed = 0; $entity = 0
foreach ($r in $roots) {
  if (-not (Test-Path $r)) { Write-Output "SKIP (missing): $r"; continue }
  Write-Output "== $r =="
  foreach ($i in (Get-ChildItem $r -Force -ErrorAction SilentlyContinue)) {
    $t = if ($i.Target) { ($i.Target | Select-Object -First 1) } else { $null }
    if ($i.LinkType) {
      $alive = Test-Path (Join-Path $i.FullName 'SKILL.md')
      $toTruth = $t -like $truthPattern
      if (-not $alive) { $dead++;     Write-Output ("   DEAD       {0} -> {1}" -f $i.Name, $t) }
      elseif (-not $toTruth) { $mispointed++; Write-Output ("   MISPOINTED {0} -> {1}" -f $i.Name, $t) }
      else { $good++; Write-Output ("   ok         {0} -> {1}" -f $i.Name, $t) }
    } elseif ($i.PSIsContainer) {
      $entity++; Write-Output ("   ENTITY     {0} (not a link; normal for builtin category dirs)" -f $i.Name)
    }
  }
}
Write-Output ("SUMMARY good=$good dead=$dead mispointed=$mispointed entityDirs=$entity")
