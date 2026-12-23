param(
    [Parameter(Mandatory = $true)] [string] $Repo,
    [Parameter(Mandatory = $true)] [string] $Python,
    [Parameter(Mandatory = $true)] [string] $WindowsTerminal
)

# Open a regular maximized window so the title bar and taskbar remain visible.
Start-Process -FilePath $WindowsTerminal -WorkingDirectory $Repo -ArgumentList "-w new --maximized --title ""DA Control Plane"" ""$Python"" -m controlplane tui"
