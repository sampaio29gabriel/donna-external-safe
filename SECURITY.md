# Segurança

A demonstração usa dados fictícios de Alex Exemplo, da Acme Ltda. A interface serve somente em `127.0.0.1` e os conectores de serviço vêm desligados.

## Segredos

Não coloque chave, senha, cookie ou dado real neste repositório. Chave, se um dia existir, fica em variável de ambiente. O arquivo `.env.example` só tem nomes vazios.

Antes de cada commit, o pre-commit roda o gitleaks na árvore inteira. O CI roda a mesma verificação e os testes. Os testes bloqueiam socket.

Instalação local da verificação, para quem for alterar o código:

```bash
pip install -e ".[dev]"
# o programa gitleaks 8.30.1 precisa estar no PATH
pre-commit run --all-files
```

## Pasta local

`DONNA_HOME` (padrão `~/.donna/`) fica fora do Git. O programa recusa criar essa pasta dentro do repositório. O token de posse de uma tarefa fica só no SQLite local e não é impresso.

## Efeito externo

Enviar, apagar, pagar e agendar passam pelo portão em `donna/core/policy.py`. Esses verbos exigem classificação R3, rótulo preenchido e frase exata. A instalação padrão usa um conector offline.

## Aviso

Conte um problema ao dono deste repositório, em particular. Não abra issue pública com segredo, log ou dado de uma pessoa real.
