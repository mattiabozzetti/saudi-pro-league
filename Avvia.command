#!/bin/zsh
set -e
cd "$(dirname "$0")"
if [[ "$(curl -fsS --max-time 2 http://127.0.0.1:8501/_stcore/health 2>/dev/null || true)" == ok ]]; then
    open http://127.0.0.1:8501
else
    exec .venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless=false
fi
