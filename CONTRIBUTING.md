# Como contribuir

Os exemplos, testes e fixtures usam só Alex Exemplo, Acme Ltda e o domínio de exemplo. Não acrescente nome, e-mail, telefone, documento, caminho de máquina ou memória de uma pessoa real.

## Preparar

É preciso Python 3.11 ou mais novo.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
pre-commit run --all-files
pytest
```

`pre-commit install` liga o gitleaks antes de cada commit. O programa gitleaks 8.30.1 precisa estar no PATH.

No Windows, ative o ambiente com `.venv\Scripts\activate`.

## Escopo das contribuições

Mantenha a suíte da Fase 1, os testes de aceite e o bloqueio de rede. A interface consome a API de demonstração. Um conector novo começa desligado e passa pelo portão de `aplicar_efeito`.

Uma rotina em YAML não está "funcionando" só porque o arquivo existe. O rótulo sobe para `testada_com_fixture` depois de uma execução local.

## Decisões

Se uma escolha não estiver no briefing, use a opção mais simples e anote em `docs/decisoes.md`.
