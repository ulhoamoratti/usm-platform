

=== REPESCAGEM — SÓ NAS PASSADAS DAS 12h40 E DAS 16h40, EM DIA ÚTIL ===
Esta tarefa passou a rodar três vezes por dia: 07h40, 12h40 e 16h40 (Brasília).
- Na passada das 07h40 faça SÓ o que está acima (saúde das tarefas). Não faça repescagem.
- Nas passadas das 12h40 e 16h40, e apenas de segunda a sexta, NÃO repita os passos 1 a 3 acima: faça SÓ a repescagem abaixo. Sábado e domingo, nessas passadas, encerre em uma linha.

POR QUE: muitas verificações falham porque o relatório ou e-mail de origem ainda não tinha chegado na hora em que rodaram (o robô atrasou, ou rodou de novo mais tarde). Rodar de novo algumas horas depois costuma resolver. A Stéphany autorizou esta repescagem em 30/11/2026. É a ÚNICA exceção à regra "não dispare tarefa nenhuma".

1. Leia os selos de hoje no banco do artefato (ArtifactData, ação "query", url https://claude.ai/artifact/FTHvv6tHpt3MdQYdgd5PPV, coleção "auto", where ["dia","==","<AAAA-MM-DD de hoje>"], limit 200).
2. Leia o documento "repescagem-<AAAA-MM-DD de hoje>" da coleção "painel" (pode não existir). Ele lista as tarefas já repescadas hoje.
3. Para cada item da tabela abaixo, decida se repesca:
   REPESCA se: (a) não há selo do item hoje e já passaram 40 minutos do horário dele; ou (b) o selo tem status "falhou" ou "parcial" e causa "fonte" (o material de origem não tinha chegado). Selo antigo sem "status": trate como "falhou/fonte" se o resumo disser que o robô não enviou, que o relatório/e-mail não chegou ou que não havia arquivo.
   NÃO repesca: causa "sessao" (sem acesso ao DataJuri), "permissao" (403) ou "trunc" (arquivo grande demais) — rodar de novo não resolve; status "achou" ou "limpo"; tarefa já repescada hoje (passo 2); tarefa desligada ou suspensa (veja com list_triggers enabled:false, limit 50 — NUNCA sem o filtro).
   Várias linhas da mesma tarefa contam como UM disparo.
   TABELA (item, horário, tarefa):
   a1/a2/a3 09:24 trig_01C4kuejzJzzf4QLUgss8uTW · a4 16:47 trig_01D5U4LJJS9wYWX1Ux6zhbbZ · a5 17:38 trig_014esZbaRDt6t2THaceJiYBG · a7 17:53 trig_01NNzanyYjYfZvuorwrbpKqK · a8 07:48 trig_01U12ZYVArjDvBVCtExfk4BS · a9 09:41 trig_01SYSphA7VZGviCvPPz5W6i6 · a10 10:26 trig_018EBiytZtJwoiuMsQUPgKqh · a11 08:47 trig_01UbpgjQjr6Ex5SFvF8TM1xd · a15 10:05 trig_01UJHAGDWR5rX5G6tjZLypPZ · a16/a17 09:55 trig_01XUx8PTyMnDQCfY8XJPwVzP · a18/m4 09:32 trig_01AfnTpMh6iZd64JbpDqER2C · a19 08:34 trig_01LyyuFzaae94f6o89koQBHo · a20 08:21 trig_01LuW9QiEki72NnTJjDit4di · m1/m2 08:39 trig_01Yaa13kyqRbzopK6TWSWksA · f1 11:41 trig_019TcfbSQsDLt1UQ4r9TGLjs · f4/f5 14:23 trig_01BX2RfmkzDYcEoY3H4k3sCX · f7 12:40 trig_01HVStmjCpY9B8Pjyo2yjSd6 · f11 15:46 trig_01DGsqkom8zjcLritx4MRqfN · d1 11:14 trig_01AUH1rSy7t6DyWEtwpgdTRL
   NUNCA repesque "Pendencias de protocolo" (a13): ela envia o boletim por e-mail.
4. Dispare cada tarefa escolhida com mcp__claude-code-remote__fire_trigger, passando em "text": "Repescagem da Ronda: a passada anterior de hoje não encontrou o material de origem. Rode de novo agora e grave o selo normalmente (ele substitui o anterior)."
5. Grave (ou atualize, lendo antes e usando if_version) o documento "repescagem-<AAAA-MM-DD>" na coleção "painel" com {"dia":"<AAAA-MM-DD>","disparos":[{"tarefa":"<trigger id>","itens":"<itens>","hora":"<HH:MM>","motivo":"<sem selo | fonte não chegou>"}]} somando aos que já havia. Esta é a ÚNICA escrita permitida no banco.
6. Relate em poucas linhas: o que foi repescado e por quê, e o que ficou de fora por ser falta de acesso ao DataJuri, 403 ou arquivo grande (esses precisam de solução humana).
Nesta repescagem continuam valendo as proibições: não religue, não desligue, não altere tarefa nenhuma, não envie e-mail.
