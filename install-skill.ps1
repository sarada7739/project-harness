#Requires -Version 7.0
param(
    [string] $SkillsDirectory = (Join-Path $env:USERPROFILE '.agents/skills')
)

$ErrorActionPreference = 'Stop'
$parent = [System.IO.Directory]::CreateDirectory($SkillsDirectory).FullName
$pending = foreach ($name in 'project-harness', 'harness-review') {
    $source = (Get-Item -LiteralPath (Join-Path $PSScriptRoot "skills/$name")).FullName
    $destination = Join-Path $parent $name
    $existing = Get-Item -LiteralPath $destination -Force -ErrorAction SilentlyContinue
    if ($null -eq $existing) {
        [pscustomobject]@{ Source = $source; Destination = $destination }
    } elseif ($existing.LinkType -ne 'Junction' -or $existing.LinkTarget -ne $source) {
        throw "同名のスキルが既にあります。登録先を確認してください。$destination"
    }
}

# 両方の登録先を確認してから、不足している参照を作る。
foreach ($link in $pending) {
    New-Item -ItemType Junction -Path $link.Destination -Target $link.Source | Out-Null
}
Write-Output "個人用スキルの登録を確認しました。$parent"
