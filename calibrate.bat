@echo off
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
echo Calibrating every task (uses GEMINI_API_KEY from fixbench\.env or judge-study\.env)...
%PY% -u -m harness calibrate --attempts 3 --only-new > calibration_log.txt 2>&1
type calibration_log.txt
pause
