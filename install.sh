#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
[ -f .env ] || cp .env.example .env
PY=${PYTHON:-python3.10}
[ -d venv ] || "$PY" -m venv venv
venv/bin/python -m pip install --upgrade pip
if [ "$(uname)" = "Darwin" ]; then
  venv/bin/python -m pip install torch torchaudio torchvision
else
  echo "Installing PyTorch with CUDA (about 3 GB)..."
  venv/bin/python -m pip install torch torchaudio torchvision --index-url https://download.pytorch.org/whl/cu126 \
    || venv/bin/python -m pip install torch torchaudio torchvision --index-url https://download.pytorch.org/whl/cu130
fi
venv/bin/python -m pip install -r requirements.txt
venv/bin/python -c "import torch; print('GPU found:', torch.cuda.is_available())"
echo "DONE. Fill in .env, then run ./start.sh"
