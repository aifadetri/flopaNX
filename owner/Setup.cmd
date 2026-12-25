@echo off
setlocal
set "arch=%PROCESSOR_ARCHITEW6432%"
if not defined arch set "arch=%PROCESSOR_ARCHITECTURE%"
if /i "%arch%"=="AMD64" set "arch=x64"
if /i "%arch%"=="ARM64" set "arch=arm64"
if "%arch%"=="x64" goto run
if "%arch%"=="arm64" goto run
echo Use a 64-bit x86 or ARM Windows computer.
pause
exit /b 1
:run
"%~dp0flopaNX-Owner-%arch%.exe" %*
set "result=%errorlevel%"
if "%~1"=="" pause
exit /b %result%
