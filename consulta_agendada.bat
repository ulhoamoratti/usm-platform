@echo off
REM Consulta processual automatica (DataJud + DJEN).
REM Agende este arquivo no Agendador de Tarefas do Windows.
REM Ajuste o caminho da planilha exportada do ISJ, a OAB e a UF abaixo.
cd /d "%~dp0"
if not exist outputs mkdir outputs
python -m services.consulta_processual "uploads\prioridades.xlsx" --oab NUMERO_OAB --uf UF --dias 3 >> "outputs\consulta_agendada.log" 2>&1
