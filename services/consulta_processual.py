# -*- coding: utf-8 -*-
"""
Consulta processual automatizada — Justiça do Trabalho (TRTs e TST).

Substitui a consulta manual TRT por TRT. Usa duas fontes públicas do CNJ,
nenhuma delas exige login no PJe:

1. API Pública do DataJud (CNJ) — metadados e movimentos processuais de
   todos os tribunais. Cada número é consultado, de uma vez, no índice do
   TRT de origem e no índice do TST, cobrindo 1º grau, 2º grau e TST.
   Chave pública publicada pelo CNJ em
   https://datajud-wiki.cnj.jus.br/api-publica/acesso/ (lida a cada
   execução; se a página não responder, usa a última chave conhecida).

2. DJEN — Diário de Justiça Eletrônico Nacional (comunicaapi.pje.jus.br),
   para buscar as comunicações publicadas em nome da advogada (OAB).
   Esse serviço só aceita acessos a partir do Brasil.

Limites que devem constar de qualquer relatório gerado com este módulo:
- O DataJud é alimentado pelos tribunais com atraso variável. A data
  "ATUALIZAÇÃO DA FONTE" informa quando o tribunal enviou o processo pela
  última vez; andamentos posteriores a ela não aparecem.
- O DataJud não traz o conteúdo das decisões, apenas os movimentos
  (tabela processual unificada do CNJ). Motivo de arquivamento, valores e
  alvarás continuam exigindo leitura dos autos.
"""
from __future__ import annotations

import collections
import datetime as _dt
import io
import json
import re
import time
from typing import Callable, Iterable

import requests

DATAJUD_URL = "https://api-publica.datajud.cnj.jus.br/api_publica_{indice}/_search"
DATAJUD_WIKI = "https://datajud-wiki.cnj.jus.br/api-publica/acesso/"
# Chave vigente em 30/11/2026 segundo a Wiki do DataJud. Só é usada se a
# Wiki não responder; o CNJ pode trocá-la a qualquer momento.
DATAJUD_CHAVE_RESERVA = "cDZHYzlZa0JadVREZDJCendQbXY6SkJlTzNjLV9TRENyQk1RdnFKZGRQdw=="
DJEN_URL = "https://comunicaapi.pje.jus.br/api/v1/comunicacao"

LOTE = 100          # números por requisição ao DataJud
TENTATIVAS = 6      # novas tentativas em 429 / 5xx / falha de rede
PAUSA = 1.0         # segundos entre requisições, para não sobrecarregar a API

Progresso = Callable[[int, int, str], None]


# ---------------------------------------------------------------- números
def digitos(x) -> str:
    return re.sub(r"\D", "", str(x or ""))


def mascara(n: str) -> str:
    n = digitos(n)
    if len(n) != 20:
        return n
    return "%s-%s.%s.%s.%s.%s" % (n[:7], n[7:9], n[9:13], n[13], n[14:16], n[16:])


def indices_do_processo(n: str) -> list[str]:
    """Índices do DataJud onde o processo pode estar.

    Numeração CNJ: NNNNNNN-DD.AAAA.J.TR.OOOO. J=5 é a Justiça do Trabalho;
    TR=00 é o TST e TR 01 a 24 são os TRTs. Processo de TRT também é
    procurado no índice do TST, porque o número não muda quando sobe.
    """
    n = digitos(n)
    if len(n) != 20 or n[13] != "5":
        return []
    tr = int(n[14:16])
    if tr == 0:
        return ["tst"]
    if 1 <= tr <= 24:
        return ["trt%d" % tr, "tst"]
    return []


def tribunal_de_origem(n: str) -> str:
    n = digitos(n)
    if len(n) != 20:
        return "?"
    if n[13] != "5":
        return "Fora da Justiça do Trabalho"
    tr = int(n[14:16])
    return "TST" if tr == 0 else "TRT-%d" % tr


# ---------------------------------------------------------------- DataJud
def chave_datajud(sessao: requests.Session | None = None) -> str:
    s = sessao or requests
    try:
        html = s.get(DATAJUD_WIKI, timeout=20).text
        m = re.search(r"APIKey\s+([A-Za-z0-9+/=]{20,})", re.sub(r"<[^>]+>", " ", html))
        if m:
            return m.group(1)
    except requests.RequestException:
        pass
    return DATAJUD_CHAVE_RESERVA


