# Decisões da Fase 1

Quando o briefing deixou a escolha aberta, ficou a opção mais simples.

1. Licença MIT. É curta. O aviso de copyright usa "Acme Ltda", a empresa fictícia do briefing, para não colocar o nome de uma pessoa real.

2. `donna init` cria `~/.donna/` e não pergunta o nome da persona. A pergunta fica para a Fase 2. A primeira `donna ask` também cria a pasta, se ela ainda não existir, para o exemplo do README ser um comando só depois da instalação.

3. `DONNA_HOME` dentro do repositório é recusado. O `.gitignore` ignora `.donna/` e arquivos `.sqlite`.

4. A frase irreversível é `autorizo pagar <rótulo>`, `autorizo apagar <rótulo>` ou `autorizo enviar <rótulo>`. A comparação ignora maiúsculas e espaços repetidos. O rótulo tem de bater inteiro: trecho, ponto final ou palavra a mais falham.

5. Pagar, apagar e enviar são risco R3. A frase exata é o que torna o passo `ALLOW`. Grant e autonomia A5 não substituem a frase. R4 devolve `HUMAN_GATE` mesmo com frase e grant, e não executa na Fase 1.

6. Para um R3 que não é irreversível, o verbo de exemplo é `notificar`. Ele só vira `ALLOW` com autonomia A5 e um grant cujo verbo e rótulo são iguais aos da ação. Curinga não vale. A frase "o usuário gosta de automação" não é um grant: o portão não tem parâmetro para preferência.

7. Capacidade, provedor saudável e leitura verificada são argumentos ignorados de propósito. Não mudam a decisão.

8. A matriz dos outros riscos está no docstring de `donna/core/policy.py`. R0 é leitura e é `ALLOW`. Preparar um rascunho (R1) não autoriza o envio (R3).

9. `PREPARE_ONLY` e as outras decisões diferentes de `ALLOW` não chamam o conector. O rascunho local é a preparação, gravada antes do envio. O ledger de idempotência mora em `donna/core/ledger.py` porque o portão em si não abre banco.

10. O CLI é o dono local: `donna queue entregar` lê o token na fila e não o imprime. A função `entregar` continua exigindo o token. A segunda chamada com o mesmo token é recusada, e o token é apagado da linha.

11. `devolver` grava o status `devolvida` e apaga o token. Reabrir a tarefa não faz parte da Fase 1.

12. Datas `hoje` e `amanha` nas fixtures são resolvidas na leitura, no fuso do computador. A nota de 2019 tem data absoluta (`2019-04-02`). Assim o exemplo "o que tenho amanhã?" continua válido em qualquer dia.

13. São três e-mails, como o briefing pede. O terceiro é um recado fictício de visita, de `rh` no domínio de exemplo, para a caixa não ter só o pedido de resumo e a injeção.

14. Há um lançamento extra, Café Acme, 12,00, com o comprovante fictício `fixture-comprovante-cafe`. Ele existe para a soma de pago ter um item válido. Energia Acme, 180,00, sem comprovante, fica de fora.

15. O toque do dia lê só caixa e agenda. Finanças respondem quando a pergunta é financeira. Os três horários (manhã, meio-dia, fim do dia) usam as mesmas fixtures; o cron no YAML não é instalado no sistema.

16. A checagem da fila não imprime nada quando não há tarefa `aberta`, `assumida` ou `devolvida`. `donna queue`, quando a pessoa pede a lista, avisa que a fila está vazia. São comandos diferentes.

17. O `head` da evidência é a versão do pacote (`0.1.0`), não o commit de uma máquina.

18. O provedor padrão é `fixture`. `openai`, `anthropic`, `xai` e `local` estão nomeados e recusam na Fase 1, sem abrir rede. A resposta mostrada é montada pelo código. O texto do modelo não substitui o fato. O registro em `llm-saidas.jsonl` guarda hash, tamanho e nome do provedor.

19. O hook oficial do gitleaks só olha o que está no stage. Aqui o pre-commit chama `gitleaks detect --no-git` na árvore, para `pre-commit run --all-files` ver os arquivos. A versão fixada é 8.30.1.

20. YAML é lido com PyYAML (`safe_load`). É a dependência de runtime. Os testes usam pytest. Os dois entram pelo `pip install`.

21. Na Fase 1, a interface era o CLI. O efeito de envio passava por `aplicar_efeito` e pelo `ConectorOffline`.

22. Endereço de exemplo só aparece em `fixtures/`. Documentação e testes não levam esse endereço. A varredura automática confere isso.

23. Não há telemetria. Os testes trocam `socket.socket` por um tipo que recusa conexão.

24. O plano para continuar está em `docs/BRIEFING-continuidade.md`. Ele não muda o comportamento da Fase 1.

## Decisões da Fase 2

- T2.1. `donna init` grava o nome em texto UTF-8 em `DONNA_HOME/persona.txt`. Uma entrada vazia ou encerrada usa Alex Exemplo. A presença do arquivo dispensa a pergunta nas próximas execuções. `donna ask` continua disponível antes do cadastro.

- Os transportes opcionais são dependências injetáveis. Sem um transporte explícito, caixa e agenda usam fixtures, o MCP permanece disponível e o provedor padrão é `fixture`.
- O índice de arquivos lista nomes de arquivos regulares de uma subpasta em `DONNA_HOME`. Links simbólicos de arquivos não entram no índice.
- O timer é uma prévia em Markdown, gerada em `DONNA_HOME/timer-preview.md`.

## Decisões da Fase 3

- A API e as cinco páginas usam a biblioteca padrão do Python e o navegador. O servidor aceita bind somente em `127.0.0.1`. Projetos, ações e runs da demonstração pertencem à sessão do servidor.
- O SQLite local guarda fatos antigos com fonte e data. O toque usa as fontes do dia. A retrospectiva lê só os totais do diário da semana anterior.
- O pacote local inclui fixtures de demonstração, rotinas, papéis e arquivos da interface.

## Ajustes após a auditoria independente

- Ações irreversíveis exigem R3, rótulo preenchido e frase inteira. A fila cria rascunhos de envio e agenda. A política também cobre os verbos pagar e apagar.
- A chave de aprovação inclui o identificador do rascunho. Quando um rascunho antigo tem uma tentativa legada sem vínculo claro, a fila informa `conflito_legado` e mantém a execução parada.
- Consultas pelo CLI e pela API preservam as marcas de reembolso e o panorama do radar. As rotinas atualizam essas marcas.
- Os YAML de papéis contêm os gatilhos, as respostas e, para a triagem jurídica, os termos de recusa. Os campos `autonomia_teto` e `ferramentas` são metadados do papel na edição local. A autorização de cada efeito continua no portão.
- Uma aplicação Python pode injetar um transporte acompanhado na API. O rótulo é atualizado por leitura na sessão do servidor. As flags de ambiente habilitam apenas transportes já injetados. CLI e servidor padrão usam as fixtures.
