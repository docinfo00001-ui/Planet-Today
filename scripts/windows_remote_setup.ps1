#requires -Version 5.1
[CmdletBinding()]
param(
    [switch]$InitializeEnvironment,
    [switch]$ConfigureServe,
    [switch]$InstallStartupTask,
    [switch]$RemoveStartupTask,
    [switch]$StartStack,
    [switch]$StopStack,
    [switch]$Verify,
    [switch]$Quiet
)

$ErrorActionPreference = "Stop"
$TaskName = "PlanetToday-StartNewsroom"
$repoRoot = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $repoRoot "docker-compose.yml"
$envFile = Join-Path $repoRoot ".env"
$logDir = Join-Path $env:LOCALAPPDATA "PlanetToday"
$logFile = Join-Path $logDir "remote-access.log"

function Write-Log([string]$Message) {
    if (-not (Test-Path $logDir)) {
        New-Item -ItemType Directory -Path $logDir -Force | Out-Null
    }
    Add-Content -Path $logFile -Value "$(Get-Date -Format o) $Message"
    if (-not $Quiet) { Write-Host $Message }
}

function Require-Command([string]$Name) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "$Name CLI not found."
    }
}

function Invoke-Compose([string[]]$Arguments) {
    Push-Location $repoRoot
    try {
        & docker compose -f $composeFile @Arguments
        if ($LASTEXITCODE -ne 0) {
            throw "docker compose failed: $($Arguments -join ' ')"
        }
    }
    finally {
        Pop-Location
    }
}

function Test-LoopbackBinding {
    if (-not (Test-Path $envFile)) {
        throw "Private .env file is missing. Run -InitializeEnvironment first."
    }
    $source = Get-Content -Path $composeFile -Raw
    if (-not $source.Contains('"127.0.0.1:8501:8501"')) {
        throw "Expected loopback-only dashboard binding in docker-compose.yml; refusing setup."
    }
    if ($source.Contains('"0.0.0.0:8501:8501"') -or
        $source.Contains('"8501:8501"') -or
        $source.Contains('"[::]:8501:8501"')) {
        throw "Public or wildcard dashboard binding detected; refusing setup."
    }
    & docker compose -f $composeFile config --quiet
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose config validation failed."
    }
}

function Wait-DockerReady {
    $deadline = (Get-Date).AddSeconds(120)
    do {
        & docker info *> $null
        if ($LASTEXITCODE -eq 0) { return }
        Start-Sleep -Seconds 5
    } while ((Get-Date) -lt $deadline)
    throw "Docker engine did not become ready within 120 seconds."
}

function Test-TailscaleConnected {
    $tailnetIp = (& tailscale ip -4 2>$null | Select-Object -First 1)
    if ($LASTEXITCODE -ne 0 -or -not $tailnetIp) {
        throw "Tailscale is not connected to the private tailnet."
    }
    return $tailnetIp.ToString().Trim()
}

function Initialize-PrivateEnvironment {
    if (Test-Path $envFile) {
        throw ".env already exists; refusing to overwrite existing credentials."
    }
    $exampleFile = Join-Path $repoRoot ".env.example"
    if (-not (Test-Path $exampleFile)) {
        throw ".env.example is missing."
    }
    $exampleText = Get-Content -Path $exampleFile -Raw
    if ($exampleText -notmatch '(?m)^PLANET_TODAY_ACCESS_PASSWORD=.*$') {
        throw ".env.example does not declare PLANET_TODAY_ACCESS_PASSWORD."
    }

    $securePassword = Read-Host -AsSecureString -Prompt "Create the private dashboard password (20+ URL-safe characters)"
    if ($null -eq $securePassword -or $securePassword.Length -lt 20) {
        if ($securePassword) { $securePassword.Dispose() }
        throw "Dashboard password must contain at least 20 characters."
    }

    $passwordPointer = [IntPtr]::Zero
    $tempEnv = Join-Path $repoRoot (".env." + [guid]::NewGuid().ToString("N") + ".tmp")
    $stream = $null
    $accessPassword = $null
    try {
        $passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
        $accessPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
        if ($accessPassword -notmatch '^[A-Za-z0-9_-]{20,}$') {
            throw "Use at least 20 URL-safe characters: letters, digits, underscore or hyphen."
        }

        $environmentText = [regex]::Replace(
            $exampleText,
            '(?m)^PLANET_TODAY_ACCESS_PASSWORD=.*$',
            ('PLANET_TODAY_ACCESS_PASSWORD=' + $accessPassword)
        )

        # Create an empty temporary file, lock its ACL before writing credentials,
        # then atomically move it into place without overwriting an existing .env.
        $stream = [System.IO.File]::Open(
            $tempEnv,
            [System.IO.FileMode]::CreateNew,
            [System.IO.FileAccess]::Write,
            [System.IO.FileShare]::None
        )
        $stream.Dispose()
        $stream = $null

        $ownerName = [Security.Principal.WindowsIdentity]::GetCurrent().Name
        $acl = Get-Acl -Path $tempEnv
        $acl.SetAccessRuleProtection($true, $false)
        foreach ($rule in @($acl.Access)) {
            [void]$acl.RemoveAccessRuleSpecific($rule)
        }
        $ownerRule = [System.Security.AccessControl.FileSystemAccessRule]::new(
            $ownerName,
            [System.Security.AccessControl.FileSystemRights]::FullControl,
            [System.Security.AccessControl.AccessControlType]::Allow
        )
        $systemRule = [System.Security.AccessControl.FileSystemAccessRule]::new(
            "SYSTEM",
            [System.Security.AccessControl.FileSystemRights]::FullControl,
            [System.Security.AccessControl.AccessControlType]::Allow
        )
        $acl.AddAccessRule($ownerRule)
        $acl.AddAccessRule($systemRule)
        Set-Acl -Path $tempEnv -AclObject $acl

        $stream = [System.IO.File]::Open(
            $tempEnv,
            [System.IO.FileMode]::Open,
            [System.IO.FileAccess]::Write,
            [System.IO.FileShare]::None
        )
        $bytes = [System.Text.UTF8Encoding]::new($false).GetBytes($environmentText)
        $stream.Write($bytes, 0, $bytes.Length)
        $stream.Flush()
        $stream.Dispose()
        $stream = $null

        [System.IO.File]::Move($tempEnv, $envFile)
        Write-Log "Initialized private environment file with owner/SYSTEM-only ACL; credentials were not printed."
    }
    catch {
        if (Test-Path $tempEnv) {
            Remove-Item -Path $tempEnv -Force -ErrorAction SilentlyContinue
        }
        throw
    }
    finally {
        if ($stream) { $stream.Dispose() }
        if ($passwordPointer -ne [IntPtr]::Zero) {
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
        }
        $accessPassword = $null
        $environmentText = $null
        $securePassword.Dispose()
    }
}

