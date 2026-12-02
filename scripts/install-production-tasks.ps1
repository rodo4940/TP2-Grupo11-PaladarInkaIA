param(
  [Parameter(Mandatory)][string]$Python,
  [Parameter(Mandatory)][string]$Config,
  [Parameter(Mandatory)][pscredential]$ServiceAccount
)
$ErrorActionPreference = 'Stop'
$pythonPath = (Resolve-Path -LiteralPath $Python).Path
$configPath = (Resolve-Path -LiteralPath $Config).Path
$launcher = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'production.py')).Path
$tasks = @(
    @{Name='PaladarInka-API'; Command='serve'; Trigger=(New-ScheduledTaskTrigger -AtStartup); Limit=(New-TimeSpan -Seconds 0)},
    @{Name='PaladarInka-Backup'; Command='backup'; Trigger=(New-ScheduledTaskTrigger -Daily -At '02:00'); Limit=(New-TimeSpan -Hours 4)}
)
foreach ($task in $tasks) {
    $action = New-ScheduledTaskAction -Execute $pythonPath -Argument ('"{0}" --config "{1}" {2}' -f $launcher,$configPath,$task.Command)
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 10 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit $task.Limit -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $task.Name -Action $action -Trigger $task.Trigger -Settings $settings -User $ServiceAccount.UserName -Password $ServiceAccount.GetNetworkCredential().Password -ErrorAction Stop | Out-Null
}
Start-ScheduledTask -TaskName 'PaladarInka-API'
