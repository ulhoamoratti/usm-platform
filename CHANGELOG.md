# CHANGELOG

Todas as alterações relevantes da USM Platform serão registradas neste arquivo.

---

## Versão 0.3.1 - 01/12/2026

### Encerramento Suzano — leitura das decisões no DJEN

- Para cada processo a arquivar, busca pelo número as intimações publicadas no DJEN (todos os tribunais, sem login e sem captcha) e lê o dispositivo da sentença quando o ISJ e o PJe não trazem o resultado.
- Acórdão posterior que dá provimento a recurso rebaixa o caso para "Conferir".
- Acordo homologado ou extinção sem resolução do mérito encontrados no DJEN passam de "Sem base" para "Conferir", com a data.
- Trecho dos honorários sucumbenciais e do dispositivo vão para a planilha de conferência; menções a alvará e devolução de valores são listadas por data.
- A consulta pública do PJe não foi automatizada: exige desafio anti-robô e o teor dos documentos exige login com certificado.

---

## Versão 0.3.0 - 30/11/2026

### Novo módulo: Encerramento Suzano

Reúne e corrige os scripts unifica_final.py, encerramento.py e despesas_ok.py.

- Relatórios do ISJ lidos com decodificação de acentos em HTML (antes, "Garantia à Execução" codificada não era reconhecida e o valor saía zerado).
- Valores com "R$" ou ilegíveis não viram mais zero em silêncio: são listados na conferência.
- Linhas do relatório com número diferente de células não são mais descartadas.
- Arquivos de entrada nunca são regravados: rodar duas vezes dá o mesmo resultado.
- Planilha da consulta lida pelo nome das colunas, não pela posição.
- Todos os andamentos do processo são considerados; resultados divergentes saem como "Sem base" para conferência nos autos.
- Improcedência e procedência reconhecidas também pelo ISJ, incluindo "julgada procedente" e "procedentes em parte".
- Ação improcedente com garantia ou depósito recursal, sem despesa definitiva, sai como "Sem ônus", com conferência do alvará.
- Ônus atribuído ao litisconsorte com pagamento registrado pelo cliente gera alerta de conferência.
- Data do encerramento, solicitante e advogada passam a ser campos editáveis; achados por processo vêm de planilha opcional.

---

## Versão 0.2.0 - 30/11/2026

### Novo módulo: Consulta Processual

- Consulta em lote de toda a planilha de prioridades do ISJ em todos os TRTs e no TST pela API Pública do DataJud (CNJ), sem login tribunal a tribunal.
- Cada processo de TRT é procurado também no índice do TST.
- Apuração do último andamento entre todos os graus, situação e ação no ISJ (Lançar andamento, Arquivar, Verificar, Sem alteração).
- Busca opcional de publicações no DJEN por número da OAB.
- Planilha de saída com aba de notas e lista de lotes que falharam.
- Uso também pela linha de comando, para agendamento automático.
- Correções em relação ao script anterior: coluna de dias vazia não interrompe mais a execução; a defasagem do DataJud passa a gerar "Verificar".

---

## Versão 0.1.0 - 16/07/2026

### Ambiente

- Projeto criado.
- Python instalado.
- VS Code configurado.
- Streamlit instalado.
- Pandas instalado.
- OpenPyXL instalado.

### Estrutura

- Criação da estrutura inicial do projeto.
- Criação das pastas:
  - assets
  - modules
  - services
  - uploads
  - outputs

### Plataforma

- Nome definido: USM Platform.
- Definido o conceito de ecossistema de ferramentas jurídicas.

### Próxima Sprint

Criar a Home da plataforma.