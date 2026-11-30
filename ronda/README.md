# Ronda — hub diário das rotinas automatizadas

Painel publicado: https://claude.ai/artifact/FTHvv6tHpt3MdQYdgd5PPV
Fonte desta versão: `ronda/ronda.html` (versão 27 do painel, 30/11/2026).
Contrato do selo aplicado nas rotinas: `ronda/CONTRATO_SELO_V2.md`.

Boletim por e-mail: tarefa "Boletim da Ronda por e-mail", dias úteis 18h21 (Brasília), só para a coordenação.
Precisa do conector Microsoft 365 anexado à tarefa (feito na tela de tarefas agendadas do claude.ai).

## Como funciona

Cada tarefa agendada grava, ao terminar, um **selo** no banco do painel,
coleção `auto`, documento `auto/<AAAA-MM-DD>__<item>` (semanais: `auto/<AAAA-Www>__<item>`).
O painel lê os selos ao vivo; não há atualização manual.

Abas:

| Aba | Para quem | O que mostra |
|---|---|---|
| Boletim | equipe e coordenação | o dia em uma frase, prioridades por bloco, o que ficou sem vigilância e por quê, PDF e texto para Teams/e-mail |
| Máquina | coordenação | cada rotina, horário, selo, malha de 14 dias; botões de forçar/religar (só para a dona) |
| Achados | todos | todos os achados do dia abertos |
| Histórico | todos | busca por processo ou nome no acervo desde 16/11/2026, PDF por período |
| Checklist | só a dona | marcações manuais do dia, semana e mês |

Acesso: quem recebe o link lê; só a dona (e editores) escrevem no banco
(regra `{path:"", read:"view", write:"admin"}`).

## Contrato do selo (v2)

```json
{"dia":"AAAA-MM-DD","item":"a20","hora":"HH:MM","tarefa":"nome",
 "status":"limpo|achou|parcial|falhou",
 "causa":"sessao|permissao|fonte|trunc|outra",
 "achados":0,
 "resumo":"uma linha, até 140 caracteres",
 "fonte":"o que foi lido, quando chegou, quantas linhas",
 "detalhe":[{"ref":"CNJ","o_que":"...","quem":"...","prazo":"DD/MM/AAAA","nota":"...","link":"https://..."}]}
```

- `status` e `causa` são novos. Enquanto a rotina não grava esses campos, o painel
  deduz o status do `resumo` ("não rodou", "robô não enviou", "truncado"...).
- **Falha não é achado**: selo com `status: falhou` não soma nos achados do dia;
  aparece em "O que a máquina não conseguiu ver", agrupado pela causa.
- `detalhe` é o que permite ao boletim listar processo a processo. Em 30/11/2026
  só a8, a20, f4 e f5 gravavam detalhe.

## Diagnóstico de 30/11/2026 (selos de 16/11 a 30/11)

| Causa | Rotinas | Saída |
|---|---|---|
| Sem sessão no DataJuri (nuvem não faz login) | a15, f7, f1 (fonte 1), a7 e a4 (parte DataJuri), a18/m4 | agendar o relatório no DataJuri para chegar por e-mail e trocar a leitura para curl do link, como já fazem a16/a17, m1/m2, f4/f5 e a20 |
| Relatório 232372 com 403 | a18, m4 | liberar o relatório para a conta no DataJuri |
| Fonte não chegou | a11 (THE END parado desde 17/11), a1–a3 em 30/11 | acionar o responsável pelo robô de origem |
| Anexo truncado (200k caracteres) | a5 | pedir envio filtrado ou dividido |
| Tarefa suspensa `device_absent` | Conferência dos publicadores (a18, m4), 30/11 09:32 | desligar a exigência de computador na tarefa, no app do Claude |