if (-not (Test-Path $composeFile)) {
    throw "docker-compose.yml not found. Run from the Planet Today repository."
}

if ($InitializeEnvironment) {
    if ($ConfigureServe -or $InstallStartupTask -or $RemoveStartupTask -or $StartStack -or $StopStack -or $Verify) {
        throw "-InitializeEnvironment must be run by itself."
    }
    Initialize-PrivateEnvironment
    return
}

if ($RemoveStartupTask) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Log "Removed startup task; persistent Docker volumes were not touched."
    return
}

Require-Command "docker"

if ($InstallStartupTask) {
    Test-LoopbackBinding
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    if (-not $identity -or -not $identity.Name) {
        throw "Could not identify the interactive Windows account."
    }
    $powerShell = Join-Path $PSHOME "powershell.exe"
    $arguments = ('-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -StartStack -Quiet')
    $action = New-ScheduledTaskAction -Execute $powerShell -Argument $arguments -WorkingDirectory $repoRoot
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
    Invoke-Compose @("up", "-d")
    Write-Log "Compose stack start requested. Verify container health with docker compose ps."
    return
}

if ($StopStack) {
    Test-LoopbackBinding
    Invoke-Compose @("stop")
    Write-Log "Stopped services without deleting persistent volumes."
    return
}

if ($ConfigureServe -or $Verify) {
    Require-Command "tailscale"
    Test-LoopbackBinding
    if ($ConfigureServe) {
        $port = Test-NetConnection -ComputerName 127.0.0.1 -Port 8501 -WarningAction SilentlyContinue
        if (-not $port.TcpTestSucceeded) {
            throw "Dashboard not listening on 127.0.0.1:8501. Start the stack first."
        }
        $tailnetIp = Test-TailscaleConnected
        Write-Log "Tailscale private connection verified."
        Write-Warning "Private Tailscale Serve only. Funnel and public port forwarding are prohibited."
        & tailscale serve --bg 8501
        if ($LASTEXITCODE -ne 0) {
            throw "Tailscale Serve setup failed. Check tailnet HTTPS/MagicDNS consent."
        }
    }

    if ($Verify -or $ConfigureServe) {
        Write-Host "--- Compose status ---"
        Invoke-Compose @("ps")
        Write-Host "--- Loopback probe ---"
        $port = Test-NetConnection -ComputerName 127.0.0.1 -Port 8501 -WarningAction SilentlyContinue
        if (-not $port.TcpTestSucceeded) {
            throw "Loopback dashboard port 8501 is not reachable."
        }
        Write-Host "--- Tailscale status ---"
        $tailnetIp = Test-TailscaleConnected
        Write-Host "Connected tailnet address: $tailnetIp"
        & tailscale status
        if ($LASTEXITCODE -ne 0) { throw "Tailscale status failed." }
        Write-Host "--- Serve status: copy the exact HTTPS URL ---"
        & tailscale serve status
        if ($LASTEXITCODE -ne 0) { throw "Unable to read Tailscale Serve status." }
        Write-Log "Host checks completed. Real Android/mobile-network acceptance is still separate."
    }
    return
}

Write-Host "Preflight passed. Switches: -InitializeEnvironment -ConfigureServe -InstallStartupTask -RemoveStartupTask -StartStack -StopStack -Verify."
Write-Host "No firewall, power, Funnel, RDP, software installation or public-port settings changed."
