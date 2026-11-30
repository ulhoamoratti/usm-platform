# -*- coding: utf-8 -*-
"""Testes do encerramento com relatórios simulados no formato HTML do ISJ.

Todos os processos, valores e textos abaixo são fictícios (exemplo hipotético).
"""
import io
import os
import sys

import openpyxl

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services import consulta_processual as cp  # noqa: E402
from services import encerramento as en  # noqa: E402

P_IMP = "0000001-11.2020.5.05.0001"
P_PAR = "0000002-22.2020.5.05.0001"
P_DIV = "0000003-33.2020.5.05.0001"
P_LIT = "0000004-44.2020.5.05.0001"
P_NAO = "0000005-55.2020.5.05.0001"   # não é "Arquivar"


def _html(cab, linhas):
    def tr(cels, tag="td"):
        return "<tr>" + "".join("<%s>%s</%s>" % (tag, c, tag) for c in cels) + "</tr>"
    corpo = tr(cab, "th") + "".join(tr(l) for l in linhas)
    return ("<html><body><table>" + corpo + "</table></body></html>").encode("latin-1")


def _despesas():
    cab = ["N&Uacute;MERO DO PROCESSO", "EMPRESA", "DESPESA", "SITUA&Ccedil;&Atilde;O", "VALOR TOTAL"]
    return _html(cab, [
        [P_IMP, "SUZANO S.A.", "Custas processuais", "Pagamento Efetuado.", "R$ 500,00"],
        [P_IMP, "SUZANO S.A.", "Garantia &agrave; Execu&ccedil;&atilde;o", "Pagamento Efetuado.", "12.345,67"],
        [P_PAR, "SUZANO S.A.", "Pagamento Execu&ccedil;&atilde;o", "Pagamento Efetuado.", "1.000,00"],
        [P_PAR, "SUZANO S.A.", "Honor&aacute;rios periciais", "Pendente", "300,00"],
        [P_LIT, "SUZANO S.A.", "Custas processuais", "Pagamento Efetuado.", "abc"],   # ilegível
    ])


def _andamentos():
    cab = ["N&Uacute;MERO PROCESSO", "TIPO DE ANDAMENTO", "ANDAMENTO"]
    return _html(cab, [
        [P_IMP, "Senten&ccedil;a", "Senten&ccedil;a: a&ccedil;&atilde;o julgada improcedente."],
        [P_PAR, "Senten&ccedil;a", "Pedidos julgados procedentes em parte."],
        [P_DIV, "Senten&ccedil;a", "Julgada procedente."],
        [P_DIV, "Ac&oacute;rd&atilde;o", "Reformada: improcedente."],
        [P_LIT, "Acordo", "Acordo litisconsorte homologado."],
    ])


def _consulta():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(cp.CABECALHO)
    for p, ac in [(P_IMP, "Arquivar"), (P_PAR, "Arquivar"), (P_DIV, "Arquivar"),
                  (P_LIT, "Arquivar"), (P_NAO, "Lançar andamento")]:
        l = [""] * len(cp.CABECALHO)
        l[0], l[3], l[12] = "ALTA", p, ac
        ws.append(l)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _modelo():
    wb = openpyxl.Workbook()
    wb.active.title = "Encerramentos"
    wb.active.append(["Processo"] + ["c%d" % i for i in range(2, 13)])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_valor():
    assert en.valor("R$ 1.234,56") == 1234.56
    assert en.valor("500,00") == 500.0
    assert en.valor("1234.5") == 1234.5
    assert en.valor("abc") is None
    assert en.br(1234567.8) == "1.234.567,80"


def test_entidades_html_decodificadas():
    desp, avisos = en.carregar_despesas(_despesas())
    imp = desp[en.digitos(P_IMP)]
    assert imp["onus"] == 500.0 and imp["restit"] == 12345.67
    assert any("abc" in a for a in avisos)


def test_resultados():
    t = en._resultados_no_texto
    assert t("Julgada procedente.") == {en.PROC}
    assert t("pedidos procedentes em parte") == {en.PARCIAL}
    assert t("parcialmente procedente") == {en.PARCIAL}
    assert t("ação improcedente") == {en.IMPROC}


def test_processar_idempotente_e_campos():
    args = dict(consulta=_consulta(), despesas=_despesas(), andamentos=_andamentos(), modelo=_modelo())
    r1 = en.processar(**args)
    r2 = en.processar(**args)
    assert r1["aptos"] == r2["aptos"] == 3          # IMP, PAR (execução paga pela Suzano) e LIT
    we = openpyxl.load_workbook(io.BytesIO(r1["encerramento"]))["Encerramentos"]
    linhas = {r[0]: r for r in we.iter_rows(min_row=2, values_only=True) if r[0]}
    imp = linhas[P_IMP]
    assert imp[2] == "AÇÃO JULGADA IMPROCEDENTE" and imp[3] == "Com ônus"   # custas pagas
    assert imp[4] in ("", None)                     # há garantia pendente: valor em branco
    assert linhas[P_LIT][3] == "Ônus suportado pelo litisconsorte"
    par = linhas[P_PAR]
    assert par[2] == "AÇÃO JULGADA PARCIALMENTE PROCEDENTE" and par[4] == "1.000,00"
    assert P_DIV not in linhas                      # resultados divergentes -> fora
    conf = openpyxl.load_workbook(io.BytesIO(r1["conferencia"])).active
    textos = [" ".join(str(c or "") for c in r) for r in conf.iter_rows(min_row=2, values_only=True)]
    assert any(P_DIV in x and "divergentes" in x for x in textos)
    uni = openpyxl.load_workbook(io.BytesIO(r1["unificada"])).active
    assert uni.max_column == len(cp.CABECALHO) + 4


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("test_"):
            f()
            print("ok", nome)
