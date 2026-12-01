# Instalação e uso — USM Platform (Windows)

Guia para colocar no ar os módulos **Consulta Processual** e **Encerramento Suzano**.

## 1. Programas necessários (uma única vez)

| Programa | Como conferir | Onde baixar |
|---|---|---|
| Visual Studio Code | Já está configurado | https://code.visualstudio.com |
| Python | No terminal: `python --version` | https://www.python.org/downloads — na instalação, marcar **"Add python.exe to PATH"** |
| Git | No terminal: `git --version` | https://git-scm.com/download/win — aceitar as opções padrão |

Depois de instalar qualquer um deles, feche e abra o VS Code de novo.

## 2. Abrir o projeto e o terminal

1. Abra o **Visual Studio Code**.
2. Menu **Arquivo → Abrir Pasta…** e escolha a pasta `usm-platform`.
3. Menu **Terminal → Novo Terminal**. O terminal abre na parte de baixo da tela.

## 3. Baixar a versão nova

No terminal:

```
git status
```

- **Se aparecer `On branch ...`**, a pasta já está ligada ao GitHub. Rode, um por vez:

```
git fetch origin
```
```
git checkout claude/friendly-franklin-wvhhla
```
```
git pull origin claude/friendly-franklin-wvhhla
```

- **Se aparecer `not a git repository`**, a pasta não está ligada ao GitHub. Baixe uma cópia nova em Documentos:

```
cd $HOME\Documents
```
```
git clone -b claude/friendly-franklin-wvhhla https://github.com/ulhoamoratti/usm-platform.git usm-platform-github
```

O Windows abrirá o navegador para entrar no GitHub: autorize. Depois, em **Arquivo → Abrir Pasta…**, abra `Documentos\usm-platform-github` e abra um novo terminal.

Se o Git mostrar `would be overwritten` ou `conflict`, **pare** e envie a mensagem: há alterações locais que não podem ser perdidas.

## 4. Instalar as bibliotecas

```
python -m pip install -r requirements.txt
```

Se aparecer `'python' não é reconhecido`, use `py` no lugar de `python` (vale para todos os comandos deste guia).

## 5. Abrir a plataforma

```
python -m streamlit run app.py
```

O navegador abre em `http://localhost:8501`. Para encerrar, clique no terminal e pressione **Ctrl + C**.

## 6. Uso

### Consulta Processual
1. No menu lateral, **Consulta Processual**.
2. Envie a(s) planilha(s) de prioridades exportada(s) do ISJ.
3. Opcional: abra **Publicações no DJEN**, marque a opção e informe número da OAB, UF e quantidade de dias.
4. Clique em **Consultar** e depois em **Baixar planilha**.

### Encerramento Suzano
1. No menu lateral, **Encerramento Suzano**.
2. Envie: (1) a planilha baixada na Consulta Processual; (2) o modelo oficial de encerramento; (3) o relatório ISJ "Despesas — Analítico Escritório"; (4) o relatório ISJ "Registro de Atualização de Andamentos".
3. Mantenha marcada a leitura do DJEN.
4. Clique em **Processar** e baixe as três planilhas.

## 7. Consulta automática diária (opcional)

1. Crie a pasta `uploads` dentro do projeto, se não existir, e salve nela a planilha do ISJ com o nome `prioridades.xlsx`.
2. No VS Code, abra `consulta_agendada.bat` e troque `NUMERO_OAB` e `UF` pelos dados da OAB. Salve.
3. Dê dois cliques no `.bat` para testar. O resultado fica em `outputs`, com o registro em `outputs\consulta_agendada.log`.
4. Menu Iniciar → **Agendador de Tarefas** → **Criar Tarefa Básica…**
   - Nome: `USM - Consulta processual`
   - Disparador: **Diariamente**, no horário desejado
   - Ação: **Iniciar um programa** → **Procurar…** → escolha o `consulta_agendada.bat`
   - Concluir.

O computador precisa estar ligado e conectado no horário agendado.

## 8. Teste rápido de funcionamento (opcional)

```
python tests\test_consulta_processual.py
```
```
python tests\test_encerramento.py
```

Todas as linhas devem começar com `ok`.

## Problemas comuns

| Mensagem | O que fazer |
|---|---|
| `'python' não é reconhecido` | Usar `py`, ou reinstalar o Python marcando "Add python.exe to PATH" |
| `No module named streamlit` | Repetir o passo 4 |
| `Port 8501 is already in use` | A plataforma já está aberta em outra janela do terminal; usar essa ou fechá-la com Ctrl + C |
| "DataJud não respondeu (HTTP 429)" | Limite de consultas da API; aguardar alguns minutos e consultar de novo |
| "Coluna ... não encontrada" | O relatório do ISJ veio com outro nome de coluna; enviar o arquivo para ajuste |
