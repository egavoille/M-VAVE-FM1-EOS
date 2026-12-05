#!/bin/sh
# M-VAVE-FM1-EOS: starts the FM-1 -> Eos bridge (installs what it needs on first run)
# M-VAVE-FM1-EOS : lance le pont FM-1 -> Eos (installe ce qu'il faut au premier lancement)
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "First run: installing Python packages... / Premier lancement : installation des paquets Python..."
  python3 -m venv .venv && .venv/bin/python -m pip install -q --upgrade pip && .venv/bin/python -m pip install -r requirements.txt || exit 1
fi
exec .venv/bin/python mvave_fm1_eos.py "$@"
