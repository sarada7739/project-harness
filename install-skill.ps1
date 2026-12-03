#Requires -Version 7.0
param(
    [string] $SkillsDirectory = (Join-Path $env:USERPROFILE '.agents/skills')
)

$ErrorActionPreference = 'Stop'
$source = (Get-Item -LiteralPath (Join-Path $PSScriptRoot 'skills/project-harness')).FullName
$parent = [System.IO.Directory]::CreateDirectory($SkillsDirectory).FullName
$destination = Join-Path $parent 'project-harness'
$existing = Get-Item -LiteralPath $destination -Force -ErrorAction SilentlyContinue
if ($null -ne $existing) {
    if ($existing.LinkType -eq 'Junction' -and $existing.LinkTarget -eq $source) {
        Write-Output "登録済みです。$destination"
        return
    }
    throw "同名のスキルが既にあります。登録先を確認してください。$destination"
}

# 個人用スキルから、専用リポジトリにある一つの原本を参照する。
New-Item -ItemType Junction -Path $destination -Target $source | Out-Null
Write-Output "個人用スキルを登録しました。$destination"