def _post(sessao: requests.Session, url: str, corpo: dict) -> dict:
    espera = 5.0
    ultimo = ""
    for _ in range(TENTATIVAS):
        try:
            r = sessao.post(url, json=corpo, timeout=60)
            if r.status_code == 200:
                return r.json()
            ultimo = "HTTP %d" % r.status_code
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        except requests.RequestException as e:
            ultimo = type(e).__name__
        time.sleep(espera)
        espera = min(espera * 2, 120)
    raise RuntimeError("DataJud não respondeu (%s): %s" % (ultimo, url))


def consultar_datajud(numeros: Iterable[str], progresso: Progresso | None = None,
                      chave: str | None = None) -> tuple[dict[str, list[dict]], list[str]]:
    """Consulta todos os números, agrupados por tribunal, em lotes.

    Retorna (registros, erros). `registros` mapeia o número (só dígitos) para
    a lista de registros do DataJud (um por grau/tribunal em que o processo
    aparece). `erros` lista os lotes que falharam, para nova tentativa.
    """
    sessao = requests.Session()
    sessao.headers.update({
        "Authorization": "APIKey " + (chave or chave_datajud(sessao)),
        "Content-Type": "application/json",
        "User-Agent": "usm-platform/consulta-processual",
    })
    por_indice: dict[str, list[str]] = collections.defaultdict(list)
    for n in dict.fromkeys(digitos(x) for x in numeros):
        for ind in indices_do_processo(n):
            por_indice[ind].append(n)

    tarefas = [(ind, lst[i:i + LOTE]) for ind, lst in sorted(por_indice.items())
               for i in range(0, len(lst), LOTE)]
    registros: dict[str, list[dict]] = collections.defaultdict(list)
    erros: list[str] = []
    for k, (ind, lote) in enumerate(tarefas, 1):
        if progresso:
            progresso(k, len(tarefas), ind.upper())
        corpo = {"size": 10 * len(lote), "query": {"terms": {"numeroProcesso": lote}}}
        try:
            resp = _post(sessao, DATAJUD_URL.format(indice=ind), corpo)
        except RuntimeError as e:
            erros.append("%s — %d processo(s): %s" % (ind.upper(), len(lote), e))
            continue
        for h in resp.get("hits", {}).get("hits", []):
            src = h.get("_source", {})
            src["_indice"] = ind
            registros[src.get("numeroProcesso", "")].append(src)
        time.sleep(PAUSA)
    return dict(registros), erros


# ---------------------------------------------------------------- DJEN
def consultar_djen(numero_oab: str, uf_oab: str, inicio: _dt.date, fim: _dt.date,
                   progresso: Progresso | None = None) -> list[dict]:
    """Comunicações publicadas no DJEN em nome da OAB informada.

    Só funciona a partir de conexão no Brasil (o serviço bloqueia o
    exterior). Os nomes dos campos seguem a API pública do DJEN e devem ser
    conferidos no primeiro uso; o módulo tolera variações de nome.
    """
    sessao = requests.Session()
    sessao.headers["User-Agent"] = "usm-platform/consulta-processual"
    itens, pagina = [], 1
    while True:
        params = {
            "numeroOab": digitos(numero_oab), "ufOab": uf_oab.upper(),
            "dataDisponibilizacaoInicio": inicio.isoformat(),
            "dataDisponibilizacaoFim": fim.isoformat(),
            "pagina": pagina, "itensPorPagina": 100,
        }
        r = sessao.get(DJEN_URL, params=params, timeout=60)
        if r.status_code == 429:
            time.sleep(10)
            continue
        r.raise_for_status()
        dados = r.json()
        lote = dados.get("items") or dados.get("itens") or []
        itens.extend(lote)
        total = int(dados.get("count") or 0)
        if progresso:
            progresso(len(itens), max(total, len(itens)), "DJEN")
        if not lote or len(itens) >= total:
            break
        pagina += 1
        time.sleep(PAUSA)
    return itens


def consultar_djen_processo(numero: str, sessao: requests.Session | None = None) -> list[dict]:
    """Todas as comunicações publicadas no DJEN para um processo (qualquer tribunal).

    Só funciona a partir de conexão no Brasil. Publicações anteriores à
    adoção do DJEN pelo tribunal não constam.
    """
    s = sessao or requests.Session()
    s.headers.setdefault("User-Agent", "usm-platform/consulta-processual")
    itens, pagina, espera = [], 1, 5.0
    while True:
        r = s.get(DJEN_URL, params={"numeroProcesso": digitos(numero), "pagina": pagina,
                                    "itensPorPagina": 100}, timeout=60)
        if r.status_code == 429 and espera <= 80:
            time.sleep(espera)
            espera *= 2
            continue
        r.raise_for_status()
        dados = r.json()
        lote = dados.get("items") or dados.get("itens") or []
        itens.extend(lote)
        if not lote or len(itens) >= int(dados.get("count") or 0):
            break
        pagina += 1
        time.sleep(PAUSA)
    time.sleep(PAUSA)
    return itens


