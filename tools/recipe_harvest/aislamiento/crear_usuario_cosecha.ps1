# Creates a restricted Windows account that can only write inside the harvest folder.
# Run ONCE in PowerShell "as administrator":
#   powershell -ExecutionPolicy Bypass -File crear_usuario_cosecha.ps1
# What it does:
#   1. Creates local standard user 'kb_cosecha' (not admin) with a random password nobody sees.
#   2. Grants it Modify ONLY on the harvest folder and Read/Execute on the Python folder.
#   3. Registers an ON-DEMAND task (no schedule) that runs the harvest as that user.
#      Launch a batch with:  schtasks /run /tn KitchenBase_cosecha
# Undo: Unregister-ScheduledTask -TaskName KitchenBase_cosecha; Remove-LocalUser kb_cosecha
param(
    [string]$PythonDir = "C:\ProgramData\anaconda3",
    [string]$HarvestDir = "$env:USERPROFILE\OneDrive\PycharmProjects\KitchenBase_cosecha",
    [string]$UserName = "kb_cosecha"
)
$ErrorActionPreference = "Stop"

if (-not (Test-Path $HarvestDir)) { throw "Harvest folder not found: $HarvestDir" }
if (-not (Test-Path "$PythonDir\python.exe")) { throw "python.exe not found in $PythonDir" }

# 1. Restricted user with a random password (only used to register the task).
Add-Type -AssemblyName System.Web
$plain = [System.Web.Security.Membership]::GeneratePassword(32, 6)
$secure = ConvertTo-SecureString $plain -AsPlainText -Force
if (-not (Get-LocalUser -Name $UserName -ErrorAction SilentlyContinue)) {
    New-LocalUser -Name $UserName -Password $secure -PasswordNeverExpires `
        -UserMayNotChangePassword -Description "KitchenBase harvest (restricted)" | Out-Null
} else {
    Set-LocalUser -Name $UserName -Password $secure
}
# Make sure it is NOT an administrator.
Remove-LocalGroupMember -Group "Administradores" -Member $UserName -ErrorAction SilentlyContinue
Remove-LocalGroupMember -Group "Administrators" -Member $UserName -ErrorAction SilentlyContinue

# 2. Folder permissions: Modify on the harvest folder, Read/Execute on Python.
icacls "$HarvestDir" /grant "${UserName}:(OI)(CI)M" | Out-Null
icacls "$PythonDir" /grant "${UserName}:(OI)(CI)RX" | Out-Null
# The harvest files must stay on disk (not online-only), or this user cannot read them.
attrib +P "$HarvestDir" /S /D

# 3. On-demand task: no trigger, so it only runs when launched by hand.
#    Batches are small (max_recipes_per_run = 30 in config/settings.json).
$action = New-ScheduledTaskAction -Execute "$PythonDir\python.exe" `
    -Argument "-E -s -m cosecha.ejecutar" -WorkingDirectory $HarvestDir
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName "KitchenBase_cosecha" -Action $action `
    -Settings $settings -User $UserName -Password $plain -Force | Out-Null
$plain = $null

Write-Host "OK: user '$UserName' created, permissions set, on-demand task registered."
Write-Host "Run a batch with: schtasks /run /tn KitchenBase_cosecha"
Write-Host "Check: icacls `"$HarvestDir`"  and  Get-ScheduledTask KitchenBase_cosecha"
