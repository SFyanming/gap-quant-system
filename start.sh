#!/bin/bash
cd "$(dirname "$0")"
PORT=8010 GAP_PREFIX= exec ./venv/bin/gunicorn -w 2 -b 0.0.0.0:8010 app:app
