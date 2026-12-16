# Install skills from this repo into an AI tool's skills folder (Windows).
#   .\install.ps1 list
#   .\install.ps1 reel-paper-lime -Tool claude
#   .\install.ps1 all -Tool agents
#   .\install.ps1 reel-paper-lime -Dest D:\any\skills\folder
#   .\install.ps1 reel-paper-lime -Tool copilot -Project C:\path\to\project
param([string]$Skill = 'list', [string]$Tool = 'claude', [string]$Dest = '', [string]$Project = (Get-Location).Path)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $MyInvocation.MyCommand.Path
$skills = Get-ChildItem "$repo\skills\*\*" -Directory
if ($Skill -eq 'list') { $skills | ForEach-Object { "$($_.Parent.Name)/$($_.Name)" }; exit 0 }
if (-not $Dest) {
    $Dest = switch ($Tool) {
        'claude'  { "$env:USERPROFILE\.claude\skills" }
        'agents'  { "$env:USERPROFILE\.agents\skills" }
        'codex'   { "$env:USERPROFILE\.codex\skills" }
        'gemini'  { "$env:USERPROFILE\.gemini\skills" }
        'copilot' { "$Project\.github\skills" }
        default   { throw "unknown tool $Tool (claude|agents|codex|gemini|copilot) - or use -Dest" }
    }
}
New-Item -ItemType Directory -Force $Dest | Out-Null
$hits = $skills | Where-Object { $Skill -eq 'all' -or $_.Name -eq $Skill }
if (-not $hits) { throw "no skill named $Skill (try: .\install.ps1 list)" }
foreach ($s in $hits) {
    $target = Join-Path $Dest $s.Name
    if (Test-Path $target) { Remove-Item -Recurse -Force $target }
    Copy-Item -Recurse $s.FullName $target
    Get-ChildItem $target -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
    "installed $($s.Name) -> $target"
}
