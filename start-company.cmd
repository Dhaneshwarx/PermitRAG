@echo off
"%~dp0.venv\Scripts\python.exe" "%~dp0run_web_server.py" --workspace "%USERPROFILE%\PermitRAGPrivate"
exit /b %errorlevel%
