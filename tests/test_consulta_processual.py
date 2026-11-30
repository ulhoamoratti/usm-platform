# -*- coding: utf-8 -*-
"""Testes com respostas simuladas no formato da API Pública do DataJud.

Os números de processo abaixo são fictícios (exemplo hipotético).
Rodar: python -m pytest tests -q   (ou python tests/test_consulta_processual.py)
"""
import datetime as dt
import io
import os
import sys

import openpyxl

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services import consulta_processual as cp  # noqa: E402

N_TRT = "00000011120205050001"   # fictício — TRT-5
N_TST = "00000022220205000000"   # fictício — TST


def _reg(num, grau, movs, sync="2026-11-20T10:00:00"):
    return {"numeroProcesso": num, "grau": grau, "tribunal": "TRT5" if grau != "SUP" else "TST",
            "classe": {"nome": "ATOrd"}, "orgaoJulgador": {"nome": "1ª Vara"},
            "dataHoraUltimaAtualizacao": sync, "movimentos": movs}


def test_indices():
    assert cp.indices_do_processo(N_TRT) == ["trt5", "tst"]
    assert cp.indices_do_processo(N_TST) == ["tst"]
    assert cp.indices_do_processo("00000011120208260001") == []   # TJ, fora da JT
    assert cp.tribunal_de_origem(N_TRT) == "TRT-5"


def test_apurar_pega_ultimo_movimento_entre_graus():
    regs = [
        _reg(N_TRT, "G1", [{"codigo": 26, "nome": "Distribuído", "dataHora": "2020-01-01T00:00:00.000Z"}]),
        _reg(N_TRT, "G2", [{"codigo": 51, "nome": "Conclusão", "dataHora": "2026-10-01T09:00:00.000Z"}]),
    ]
    a = cp.apurar(N_TRT, regs)
    assert a["data"] == dt.date(2026, 10, 1)
    assert a["sit"] == "Concluso — aguardando decisão"
    assert "2º grau" in a["inst"]


def test_acoes():
    arq = cp.apurar(N_TRT, [_reg(N_TRT, "G1", [{"codigo": 246, "nome": "Definitivo",
                                                 "dataHora": "2026-09-01T00:00:00"}])])
    assert arq["sit"] == "Baixado / arquivado definitivamente"
    assert cp.acao_isj(arq, dt.date(2026, 1, 1)) == "Arquivar"
    novo = cp.apurar(N_TRT, [_reg(N_TRT, "G1", [{"codigo": 85, "nome": "Petição",
                                                  "dataHora": "2026-11-10T00:00:00"}])])
    assert cp.acao_isj(novo, dt.date(2026, 11, 1)) == "Lançar andamento"
    defasado = cp.apurar(N_TRT, [_reg(N_TRT, "G1", [{"codigo": 85, "nome": "Petição",
                                                      "dataHora": "2026-05-10T00:00:00"}],
                                      sync="2026-05-11T00:00:00")])
    assert cp.acao_isj(defasado, dt.date(2026, 8, 1)) == "Verificar"
    assert cp.acao_isj(None, None) == "Verificar"


def _planilha():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["PASTA", "PROCESSO", "ÁREA", "X", "DATA", "DIAS", "CLASSIFICAÇÃO"])
    ws.append(["1", cp.mascara(N_TRT), "Trabalhista", None, "01/11/2026", 29, "ALTA"])
    ws.append(["2", cp.mascara(N_TST), "Trabalhista", None, "01/11/2026", None, "URGENTE"])  # dias vazio
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def test_fluxo_completo_com_consulta_simulada(monkeypatch=None):
    resp = {
        "trt5": {"hits": {"hits": [{"_source": _reg(N_TRT, "G1", [
            {"codigo": 85, "nome": "Petição", "dataHora": "2026-11-15T00:00:00"}])}]}},
        "tst": {"hits": {"hits": []}},
    }
    chamadas = []

    def falso_post(sessao, url, corpo):
        ind = url.split("api_publica_")[1].split("/")[0]
        chamadas.append((ind, corpo["query"]["terms"]["numeroProcesso"]))
        return resp[ind]

    original, cp._post = cp._post, falso_post
    pausa, cp.PAUSA = cp.PAUSA, 0
    try:
        linhas = cp.ler_prioridades([_planilha()])
        assert [l["cls"] for l in linhas] == ["URGENTE", "ALTA"]
        regs, erros = cp.consultar_datajud([l["dig"] for l in linhas], chave="x")
    finally:
        cp._post, cp.PAUSA = original, pausa
    assert erros == []
    assert sorted(i for i, _ in chamadas) == ["trt5", "tst"]     # um lote por índice
    saida = cp.montar_resultado(linhas, regs)
    por_proc = {cp.digitos(l[3]): l for l in saida}
    assert por_proc[N_TRT][12] == "Lançar andamento"
    assert por_proc[N_TST][12] == "Verificar"
    assert por_proc[N_TST][11] == "Não localizado no DataJud"
    xlsx = cp.gerar_excel(saida, ["TST — 1 processo(s): teste"])
    wb = openpyxl.load_workbook(io.BytesIO(xlsx))
    assert wb.sheetnames == ["Prioridades", "Notas da consulta"]


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("test_"):
            f()
            print("ok", nome)
