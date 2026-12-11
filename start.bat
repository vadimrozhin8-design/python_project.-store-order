@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
pushd "%~dp0"
if errorlevel 1 goto folder_error

set "project_python=py -3.14"
call :check_python
if not errorlevel 1 goto run

set "project_python=pymanager exec -V:3.14"
call :check_python
if not errorlevel 1 goto run

set "project_python=py -3"
call :check_python
if not errorlevel 1 goto run

set "project_python=python"
call :check_python
if not errorlevel 1 goto run

for %%V in (Python314 Python313 Python312 Python311 Python310 Python39) do (
    if exist "%LOCALAPPDATA%\Programs\Python\%%V\python.exe" (
        set "project_python="%LOCALAPPDATA%\Programs\Python\%%V\python.exe""
        call :check_python
        if not errorlevel 1 goto run
    )
)

echo Python 3.9 or later with Tkinter is required. See README.md.
pause
popd
exit /b 1

:run
%project_python% main.py
set "result=%errorlevel%"
if not "%result%"=="0" pause
popd
exit /b %result%

:folder_error
echo Cannot open the project folder. Extract the entire ZIP archive first.
pause
exit /b 1

:check_python
%project_python% -c "import sys, tkinter; sys.exit(sys.version_info < (3, 9))" >nul 2>&1
exit /b %errorlevel%
