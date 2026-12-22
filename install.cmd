@echo off
setlocal
pushd "%~dp0"
echo AI Result Auditor    Python 3.11+ and Codex
echo 1  Install and enable automatic checks in your Codex AGENTS.md
echo 2  Install without automatic checks
echo 3  Check installation
echo 4  Turn off automatic checks
echo 5  Run offline demo without installing
echo Q  Quit
choice /c 12345Q /n /m "Select a number or Q: "
if errorlevel 6 goto done
if errorlevel 5 (set "MODE=--demo") else if errorlevel 4 (set "MODE=--off") else if errorlevel 3 (set "MODE=--check") else if errorlevel 2 (set "MODE=--manual") else (set "MODE=--auto")
python -X utf8 install.py %MODE%
if errorlevel 1 echo Check Python 3.11+ and the message above.
pause
:done
popd
endlocal
