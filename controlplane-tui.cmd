@echo off
setlocal
set "REPO=C:\Users\MartinaBruni\source\repos\DA.Agents.ControlPlane"
set "PY=C:\Users\MartinaBruni\AppData\Local\DA.Agents.ControlPlane\venv\Scripts\python.exe"
cd /d "%REPO%"
set "WT=%LOCALAPPDATA%\Microsoft\WindowsApps\wt.exe"
if exist "%WT%" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%REPO%\controlplane-tui.ps1" -Repo "%REPO%" -Python "%PY%" -WindowsTerminal "%WT%"
) else (
  start /MAX "DA Control Plane" "%PY%" -m controlplane tui
)
endlocal