def tabela_djen(itens: list[dict]) -> list[dict]:
    def g(d, *ks):
        for k in ks:
            if d.get(k) not in (None, ""):
                return d[k]
        return ""
    out = []
    for it in itens:
        texto = re.sub(r"<[^>]+>", " ", str(g(it, "texto", "conteudo")))
        out.append({
            "DATA DISPONIBILIZAÇÃO": g(it, "data_disponibilizacao", "dataDisponibilizacao"),
            "TRIBUNAL": g(it, "siglaTribunal", "sigla_tribunal"),
            "PROCESSO": g(it, "numeroprocessocommascara", "numero_processo", "numeroProcesso"),
            "ÓRGÃO": g(it, "nomeOrgao", "nome_orgao"),
            "TIPO": g(it, "tipoComunicacao", "tipo_comunicacao"),
            "TEXTO": re.sub(r"\s+", " ", texto).strip()[:3000],
            "LINK": g(it, "link"),
        })
    return out


# ---------------------------------------------------------------- apuração
ARQUIVAMENTO = {22, 246, 848, 893, 894, 895, 896}
CONCLUSAO = {51, 15101}
REMESSA = 123
SUSPENSAO = {272, 898}

ARQUIVAR = {"Baixado / arquivado definitivamente"}
VERIFICAR = {"Prescrição intercorrente reconhecida", "Execução extinta",
             "Remetido a instância superior — sem registro posterior na base",
             "Não localizado no DataJud", "Fora da Justiça do Trabalho"}


