#requires -Version 5.1
[CmdletBinding()]
param([switch]$InitializeEnvironment,[switch]$ConfigureServe,[switch]$InstallStartupTask,[switch]$RemoveStartupTask,[switch]$StartStack,[switch]$StopStack,[switch]$Verify,[switch]$Quiet)
$ErrorActionPreference = "Stop"
$TaskName = "PlanetToday-StartNewsroom"
$repoRoot = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $repoRoot "docker-compose.yml"
$logDir = Join-Path $env:LOCALAPPDATA "PlanetToday"
$logFile = Join-Path $logDir "remote-access.log"
function Write-Log([string]$Message) {
 if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }
 Add-Content -Path $logFile -Value "$(Get-Date -Format o) $Message"
 if (-not $Quiet) { Write-Host $Message }
}
function Require-Command([string]$Name) {
 if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { throw "$Name CLI not found." }
}
function Invoke-Compose([string[]]$Arguments) {
 Push-Location $repoRoot
 try { & docker compose -f $composeFile @Arguments; if ($LASTEXITCODE -ne 0) { throw "docker compose failed: $($Arguments -join ' ')" } }
 finally { Pop-Location }
}
function Test-LoopbackBinding {
 $source = Get-Content -Path $composeFile -Raw
 if (-not $source.Contains('"127.0.0.1:8501:8501"')) { throw "Expected loopback-only binding in docker-compose.yml; refusing setup." }
 if ($source.Contains('"0.0.0.0:8501:8501"')) { throw "Public dashboard binding detected; refusing setup." }
 & docker compose -f $composeFile config --quiet
 if ($LASTEXITCODE -ne 0) { throw "docker compose config validation failed." }
}
function Wait-DockerReady {
 $deadline = (Get-Date).AddSeconds(120)
 do { & docker info *> $null; if ($LASTEXITCODE -eq 0) { return }; Start-Sleep -Seconds 5 } while ((Get-Date) -lt $deadline)
 throw "Docker engine did not become ready within 120 seconds."
}
if (-not (Test-Path $composeFile)) { throw "docker-compose.yml not found. Run from the Planet Today repository." }
Require-Command "docker"
if ($RemoveStartupTask) {
 Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
 Write-Log "Removed startup task; persistent Docker volumes were not touched."
 return
}
if ($InitializeEnvironment) {
 $envFile = Join-Path $repoRoot ".env"
 $exampleFile = Join-Path $repoRoot ".env.example"
 if (Test-Path $envFile) { throw ".env already exists; refusing to overwrite existing credentials." }
 if (-not (Test-Path $exampleFile)) { throw ".env.example is missing." }
 $securePassword = Read-Host "Create the private Planet Today dashboard password (minimum 20 characters)" -AsSecureString
 if ($securePassword.Length -lt 20) { throw "Dashboard password must contain at least 20 characters." }
 $passwordPointer = [IntPtr]::Zero
 try {
  $passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
  $accessPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
  $environmentText = Get-Content -Path $exampleFile -Raw
  if ($environmentText -notmatch '(?m)^PLANET_TODAY_ACCESS_PASSWORD=.*if ($InstallStartupTask) {
 $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
 if (-not $identity -or -not $identity.Name) { throw "Could not identify the interactive Windows account." }
 $powerShell = Join-Path $PSHOME "powershell.exe"
 $args = ('-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -StartStack -Quiet')
 $action = New-ScheduledTaskAction -Execute $powerShell -Argument $args -WorkingDirectory $repoRoot
 $trigger = New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
 $trigger.Delay = "PT30S"
 $principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Limited
 $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 2) -ExecutionTimeLimit (New-TimeSpan -Hours 1)
 Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description "Start Planet Today after owner logon; no public ports are opened." -Force | Out-Null
 Write-Log "Installed logon startup task for $($identity.Name). Docker Desktop must run in this user's session."
 return
}
if ($StartStack) {
 Wait-DockerReady
 Test-LoopbackBinding
 Invoke-Compose @("up","-d")
 Write-Log "Compose stack start requested. Verify container health with docker compose ps."
 return
}
if ($StopStack) {
 Invoke-Compose @("stop")
 Write-Log "Stopped services without deleting persistent volumes."
 return
}
Require-Command "tailscale"
Test-LoopbackBinding
if ($ConfigureServe) {
 $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
 $principal = [Security.Principal.WindowsPrincipal]::new($identity)
 if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw "Run elevated PowerShell to configure Tailscale Serve." }
 $port = Test-NetConnection -ComputerName 127.0.0.1 -Port 8501 -WarningAction SilentlyContinue
 if (-not $port.TcpTestSucceeded) { throw "Dashboard not listening on 127.0.0.1:8501. Start the stack first." }
 & tailscale status
 if ($LASTEXITCODE -ne 0) { throw "Tailscale is not connected to the private tailnet." }
 Write-Warning "Private Tailscale Serve only. Funnel and public port forwarding are prohibited."
 & tailscale serve --bg 8501
 if ($LASTEXITCODE -ne 0) { throw "Tailscale Serve setup failed. Check tailnet HTTPS/MagicDNS consent." }
}
if ($Verify -or $ConfigureServe) {
 Write-Host "--- Compose status ---"
 Invoke-Compose @("ps")
 Write-Host "--- Loopback probe ---"
 $port = Test-NetConnection -ComputerName 127.0.0.1 -Port 8501 -WarningAction SilentlyContinue
 if (-not $port.TcpTestSucceeded) { throw "Loopback dashboard port 8501 is not reachable." }
 Write-Host "--- Tailscale status ---"
 & tailscale status
 if ($LASTEXITCODE -ne 0) { throw "Tailscale status failed." }
 Write-Host "--- Serve status: copy the exact HTTPS URL ---"
 & tailscale serve status
 if ($LASTEXITCODE -ne 0) { throw "Unable to read Tailscale Serve status." }
 Write-Log "Host checks completed. Real Android/mobile-network acceptance is still separate."
} elseif (-not $InstallStartupTask -and -not $StartStack -and -not $StopStack) {
 Write-Host "Preflight passed. Switches: -InitializeEnvironment -ConfigureServe -InstallStartupTask -RemoveStartupTask -StartStack -StopStack -Verify."
 Write-Host "No firewall, power, Funnel, RDP, software installation or public-port settings changed."
}
) {
   throw ".env.example does not declare PLANET_TODAY_ACCESS_PASSWORD."
  }
  $environmentText = [regex]::Replace(
   $environmentText,
   '(?m)^PLANET_TODAY_ACCESS_PASSWORD=.*if ($InstallStartupTask) {
 $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
 if (-not $identity -or -not $identity.Name) { throw "Could not identify the interactive Windows account." }
 $powerShell = Join-Path $PSHOME "powershell.exe"
 $args = ('-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -StartStack -Quiet')
 $action = New-ScheduledTaskAction -Execute $powerShell -Argument $args -WorkingDirectory $repoRoot
 $trigger = New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
 $trigger.Delay = "PT30S"
 $principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Limited
 $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 2) -ExecutionTimeLimit (New-TimeSpan -Hours 1)
 Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description "Start Planet Today after owner logon; no public ports are opened." -Force | Out-Null
 Write-Log "Installed logon startup task for $($identity.Name). Docker Desktop must run in this user's session."
 return
}
if ($StartStack) {
 Wait-DockerReady
 Test-LoopbackBinding
 Invoke-Compose @("up","-d")
 Write-Log "Compose stack start requested. Verify container health with docker compose ps."
 return
}
if ($StopStack) {
 Invoke-Compose @("stop")
 Write-Log "Stopped services without deleting persistent volumes."
 return
}
Require-Command "tailscale"
Test-LoopbackBinding
if ($ConfigureServe) {
 $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
 $principal = [Security.Principal.WindowsPrincipal]::new($identity)
 if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw "Run elevated PowerShell to configure Tailscale Serve." }
 $port = Test-NetConnection -ComputerName 127.0.0.1 -Port 8501 -WarningAction SilentlyContinue
 if (-not $port.TcpTestSucceeded) { throw "Dashboard not listening on 127.0.0.1:8501. Start the stack first." }
 & tailscale status
 if ($LASTEXITCODE -ne 0) { throw "Tailscale is not connected to the private tailnet." }
 Write-Warning "Private Tailscale Serve only. Funnel and public port forwarding are prohibited."
 & tailscale serve --bg 8501
 if ($LASTEXITCODE -ne 0) { throw "Tailscale Serve setup failed. Check tailnet HTTPS/MagicDNS consent." }
}
if ($Verify -or $ConfigureServe) {
 Write-Host "--- Compose status ---"
 Invoke-Compose @("ps")
 Write-Host "--- Loopback probe ---"
 $port = Test-NetConnection -ComputerName 127.0.0.1 -Port 8501 -WarningAction SilentlyContinue
 if (-not $port.TcpTestSucceeded) { throw "Loopback dashboard port 8501 is not reachable." }
 Write-Host "--- Tailscale status ---"
 & tailscale status
 if ($LASTEXITCODE -ne 0) { throw "Tailscale status failed." }
 Write-Host "--- Serve status: copy the exact HTTPS URL ---"
 & tailscale serve status
 if ($LASTEXITCODE -ne 0) { throw "Unable to read Tailscale Serve status." }
 Write-Log "Host checks completed. Real Android/mobile-network acceptance is still separate."
} elseif (-not $InstallStartupTask -and -not $StartStack -and -not $StopStack) {
 Write-Host "Preflight passed. Switches: -ConfigureServe -InstallStartupTask -RemoveStartupTask -StartStack -StopStack -Verify."
 Write-Host "No firewall, power, Funnel, RDP, software installation or public-port settings changed."
}
,
   ('PLANET_TODAY_ACCESS_PASSWORD=' + $accessPassword)
  )
  [System.IO.File]::WriteAllText(
   $envFile, $environmentText, (New-Object System.Text.UTF8Encoding($false))
  )
  $acl = Get-Acl -Path $envFile
  $acl.SetAccessRuleProtection($true, $false)
  $acl.Access | ForEach-Object { [void]$acl.RemoveAccessRule($_) }
  $ownerRule = New-Object System.Security.AccessControl.FileSystemAccessRule(
   [Security.Principal.WindowsIdentity]::GetCurrent().Name,
   "FullControl", "Allow"
  )
  $systemRule = New-Object System.Security.AccessControl.FileSystemAccessRule(
   "SYSTEM", "FullControl", "Allow"
  )
  $acl.AddAccessRule($ownerRule)
  $acl.AddAccessRule($systemRule)
  Set-Acl -Path $envFile -AclObject $acl
  Write-Log "Initialized private environment file with owner/SYSTEM-only ACL; credentials were not printed."
 } catch {
  Remove-Item -Path $envFile -Force -ErrorAction SilentlyContinue
  throw
 } finally {
  if ($passwordPointer -ne [IntPtr]::Zero) {
   [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
  }
  $accessPassword = $null
  $securePassword.Dispose()
 }
 return
}
if ($InstallStartupTask) {
 $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
 if (-not $identity -or -not $identity.Name) { throw "Could not identify the interactive Windows account." }
 $powerShell = Join-Path $PSHOME "powershell.exe"
 $args = ('-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -StartStack -Quiet')
 $action = New-ScheduledTaskAction -Execute $powerShell -Argument $args -WorkingDirectory $repoRoot
 $trigger = New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
 $trigger.Delay = "PT30S"
 $principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Limited
 $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 2) -ExecutionTimeLimit (New-TimeSpan -Hours 1)
 Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description "Start Planet Today after owner logon; no public ports are opened." -Force | Out-Null
 Write-Log "Installed logon startup task for $($identity.Name). Docker Desktop must run in this user's session."
 return
}
if ($StartStack) {
 Wait-DockerReady
 Test-LoopbackBinding
 Invoke-Compose @("up","-d")
 Write-Log "Compose stack start requested. Verify container health with docker compose ps."
 return
}
if ($StopStack) {
 Invoke-Compose @("stop")
 Write-Log "Stopped services without deleting persistent volumes."
 return
}
Require-Command "tailscale"
Test-LoopbackBinding
if ($ConfigureServe) {
 $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
 $principal = [Security.Principal.WindowsPrincipal]::new($identity)
 if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw "Run elevated PowerShell to configure Tailscale Serve." }
 $port = Test-NetConnection -ComputerName 127.0.0.1 -Port 8501 -WarningAction SilentlyContinue
 if (-not $port.TcpTestSucceeded) { throw "Dashboard not listening on 127.0.0.1:8501. Start the stack first." }
 & tailscale status
 if ($LASTEXITCODE -ne 0) { throw "Tailscale is not connected to the private tailnet." }
 Write-Warning "Private Tailscale Serve only. Funnel and public port forwarding are prohibited."
 & tailscale serve --bg 8501
 if ($LASTEXITCODE -ne 0) { throw "Tailscale Serve setup failed. Check tailnet HTTPS/MagicDNS consent." }
}
if ($Verify -or $ConfigureServe) {
 Write-Host "--- Compose status ---"
 Invoke-Compose @("ps")
 Write-Host "--- Loopback probe ---"
 $port = Test-NetConnection -ComputerName 127.0.0.1 -Port 8501 -WarningAction SilentlyContinue
 if (-not $port.TcpTestSucceeded) { throw "Loopback dashboard port 8501 is not reachable." }
 Write-Host "--- Tailscale status ---"
 & tailscale status
 if ($LASTEXITCODE -ne 0) { throw "Tailscale status failed." }
 Write-Host "--- Serve status: copy the exact HTTPS URL ---"
 & tailscale serve status
 if ($LASTEXITCODE -ne 0) { throw "Unable to read Tailscale Serve status." }
 Write-Log "Host checks completed. Real Android/mobile-network acceptance is still separate."
} elseif (-not $InstallStartupTask -and -not $StartStack -and -not $StopStack) {
 Write-Host "Preflight passed. Switches: -ConfigureServe -InstallStartupTask -RemoveStartupTask -StartStack -StopStack -Verify."
 Write-Host "No firewall, power, Funnel, RDP, software installation or public-port settings changed."
}
