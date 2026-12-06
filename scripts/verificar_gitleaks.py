"""Executa a mesma versão de gitleaks usada pelo CI."""

import shutil
import subprocess
import sys

VERSAO = "8.30.1"


def main() -> int:
    programa = shutil.which("gitleaks")
    if programa is None:
        print(f"Instale gitleaks {VERSAO} e coloque o executável no PATH.", file=sys.stderr)
        return 1
    versao = subprocess.run([programa, "version"], capture_output=True, text=True)
    if versao.returncode or versao.stdout.strip() != VERSAO:
        print(f"O hook exige gitleaks {VERSAO}. Confira o executável no PATH.", file=sys.stderr)
        return 1
    return subprocess.call([
        programa, "detect", "--source", ".", "--no-git",
        "--config", ".gitleaks.toml", "--redact", "--verbose",
    ])


if __name__ == "__main__":
    raise SystemExit(main())
