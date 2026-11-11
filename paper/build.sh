#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if command -v tectonic >/dev/null 2>&1; then
    tectonic --untrusted --keep-logs main.tex
elif command -v latexmk >/dev/null 2>&1; then
    latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
else
    echo 'Install Tectonic or a TeX distribution with latexmk, or upload main.tex, refs.bib and generated/ to Overleaf.' >&2
    exit 1
fi
