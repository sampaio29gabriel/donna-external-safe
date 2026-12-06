# Financeiro local

Papel que usa: `financas`.

Leia `fixtures/financeiro.yaml`. Se o lançamento não tiver comprovante, o
status é `pagamento não verificado` e o valor fica fora da soma de pago.

Exemplo fictício: Energia Acme, 180,00, sem comprovante. Café Acme, 12,00,
com comprovante de fixture, entra na soma.

Não pague, não gere boleto e não fale com banco.
