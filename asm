#!/usr/bin/env bash
# Usage : asm fichier.asm   (ou macasm fichier.asm une fois installé, depuis n'importe où)
# 1) nasm -> .o (dossier temporaire)   2) chargement + liaison en mémoire   3) exécution
set -eu

# Retrouve le vrai dossier du dépôt, même via un lien symbolique (macasm)
SELF="$0"
while [ -L "$SELF" ]; do
    DIR="$(cd "$(dirname "$SELF")" && pwd)"
    SELF="$(readlink "$SELF")"
    case "$SELF" in /*) ;; *) SELF="$DIR/$SELF" ;; esac
done
ROOT="$(cd "$(dirname "$SELF")" && pwd)"

USAGE="Usage : macasm [-r] [-t SECONDES] fichier.asm
  -r            affiche les registres à la fin
  -t SECONDES   délai maximal d'exécution (défaut : 10, 0 = sans limite ; aussi MACASM_TIMEOUT)"
OPT=""
TIMEOUT="${MACASM_TIMEOUT:-10}"
while [ $# -gt 0 ]; do
    case "$1" in
        -r) OPT="--regs"; shift ;;
        -t) [ $# -ge 2 ] || { echo "$USAGE" >&2; exit 1; }; TIMEOUT="$2"; shift 2 ;;
        -h|--help) echo "$USAGE"; exit 0 ;;
        *) break ;;
    esac
done
SRC="${1:-}"
[ -n "$SRC" ] || { echo "$USAGE" >&2; exit 1; }
command -v nasm >/dev/null || { echo "nasm introuvable : brew install nasm" >&2; exit 1; }
[ -f "$SRC" ] || { echo "Fichier introuvable : $SRC" >&2; exit 1; }

# Venv absent, cassé (Python mis à jour ou supprimé par brew) ou sans unicorn : on le refait.
# --clear est indispensable : sans lui, venv garde les anciens liens python cassés.
if ! "$ROOT/.venv/bin/python" -c 'import unicorn' 2>/dev/null; then
    echo "[setup] création de .venv et installation de unicorn (une seule fois)" >&2
    python3 -m venv --clear "$ROOT/.venv"
    "$ROOT/.venv/bin/python" -m pip install -q unicorn 2>/dev/null
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
OBJ="$TMP/$(basename "${SRC%.asm}").o"
echo "[1/2] nasm -f elf64 $SRC -> .o" >&2
nasm -f elf64 "$SRC" -o "$OBJ"
echo "[2/2] exécution (x86-64 Linux émulé)" >&2
"$ROOT/.venv/bin/python" "$ROOT/tools/run_elf64.py" $OPT --timeout "$TIMEOUT" "$OBJ"
