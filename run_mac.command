#!/bin/bash
cd "$(dirname "$0")"
clear
echo "=================================================================="
echo " Starting International Collections Analysis & Budget Tool (ICABT)"
echo "=================================================================="
# Clean up only any stale server LISTENING on port 8765
lsof -tiTCP:8765 -sTCP:LISTEN 2>/dev/null | xargs kill -9 2>/dev/null
python3 -u server.py
read -p "Press Enter to exit..."
