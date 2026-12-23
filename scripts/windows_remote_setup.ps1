#requires -Version 5.1
<#
.SYNOPSIS
  Preflight and optionally configure private Tailscale Serve for Planet Today.
.DESCRIPTION
  Does not install software, change firewall rules, enable Funnel, or expose ports.
  Run -ConfigureServe from an elevated PowerShell window after docker compose is healthy.
#>
[CmdletBinding()]
param([switch]$ConfigureServe)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $repoRoot "docker-compose.yml"

Write-Host "Planet Today — Windows private remote access preflight" -ForegroundColor Cyan
if (-not (Test-Path $composeFile)) { throw "docker-compose.yml not found. Run this script from the checked-out repository." }
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw "Docker CLI not found. Install Docker Desktop and reopen PowerShell." }
if (-not (Get-Command tailscale -ErrorAction SilentlyContinue)) { throw "Tailscale CLI not found. Install the official Windows client and sign in." }

Write-Host "Docker Compose status:"
docker compose -f $composeFile ps
if ($LASTEXITCODE -ne 0) { throw "docker compose ps failed." }

$port = Test-NetConnection -ComputerName 127.0.0.1 -Port 8501 -WarningAction SilentlyContinue
if (-not $port.TcpTestSucceeded) { throw "Planet Today is not listening on 127.0.0.1:8501. Start it with docker compose up -d --build first." }
Write-Host "Loopback dashboard port 8501 is reachable." -ForegroundColor Green

Write-Host "Tailscale status:"
tailscale status
if ($LASTEXITCODE -ne 0) { throw "Tailscale is not connected. Sign in and approve this PC in your tailnet." }

if ($ConfigureServe) {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw "Open PowerShell as Administrator before using -ConfigureServe."
    }
    Write-Warning "This configures private Tailscale Serve only. Do not enable Funnel."
    tailscale serve --bg 8501
    if ($LASTEXITCODE -ne 0) { throw "Tailscale Serve configuration failed. Review HTTPS/MagicDNS consent in the tailnet." }
}

Write-Host "Current Serve configuration:"
tailscale serve status
if ($LASTEXITCODE -ne 0) { throw "Unable to read Tailscale Serve status." }
Write-Host "Next: open the exact private HTTPS URL above from Android using mobile data."
Write-Host "Do not share the URL publicly. Verify app login and dashboard permissions."