def _data(s: str) -> _dt.datetime | None:
    try:
        return _dt.datetime.strptime(str(s)[:19], "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        try:
            return _dt.datetime.strptime(str(s)[:14], "%Y%m%d%H%M%S")
        except ValueError:
            return None


def apurar(n: str, regs: list[dict]) -> dict | None:
    """Último movimento entre todos os graus/tribunais e situação apurada."""
    melhor = None
    for s in regs:
        for m in s.get("movimentos") or []:
            d = _data(m.get("dataHora", ""))
            if d and (melhor is None or d > melhor[0]):
                melhor = (d, m, s)
    if melhor is None:
        return None
    d, m, s = melhor
    org = (m.get("orgaoJulgador") or s.get("orgaoJulgador") or {}).get("nome", "")
    nome = (m.get("nome") or "").strip()
    cod = m.get("codigo")
    comps = [c.get("nome", "").strip() for c in m.get("complementosTabelados") or [] if c.get("nome")]
    comps = [c for c in comps if c.lower() not in nome.lower()]
    if nome.lower() == "definitivo":
        nome = "Arquivamento definitivo"
    if cod == 898:
        nome, comps = "Suspenso por decisão judicial", []
    txt = nome + (" — " + "; ".join(comps) if comps else "")
    low = txt.lower()
    if cod in SUSPENSAO or ("suspens" in low and "levantamento" not in low and "revogada" not in low):
        sit = "Suspenso / sobrestado por decisão judicial"
    elif "prescri" in low and "intercorrente" in low:
        sit = "Prescrição intercorrente reconhecida"
    elif "extinção da execução" in low:
        sit = "Execução extinta"
    elif cod in ARQUIVAMENTO:
        sit = "Baixado / arquivado definitivamente"
    elif cod == REMESSA:
        sit = "Remetido a instância superior — sem registro posterior na base"
    elif cod in CONCLUSAO:
        sit = "Concluso — aguardando decisão"
    else:
        sit = "Em tramitação"
    grau = {"G1": "1º grau", "G2": "2º grau", "SUP": "TST"}.get(s.get("grau", ""), s.get("grau", ""))
    sync = max((str(x.get("dataHoraUltimaAtualizacao") or "")[:10] for x in regs), default="")
    return {
        "texto": "%s%s desde %s" % (txt, " — " + org if org else "", d.strftime("%d/%m/%Y")),
        "data": d.date(), "sit": sit,
        "classe": (s.get("classe") or {}).get("nome", ""),
        "inst": "%s — %s%s" % (s.get("tribunal", ""), grau, " — " + org if org else ""),
        "sync": sync,
    }


def acao_isj(a: dict | None, data_isj: _dt.date | None) -> str:
    if a is None or a["sit"] in VERIFICAR:
        return "Verificar"
    if a["sit"] in ARQUIVAR:
        return "Arquivar"
    if data_isj and a["data"] > data_isj:
        return "Lançar andamento"
    if data_isj and a["sync"] and a["sync"] < data_isj.isoformat():
        # o tribunal não envia o processo ao DataJud desde antes do último
        # lançamento no ISJ: a base pode estar defasada
        return "Verificar"
    return "Sem alteração na movimentação processual"


def divergencia(a: dict | None, data_isj: _dt.date | None) -> str:
    if a is None or data_isj is None:
        return ""
    if a["data"] > data_isj:
        return "Há andamento posterior ao do ISJ"
    if a["data"] < data_isj:
        return "ISJ com lançamento mais recente"
    return "Coincide"


# ---------------------------------------------------------------- planilha ISJ
ORDEM = {"URGENTE": 0, "PRIORIDADE": 1, "ALTA": 2, "MÉDIA": 3, "BAIXA": 4}


def _data_br(v) -> _dt.date | None:
    if isinstance(v, _dt.datetime):
        return v.date()
    if isinstance(v, _dt.date):
        return v
    try:
        d, m, a = str(v).strip()[:10].split("/")
        return _dt.date(int(a), int(m), int(d))
    except (ValueError, AttributeError):
        return None


def _inteiro(v) -> int:
    try:
        return int(float(str(v).replace(",", ".")))
    except (TypeError, ValueError):
        return 0


def ler_prioridades(arquivos: Iterable) -> list[dict]:
    """Lê as planilhas de prioridade exportadas do ISJ.

    Layout esperado (mesmo do consolida_prior.py): A pasta, B processo,
    C área, E data do último andamento, F dias sem atualização,
    G classificação. Aceita caminho ou arquivo enviado pelo Streamlit.
    """
    import openpyxl
    linhas = []
    for f in arquivos:
        fonte = io.BytesIO(f.getvalue()) if hasattr(f, "getvalue") else f
        ws = openpyxl.load_workbook(fonte, data_only=True, read_only=True).worksheets[0]
        for r in ws.iter_rows(min_row=2, values_only=True):
            r = list(r) + [None] * 7
            if not r[1]:
                continue
            linhas.append({
                "pasta": str(r[0] or ""), "proc": str(r[1]), "area": r[2] or "",
                "disj": _data_br(r[4]), "dias": _inteiro(r[5]),
                "cls": str(r[6] or "").strip().upper(), "dig": digitos(r[1]),
            })
    linhas.sort(key=lambda x: (ORDEM.get(x["cls"], 9), -x["dias"]))
    return linhas


CABECALHO = ["CLASSIFICAÇÃO", "DIAS SEM ATUALIZAÇÃO", "NÚMERO DA PASTA", "NÚMERO PROCESSO",
             "ÁREA", "TRIBUNAL", "DATA DO ÚLT. ANDAMENTO (ISJ)",
             "ÚLTIMO ANDAMENTO (CONSULTA)", "DATA DO ÚLT. ANDAMENTO (CONSULTA)",
             "INSTÂNCIA / ÓRGÃO ATUAL", "CLASSE ATUAL", "SITUAÇÃO APURADA",
             "AÇÃO NO ISJ", "DIVERGÊNCIA x ISJ", "ATUALIZAÇÃO DA FONTE"]


def montar_resultado(linhas: list[dict], registros: dict[str, list[dict]]) -> list[list]:
    saida = []
    for L in linhas:
        a = apurar(L["dig"], registros.get(L["dig"], []))
        trib = tribunal_de_origem(L["dig"])
        if a is None:
            sit = "Fora da Justiça do Trabalho" if trib == "Fora da Justiça do Trabalho" \
                else "Não localizado no DataJud"
            saida.append([L["cls"], L["dias"], L["pasta"], L["proc"], L["area"], trib, L["disj"],
                          sit, None, None, None, sit, "Verificar", "", ""])
            continue
        saida.append([L["cls"], L["dias"], L["pasta"], L["proc"], L["area"], trib, L["disj"],
                      a["texto"], a["data"], a["inst"], a["classe"], a["sit"],
                      acao_isj(a, L["disj"]), divergencia(a, L["disj"]), a["sync"]])
    return saida


def gerar_excel(saida: list[list], erros: list[str], djen: list[dict] | None = None) -> bytes:
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    cores = {"URGENTE": "C62828", "PRIORIDADE": "EF6C00", "ALTA": "F9A825",
             "MÉDIA": "1565C0", "BAIXA": "546E7A"}
    cor_acao = {"Arquivar": "6A1B9A", "Verificar": "C62828", "Lançar andamento": "1B5E20",
                "Sem alteração na movimentação processual": "546E7A"}
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Prioridades"
    ws.append(CABECALHO)
    for linha in saida:
        ws.append(linha)
    for c in range(1, len(CABECALHO) + 1):
        cel = ws.cell(row=1, column=c)
        cel.fill = PatternFill("solid", fgColor="4D42B7" if c < 8 else "1B5E20")
        cel.font = Font(bold=True, color="FFFFFF", size=10)
        cel.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.cell(row=1, column=13).fill = PatternFill("solid", fgColor="B8860B")
    ws.row_dimensions[1].height = 44
    larg = [14, 12, 11, 24, 20, 10, 14, 62, 14, 38, 14, 34, 32, 30, 15]
    for i, w in enumerate(larg, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for r in range(2, ws.max_row + 1):
        ws.cell(row=r, column=1).font = Font(bold=True, color=cores.get(ws.cell(row=r, column=1).value, "000000"))
        ac = ws.cell(row=r, column=13)
        ac.font = Font(bold=True, color=cor_acao.get(ac.value, "000000"))
        for c in range(1, len(CABECALHO) + 1):
            ws.cell(row=r, column=c).alignment = Alignment(wrap_text=True, vertical="top")
        for c in (7, 9):
            ws.cell(row=r, column=c).number_format = "DD/MM/YYYY"
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = "A1:O%d" % ws.max_row

    if djen:
        wd = wb.create_sheet("Publicações DJEN")
        cab = list(djen[0].keys())
        wd.append(cab)
        for d in djen:
            wd.append([d[k] for k in cab])
        for i, w in enumerate([14, 10, 26, 30, 16, 100, 30], 1):
            wd.column_dimensions[get_column_letter(i)].width = w
        wd.freeze_panes = "A2"

    wn = wb.create_sheet("Notas da consulta")
    wn.column_dimensions["A"].width = 120
    wn.append(["Consulta gerada em %s pela API Pública do DataJud (CNJ)." % _dt.datetime.now().strftime("%d/%m/%Y %H:%M")])
    wn.append(["A coluna ATUALIZAÇÃO DA FONTE indica quando o tribunal enviou o processo ao DataJud pela última vez; andamentos posteriores não aparecem."])
    wn.append(["O DataJud não contém o teor das decisões. Arquivamento, valores e alvarás devem ser confirmados nos autos antes do encerramento."])
    if erros:
        wn.append([""])
        wn.append(["LOTES QUE FALHARAM — repetir a consulta:"])
        for e in erros:
            wn.append([e])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def resumo(saida: list[list]) -> collections.Counter:
    return collections.Counter(l[12] for l in saida)


# ---------------------------------------------------------------- linha de comando
def main(argv: list[str] | None = None) -> int:
    """Uso: python -m services.consulta_processual planilha1.xlsx [planilha2.xlsx ...]
            [--saida arquivo.xlsx] [--oab 12345 --uf BA --dias 7]

    Pode ser agendado no Agendador de Tarefas do Windows para rodar sozinho.
    """
    import argparse
    p = argparse.ArgumentParser(description="Consulta processual automatizada (DataJud + DJEN)")
    p.add_argument("planilhas", nargs="+")
    p.add_argument("--saida", default="outputs/consulta_processual_%s.xlsx" % _dt.date.today().strftime("%Y%m%d"))
    p.add_argument("--bruto", help="salvar também os registros brutos do DataJud (JSON)")
    p.add_argument("--oab")
    p.add_argument("--uf")
    p.add_argument("--dias", type=int, default=7)
    a = p.parse_args(argv)

    linhas = ler_prioridades(a.planilhas)
    print("processos lidos:", len(linhas))
    regs, erros = consultar_datajud([l["dig"] for l in linhas],
                                    lambda k, t, i: print("  lote %d/%d %s" % (k, t, i)))
    djen = None
    if a.oab and a.uf:
        hoje = _dt.date.today()
        djen = tabela_djen(consultar_djen(a.oab, a.uf, hoje - _dt.timedelta(days=a.dias), hoje))
        print("publicações DJEN:", len(djen))
    saida = montar_resultado(linhas, regs)
    import os
    os.makedirs(os.path.dirname(a.saida) or ".", exist_ok=True)
    with open(a.saida, "wb") as fh:
        fh.write(gerar_excel(saida, erros, djen))
    if a.bruto:
        with open(a.bruto, "w", encoding="utf-8") as fh:
            json.dump({"datajud": {"hits": [s for v in regs.values() for s in v]}}, fh, ensure_ascii=False)
    print("arquivo:", a.saida)
    for k, v in resumo(saida).most_common():
        print("%5d  %s" % (v, k))
    for e in erros:
        print("FALHA:", e)
    return 1 if erros else 0


if __name__ == "__main__":
    raise SystemExit(main())
