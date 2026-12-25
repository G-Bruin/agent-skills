param(
  [ValidateSet('all', 'codex', 'gemini')]
  [string]$Target = 'all',
  [string]$Skill = '',
  [switch]$Force
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$skillsRoot = Join-Path $root 'skills'
if (-not (Test-Path $skillsRoot)) {
  throw "skills directory not found: $skillsRoot"
}

$skillDirs = if ($Skill) {
  $p = Join-Path $skillsRoot $Skill
  if (-not (Test-Path $p -PathType Container)) { throw "Skill not found: $Skill" }
  @(Get-Item $p)
} else {
  @(Get-ChildItem $skillsRoot -Directory)
}

$destinations = @()
if ($Target -in @('all', 'codex')) {
  $destinations += (Join-Path $env:USERPROFILE '.codex\skills')
}
if ($Target -in @('all', 'gemini')) {
  $destinations += (Join-Path $env:USERPROFILE '.gemini\config\skills')
}

foreach ($destRoot in $destinations) {
  New-Item -ItemType Directory -Force -Path $destRoot | Out-Null
  foreach ($dir in $skillDirs) {
    $dest = Join-Path $destRoot $dir.Name
    if (Test-Path $dest) {
      if (-not $Force) {
        Write-Output "SKIP (exists, use -Force to overwrite): $dest"
        continue
      }
      Remove-Item -Recurse -Force $dest
    }
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    Get-ChildItem $dir.FullName -Recurse -File | Where-Object {
      $_.FullName -notmatch '\\__pycache__\\' -and $_.Extension -notin @('.pyc', '.pyo')
    } | ForEach-Object {
      $rel = $_.FullName.Substring($dir.FullName.Length).TrimStart('\', '/')
      $outPath = Join-Path $dest $rel
      $outParent = Split-Path -Parent $outPath
      if (-not (Test-Path $outParent)) {
        New-Item -ItemType Directory -Force -Path $outParent | Out-Null
      }
      Copy-Item -LiteralPath $_.FullName -Destination $outPath -Force
    }
    Write-Output "INSTALLED: $dest"
  }
}
