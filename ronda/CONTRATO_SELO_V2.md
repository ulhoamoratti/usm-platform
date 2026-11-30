# Contrato do selo v2 — bloco que substitui a seção "MARQUE A RONDA" de cada rotina

Regras para quem reescreve:
- Troque SOMENTE a seção que manda gravar o selo na Ronda (normalmente começa com
  "=== PARTE N: MARQUE A RONDA AO TERMINAR ===" ou "MARQUE A RONDA", e vai até a próxima
  seção "=== NÃO FAÇA ===" ou equivalente). Todo o resto do prompt fica idêntico, caractere a caractere.
- Preserve da seção antiga TUDO que for específico da rotina: os itens (a1, a16, f4...),
  o caminho (diário auto/<AAAA-MM-DD>__<item> ou semanal auto/<AAAA-Www>__<item> com campo "semana"),
  a regra de COMO CONTAR os achados, o que vai em cada campo do detalhe, a ordem do detalhe,
  regras de rotina que roda duas vezes por dia (a passada posterior cobre o dia inteiro), regras de
  "se a fonte não chegou", leitura de selo anterior etc. Mantenha o texto dessas regras.
- Acrescente/ajuste conforme o bloco-modelo abaixo. Onde a seção antiga mandava gravar achados 1
  quando a rotina não rodou ou a fonte não chegou, troque por status "falhou" + causa + achados 0.

## Bloco-modelo (adapte itens, caminho, contagem e campos do detalhe da rotina)

=== PARTE X: MARQUE A RONDA AO TERMINAR (contrato do selo v2) ===

Esta tarefa cobre o(s) item(ns) <itens> da Ronda. O selo alimenta o Boletim que a coordenação e a equipe leem todo dia, e é a ÚNICA parte do seu trabalho que fica visível fora desta execução. Por isso o selo deve carregar o MÁXIMO de informação útil: tudo o que você reportaria no relato vai também para o selo.

A FERRAMENTA é a de banco de dados do artefato. Nesta sessão ela costuma se chamar ArtifactData, com ações "get" e "set"; em outras aparece como db_get e db_write. Use a que existir, e se vier como ferramenta deferida, carregue-a com ToolSearch antes.
ARTEFATO: slug 750bb665-4c37-43d2-88c4-87c7af7065f0 (url https://claude.ai/artifact/FTHvv6tHpt3MdQYdgd5PPV).
CAMINHO: <caminho da rotina>
FAÇA EM DOIS PASSOS, porque o banco recusa escrita em documento que já existe sem a versão:
1. Leia o caminho. Se não existir, grave com "set" sem informar versão.
2. Se existir, grave com "set" informando ifVersion (if_version) igual à versão que a leitura devolveu.

CONTEÚDO:
{"dia":"<AAAA-MM-DD>","item":"<item>","hora":"<HH:MM Brasília>","tarefa":"<nome da tarefa>",
 "status":"<limpo | achou | parcial | falhou>",
 "causa":"<sessao | permissao | fonte | trunc | outra — só quando status for parcial ou falhou>",
 "achados":<inteiro>,
 "resumo":"<uma linha, até 140 caracteres, com o número que importa>",
 "fonte":"<o que foi lido: nome do relatório/e-mail, data e hora de chegada em Brasília, quantas linhas/registros, e o que ficou de fora>",
 "detalhe":[ ... ]}

STATUS — escolha um, sempre:
- "limpo": leu a fonte inteira e não há nada a tratar. achados 0.
- "achou": leu a fonte e há pontos a tratar. achados = a contagem definida acima.
- "parcial": leu só parte da fonte (anexo truncado, um de dois relatórios não chegou, uma das fontes inacessível). Conte os achados do que conseguiu ler, diga no resumo o que faltou e preencha causa.
- "falhou": não conseguiu ler a fonte. achados 0 (falha NÃO é achado), detalhe vazio, resumo dizendo exatamente o motivo, e causa preenchida.
CAUSA:
- "sessao": DataJuri, ConfPRO ou ISJ exigiu login/sessão ou navegador indisponível.
- "permissao": o sistema respondeu 403 ou sem permissão.
- "fonte": o e-mail/relatório/robô de origem não chegou ou veio vazio.
- "trunc": o anexo ou arquivo veio cortado ou grande demais para ler inteiro.
- "outra": qualquer outro motivo; explique no resumo.

DETALHE — uma LISTA DE OBJETOS, um por achado, com o máximo de informação:
{"ref":"<CNJ, número do caso ou identificador; nunca inventado>",
 "o_que":"<o que está errado ou pendente, objetivo>",
 "quem":"<responsável, quando a fonte trouxer>",
 "prazo":"<data ou prazo relevante em DD/MM/AAAA ou 'N dias', quando houver; senão omita>",
 "nota":"<contexto completo: tribunal/vara, datas, valores, trecho curto da fonte, o que fazer>",
 "link":"<URL https do compromisso/documento quando a fonte trouxer; senão omita>"}
REGRAS DO DETALHE:
- Até 60 entradas. Se houver mais, as mais urgentes primeiro; "achados" continua com o número cheio.
- Sem "ref" confiável a entrada não entra no detalhe; vai só para o relato.
- Não invente número, nome, prazo, valor nem link. Campo que a fonte não traz é omitido.
- Status "limpo" ou "falhou": detalhe é lista vazia.
