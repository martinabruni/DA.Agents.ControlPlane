param(
    [Parameter(Mandatory = $true)] [string] $Repo,
    [Parameter(Mandatory = $true)] [string] $Python,
    [Parameter(Mandatory = $true)] [string] $WindowsTerminal
)

# --fullscreen is a Windows Terminal option for the new window and must come before the command.
Start-Process -FilePath $WindowsTerminal -WorkingDirectory $Repo -ArgumentList "-w new --fullscreen --title ""DA Control Plane"" ""$Python"" -m controlplane tui"
