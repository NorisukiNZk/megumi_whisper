@echo off
cd /d "%~dp0"
if not exist .env copy .env.example .env >nul
if not exist venv py -3.10 -m venv venv
if errorlevel 1 goto fail
venv\Scripts\python -m pip install --upgrade pip
echo.
echo Installing PyTorch with CUDA (about 3 GB, this can take a while)...
venv\Scripts\python -m pip install torch torchaudio torchvision --index-url https://download.pytorch.org/whl/cu126
if errorlevel 1 venv\Scripts\python -m pip install torch torchaudio torchvision --index-url https://download.pytorch.org/whl/cu130
if errorlevel 1 goto fail
venv\Scripts\python -m pip install -r requirements.txt
if errorlevel 1 goto fail
venv\Scripts\python -c "import torch; print('GPU found:', torch.cuda.is_available())"
echo.
echo DONE. Fill in .env, then run start.bat
pause
exit /b
:fail
echo.
echo FAILED. Check the error above.
pause
