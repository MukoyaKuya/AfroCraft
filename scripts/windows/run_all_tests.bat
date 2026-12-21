@echo off
REM ====================================================
REM Ujuzi.Space - Run All Diagnostic Tests
REM ====================================================
echo.
echo ====================================================
echo Ujuzi.Space Health Check - Running All Tests
echo ====================================================
echo.

cd /d "%~dp0..\.."

echo [1/3] Database Integrity Check...
echo ----------------------------------------------------
python tools\diagnostics\comprehensive_db_check.py
echo.
echo.

echo [2/3] URL Accessibility Test...
echo ----------------------------------------------------
python tools\diagnostics\test_urls.py
echo.
echo.

echo [3/3] Python Syntax Check...
echo ----------------------------------------------------
python tools\diagnostics\check_syntax.py
echo.
echo.

echo ====================================================
echo All Tests Complete!
echo ====================================================
echo.
echo To view the full audit report, run:
echo    type docs\archive\reports\ERROR_CHECK_REPORT.txt
echo.
pause
