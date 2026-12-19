#!/bin/bash
# Costruisce il sito pubblico in ./site (senza Betfair, solo fonti pubbliche).
set -euo pipefail
cd "$(dirname "$0")"
export BETFAIR_FILE=/nonexistent
python3 build_data.py /tmp/full.json
python3 public_data.py /tmp/full.json /tmp/public.json
python3 public_archive.py /tmp/full.json /tmp/public.json archive/stime.json
python3 validate.py /tmp/public.json
mkdir -p site
python3 render.py /tmp/public.json site/index.html template_public.html
echo "golradar.eu" > site/CNAME
touch site/.nojekyll
cp -r static/* site/
