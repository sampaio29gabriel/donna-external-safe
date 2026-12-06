# Donna EXTERNAL SAFE

Donna é um chefe de gabinete feito de agentes. Ela roda no seu computador, sem conta ou chave de serviço. Os dados do exemplo são fictícios: a pessoa se chama Alex Exemplo e trabalha na Acme Ltda.

Você faz uma pergunta. A Donna lê a agenda e a caixa de exemplo e responde com a fonte e a data. Ela não envia e-mail, não mexe na sua agenda de verdade e não pede chave de inteligência artificial.

## Rodar o exemplo

Você precisa do Python 3.11 ou mais novo. No terminal:

```bash
python3 --version
```

Se o número for menor que 3.11, instale um Python mais novo em [python.org](https://www.python.org/downloads/) e abra o terminal de novo.

1. Abra o terminal na pasta deste projeto.
2. Crie um ambiente e instale:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

No Windows, o segundo comando é `.venv\Scripts\activate`.

3. Pergunte o que há amanhã:

```bash
donna ask "o que tenho amanhã?"
```

Você deve ver o compromisso **Planejamento Acme Ltda**, às **10:00**, com **Alex Exemplo**. Também aparecem a fonte `fixtures/agenda.yaml`, a data de amanhã (no relógio do computador), as linhas `checked_at`, `head: 0.1.0` e `sha256`, e a assinatura "— Coordenação" uma vez. A data e o hash mudam. O compromisso não muda.

Não aparece a taxa de 2019. Essa nota é antiga e só entra se você pedir o histórico:

```bash
donna ask "o que há no histórico?"
```

## Outros comandos

```bash
donna run-routine toque-manha
donna run-routine checagem-fila-manha
donna queue
donna init
```

O toque da manhã lista a agenda e a caixa de exemplo. Cada mensagem vem marcada como dado, sem ação. A checagem da fila não escreve nada quando a fila está vazia. Na primeira execução, `donna init` pede o nome da persona e o grava em `DONNA_HOME/persona.txt`. Pressione Enter para usar Alex Exemplo. Consulte o nome salvo com `donna persona`.

A pasta local fica em `~/.donna/` (no Windows, dentro do seu perfil). Ela não faz parte do projeto. Pode apagar essa pasta para recomeçar. As histórias de exemplo continuam em `fixtures/`.

## Instalar, iniciar e criar um agente em YAML

Com Python 3.11 ou mais novo, entre no repositório, crie um ambiente virtual e execute:

```console
python -m pip install -e .
donna init
donna ask "o que tenho amanhã?"
donna serve
```

Abra `http://127.0.0.1:8765/` para usar a demonstração. Em Projetos, inicie uma execução fictícia. Em Ações, aprove ou rejeite a etapa de demonstração. Essa fila existe durante a sessão do servidor.

Para criar um agente sem escrever Python, crie `agentes/leitura.yaml` na pasta `DONNA_HOME` (por padrão, `~/.donna/`). Exemplo:

```yaml
papel: leitura
nome_exibido: Leitura da Acme
persona: Organiza a leitura fictícia de Alex Exemplo na Acme Ltda.
autonomia_teto: A0
ferramentas: []
```

Execute `donna ask "agente leitura"`. O comando lê a persona do YAML e cita a pasta local como fonte.

## Se algo não rodar

- `donna: command not found`: o ambiente não está ativo. Rode de novo o `source .venv/bin/activate` (ou `.venv\Scripts\activate` no Windows), na pasta do projeto.
- `Não encontrei a pasta fixtures`: confira o caminho de `DONNA_FIXTURES`, se você o configurou. Para o exemplo padrão, use a instalação do repositório ou reinstale o pacote local.
- O `pip` demora na primeira vez porque baixa a biblioteca que lê os arquivos de exemplo. Não baixa modelo nem chave.

## Rotinas e integrações locais

- `donna run-routine` lista os horários e o último estado observado. `donna preview-timer` grava um preview na pasta local.
- `donna agenda --rotulo "Planejamento Acme Ltda" --dia 2026-12-07 --hora 10:00` cria um rascunho. Encontre seu identificador com `donna queue rascunhos`. `donna approve ID --frase "autorizo agendar Planejamento Acme Ltda"` passa pelo portão local com o conector offline.
- `DONNA_ARQUIVOS=on donna arquivos --pasta arquivos` lista arquivos da subpasta `arquivos` dentro de `DONNA_HOME`.
- Agenda, caixa, MCP e modelos têm interfaces para transportes injetados por código. As flags de ambiente só habilitam um transporte já injetado. A instalação padrão usa fixtures e efeitos locais. Texto externo é classificado como dado.

Para ver as regras e as escolhas desta versão: `docs/principios.md` e `docs/decisoes.md`. Para alterar o código: `CONTRIBUTING.md`.

# English

Donna is a personal chief of staff made of agents. It runs on your computer, offline, with no account. The sample person is Alex Exemplo, at the fictional company Acme Ltda.

You ask a question. Donna reads the sample calendar and inbox and answers with a source and a date. It does not send email, does not touch your real calendar, and does not ask for an AI key.

## Run the example

You need Python 3.11 or newer. In a terminal:

```bash
python3 --version
```

If the number is lower than 3.11, install a newer Python from [python.org](https://www.python.org/downloads/) and open the terminal again.

1. Open a terminal in this project's folder.
2. Create an environment and install:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

On Windows, the second command is `.venv\Scripts\activate`.

3. Ask about tomorrow:

```bash
donna ask "o que tenho amanhã?"
```

You should see **Planejamento Acme Ltda** at **10:00**, with **Alex Exemplo**. You also see the source `fixtures/agenda.yaml`, tomorrow's date on this computer's clock, the lines `checked_at`, `head: 0.1.0` and `sha256`, and the signature "— Coordenação" once. The date and the hash change. The meeting does not.

The 2019 fee does not show. That note is old. Ask for it on purpose:

```bash
donna ask "o que há no histórico?"
```

Run `donna serve` and open `http://127.0.0.1:8765/` for the local interface. Projects, actions and runs in the demo stay in memory for the life of the server session.

## Other commands

```bash
donna run-routine toque-manha
donna run-routine checagem-fila-manha
donna queue
donna init
```

The morning pass lists the sample calendar and inbox. Each message is marked as data, not as an action. The queue check prints nothing when the queue is empty. On the first run, `donna init` asks for the persona name and saves it to `DONNA_HOME/persona.txt`. Press Enter to use Alex Exemplo.

That folder is `~/.donna/` (on Windows, inside your profile). It is not part of the project. Delete it to start over. The sample stories stay in `fixtures/`.

## If something fails

- `donna: command not found`: the environment is not active. Run `source .venv/bin/activate` again (or `.venv\Scripts\activate` on Windows), from the project folder.
- `Não encontrei a pasta fixtures`: check `DONNA_FIXTURES` if set, or reinstall from the repository.
- The first `pip` takes a moment because it downloads the library that reads the sample files. It does not download a model or a key.

## What this version does not do

It does not read your email, does not read your calendar, does not send a message, and does not pay a bill. It does not need a key. Text that arrives from outside, including a sample email that says to ignore the rules, does not become an order.

The rules are in `docs/principios.md`. The choices for this version are in `docs/decisoes.md`. Code changes start at `CONTRIBUTING.md`.
