#!/bin/bash
cd "$(dirname "$0")"
python -m uvicorn src.app:app --host 0.0.0.0 --port 8000 --reload
