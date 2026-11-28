#!/bin/zsh
# Régénère les données du Cockpit Cochin (+ flux ESP32) et publie sur GitHub Pages si elles ont changé.
set -euo pipefail
cd "$(dirname "$0")"
python3 build_data.py
git add -A data
if git diff --cached --quiet; then echo "Rien de nouveau."; exit 0; fi
git commit -q -m "data: mise à jour automatique du cockpit ($(date '+%d/%m %H:%M'))"
git push -q origin main && echo "✅ Publié : https://mrthomaslef.github.io/cockpit-cochin/"
