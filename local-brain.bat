@echo off
REM Starts a local llama.cpp brain. Set LOKAL_LLAMA and LOKAL_MODEL in .env first.
cd /d "%~dp0"
for /f "usebackq tokens=1,* delims==" %%a in (".env") do (
  if "%%a"=="LOKAL_LLAMA" set "LLAMA=%%b"
  if "%%a"=="LOKAL_MODEL" set "MODEL=%%b"
)
if not exist "%LLAMA%" (
  echo llama-server not found. Set LOKAL_LLAMA in .env to the path of llama-server.exe
  pause
  exit /b
)
if not exist "%MODEL%" (
  echo Model not found. Set LOKAL_MODEL in .env to the path of your .gguf file
  pause
  exit /b
)
echo Local brain running at http://localhost:8080 ...
"%LLAMA%" -m "%MODEL%" -ngl 99 -c 4096 --port 8080 --host 127.0.0.1 --jinja
pause
