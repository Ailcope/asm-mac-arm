"""Délai maximal d'exécution : une boucle infinie doit s'arrêter avec un message clair.

Lancer : python -m pytest tests   (demande nasm et unicorn ; sinon les tests sont ignorés)
"""
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
RUNNER = RACINE / "tools" / "run_elf64.py"

pytest.importorskip("unicorn")
if shutil.which("nasm") is None:
    pytest.skip("nasm absent", allow_module_level=True)

BOUCLE = "bits 64\nsection .text\nglobal _start\n_start:\n  jmp _start\n"
FIN = "bits 64\nsection .text\nglobal _start\n_start:\n  mov rax, 60\n  mov rdi, 7\n  syscall\n"
LECTURE = """bits 64
section .bss
buf resb 8
section .text
global _start
_start:
  mov rax, 0
  mov rdi, 0
  mov rsi, buf
  mov rdx, 8
  syscall
  mov rax, 60
  xor rdi, rdi
  syscall
"""


def assembler(tmp_path, source):
    asm = tmp_path / "t.asm"
    asm.write_text(source)
    obj = tmp_path / "t.o"
    subprocess.run(["nasm", "-f", "elf64", str(asm), "-o", str(obj)], check=True, capture_output=True)
    return obj


def lancer(obj, *options, entree=None, timeout=30):
    return subprocess.run([sys.executable, str(RUNNER), *options, str(obj)], input=entree,
                          capture_output=True, text=True, timeout=timeout)


def test_boucle_infinie_arretee_avec_message(tmp_path):
    obj = assembler(tmp_path, BOUCLE)
    debut = time.monotonic()
    r = lancer(obj, "--timeout", "1")
    assert time.monotonic() - debut < 10
    assert r.returncode == 124
    assert "programme arrêté après 1 s" in r.stderr
    assert "boucle infinie" in r.stderr and "RIP = 0x" in r.stderr


def test_registres_affiches_aussi_au_delai(tmp_path):
    obj = assembler(tmp_path, BOUCLE)
    r = lancer(obj, "--regs", "--timeout", "1")
    assert r.returncode == 124
    assert "registres" in r.stderr and "RAX" in r.stderr


def test_delai_par_defaut_actif(tmp_path):
    obj = assembler(tmp_path, BOUCLE)
    r = lancer(obj, timeout=30)
    assert r.returncode == 124
    assert "après 10 s" in r.stderr


def test_programme_normal_non_affecte(tmp_path):
    obj = assembler(tmp_path, FIN)
    r = lancer(obj, "--timeout", "1")
    assert r.returncode == 7
    assert r.stderr == ""


def test_delai_invalide_refuse(tmp_path):
    obj = assembler(tmp_path, FIN)
    for valeur in ("abc", "-1"):
        r = lancer(obj, "--timeout", valeur)
        assert r.returncode != 0
        assert "--timeout" in r.stderr


def test_attente_de_saisie_non_comptee(tmp_path):
    """Un read qui attend plus longtemps que le délai ne doit pas être pris pour une boucle infinie."""
    obj = assembler(tmp_path, LECTURE)
    p = subprocess.Popen([sys.executable, str(RUNNER), "--timeout", "1", str(obj)], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(2.5)
    out, err = p.communicate("salut\n", timeout=15)
    assert p.returncode == 0, err


def test_commande_asm_option_t(tmp_path):
    src = tmp_path / "boucle.asm"
    src.write_text(BOUCLE)
    r = subprocess.run([str(RACINE / "asm"), "-t", "1", str(src)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 124
    assert "programme arrêté après 1 s" in r.stderr
