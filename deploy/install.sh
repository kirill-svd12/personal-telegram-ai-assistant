#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
umask 077

if [[ ! -f .env ]]; then
  echo 'Создайте .env по образцу .env.example перед установкой.' >&2
  exit 1
fi
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python doctor.py
SESSION_FILE="$(.venv/bin/python -c 'import os; from pathlib import Path; from dotenv import load_dotenv; load_dotenv(); print(Path(os.getenv("SESSION_PATH", "telegram.session")).resolve())')"
chmod 600 .env "$SESSION_FILE"

SERVICE_FILE="/etc/systemd/system/telegram-assistant.service"
sudo tee "$SERVICE_FILE" >/dev/null <<EOF
[Unit]
Description=Personal Telegram Assistant
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$ROOT
ExecStart=/usr/bin/flock -n $ROOT/assistant.lock $ROOT/.venv/bin/python $ROOT/assistant.py
Restart=always
RestartSec=15
UMask=0077
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=$ROOT

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now telegram-assistant.service
sudo systemctl --no-pager status telegram-assistant.service
