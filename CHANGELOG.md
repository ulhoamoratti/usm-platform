# CHANGELOG

Todas as alterações relevantes da USM Platform serão registradas neste arquivo.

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