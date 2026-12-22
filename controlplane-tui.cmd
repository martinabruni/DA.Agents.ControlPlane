@echo off
setlocal
set "REPO=C:\Users\MartinaBruni\source\repos\DA.Agents.ControlPlane"
set "PY=C:\Users\MartinaBruni\AppData\Local\DA.Agents.ControlPlane\venv\Scripts\python.exe"
cd /d "%REPO%"
set "WT=%LOCALAPPDATA%\Microsoft\WindowsApps\wt.exe"
if exist "%WT%" (
  start "" "%WT%" -w new --title "DA Control Plane" --icon "%REPO%\assets\controlplane.ico" "%PY%" -m controlplane tui
) else (
  start "DA Control Plane" "%PY%" -m controlplane tui
)
endlocal
