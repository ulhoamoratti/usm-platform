# -*- coding: utf-8 -*-
"""
Encerramento Suzano — motivo do encerramento e planilha no modelo oficial.

Reúne e corrige os antigos scripts unifica_final.py, encerramento.py e
despesas_ok.py. Entradas:

- planilha da Consulta Processual (services.consulta_processual), lida
  pelos NOMES das colunas, nunca pela posição;
- relatório "Despesas - Analítico Escritório" do ISJ (.xls em HTML);
- relatório "Pastas - Registro de Atualização de Andamentos" do ISJ;
- opcional: planilha de motivos apurados no PJe (aba "Motivos",
  coluna A processo, coluna G tipo de decisão);
- opcional: planilha de achados por processo (coluna A processo,
  coluna B observação), em substituição ao dicionário fixo do script;
- modelo oficial da planilha de encerramento (aba "Encerramentos").

Nada é gravado sobre os arquivos de entrada: rodar duas vezes produz o
mesmo resultado.
"""
from __future__ import annotations

import collections
import datetime as _dt
import html as _html
import io
import re
import unicodedata

import pandas as pd

# ---------------------------------------------------------------- utilidades
def digitos(x) -> str:
    return re.sub(r"\D", "", str(x or ""))


def sem_acento(s) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(s or ""))
                   if unicodedata.category(c) != "Mn").lower()


def valor(s) -> float | None:
    """'R$ 1.234,56' -> 1234.56. Devolve None se não for número (não zera em silêncio)."""
    t = str(s or "").replace("R$", "").replace("\xa0", " ").strip()
    if not t:
        return 0.0
    neg = t.startswith("-") or (t.startswith("(") and t.endswith(")"))
    t = t.strip("-() ").replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})*(,\d+)?|\d+(,\d+)?", t):
        v = float(t.replace(".", "").replace(",", "."))
    elif re.fullmatch(r"\d+(\.\d+)?", t):            # já vem com ponto decimal
        v = float(t)
    else:
        return None
    return -v if neg else v


def br(v: float) -> str:
    s = "%.2f" % v
    inteiro, dec = s.split(".")
    inteiro = re.sub(r"(\d)(?=(\d{3})+$)", r"\1.", inteiro)
    return "%s,%s" % (inteiro, dec)


def _bytes(f) -> bytes:
    if hasattr(f, "getvalue"):
        return f.getvalue()
    if isinstance(f, (bytes, bytearray)):
        return bytes(f)
    with open(f, "rb") as fh:
        return fh.read()


# ---------------------------------------------------------------- leitura dos relatórios do ISJ
def ler_tabela_html(f, coluna_chave: str) -> pd.DataFrame:
    """Lê um relatório .xls do ISJ (que é HTML) mantendo tudo como texto.

    - Decodifica entidades HTML (&agrave;, &ccedil;, &nbsp; ...): sem isso,
      "Garantia à Execução" não era reconhecida e o valor saía zerado.
    - Não usa pd.read_html, que lê '500,00' como 50000.
    - O cabeçalho é a primeira linha que contém `coluna_chave`; linhas com
      número diferente de células são completadas, não descartadas.
    """
    raw = _bytes(f)
    for enc in ("utf-8", "latin-1"):
        try:
            h = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    linhas = []
    for m in re.finditer(r"<tr[^>]*>(.*?)</tr>", h, re.S | re.I):
        cels = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", m.group(1), re.S | re.I)
        linhas.append([re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                       for c in cels])
    chave = sem_acento(coluna_chave)
    ini = next((i for i, l in enumerate(linhas) if any(sem_acento(c) == chave for c in l)), None)
    if ini is None:
        raise ValueError("Coluna '%s' não encontrada no relatório." % coluna_chave)
    hdr = linhas[ini]
    dados = [(l + [""] * len(hdr))[:len(hdr)] for l in linhas[ini + 1:] if any(l)]
    df = pd.DataFrame(dados, columns=hdr)
    return df


def _col(df: pd.DataFrame, *nomes: str) -> str:
    alvo = {sem_acento(n) for n in nomes}
    for c in df.columns:
        if sem_acento(c) in alvo:
            return c
    raise KeyError("Coluna não encontrada: %s" % " / ".join(nomes))


PAGO = "pagamento efetuado"
PAGTO_EXEC = {"Pagamento Execução", "Pagamento Acordo", "Pagamento Remanescente", "Pagamento Pensão"}
ONUS = {"Custas processuais", "Pagamento Execução", "Pagamento Acordo", "Pagamento Remanescente",
        "Pagamento Pensão", "INSS - Cota reclamada", "Honorários periciais", "Honorários advocatícios",
        "Honorários prévios", "DARF", "FGTS"}
RESTIT = {"Garantia à Execução", "Depósito Recursal"}
_ONUS_N = {sem_acento(x) for x in ONUS}
_RESTIT_N = {sem_acento(x) for x in RESTIT}
_PAGTO_N = {sem_acento(x) for x in PAGTO_EXEC}


def carregar_despesas(f) -> tuple[dict, list[str]]:
    d = ler_tabela_html(f, "DESPESA")
    c_proc = _col(d, "NÚMERO DO PROCESSO", "NÚMERO PROCESSO")
    c_sit, c_desp = _col(d, "SITUAÇÃO"), _col(d, "DESPESA")
    c_emp, c_val = _col(d, "EMPRESA"), _col(d, "VALOR TOTAL")
    avisos = []
    desp: dict[str, dict] = {}
    for _, r in d.iterrows():
        n = digitos(r[c_proc])
        if not n:
            continue
        e = desp.setdefault(n, {"itens": collections.defaultdict(float), "tipos": set(), "pagos": set(),
                                "empresas": set(), "onus": 0.0, "restit": 0.0, "pagou_exec": False,
                                "nao_classificadas": set()})
        tipo = r[c_desp].strip()
        e["tipos"].add(tipo)
        if not sem_acento(r[c_sit]).startswith(PAGO):
            continue
        v = valor(r[c_val])
        if v is None:
            avisos.append("Valor ilegível no processo %s (%s): '%s' — não somado." % (r[c_proc], tipo, r[c_val]))
            continue
        e["pagos"].add(tipo)
        e["itens"][tipo] += v
        if r[c_emp]:
            e["empresas"].add(r[c_emp].strip())
        t = sem_acento(tipo)
        if t in _ONUS_N:
            e["onus"] += v
        elif t in _RESTIT_N:
            e["restit"] += v
        else:
            e["nao_classificadas"].add(tipo)
        if t in _PAGTO_N:
            e["pagou_exec"] = True
    for e in desp.values():
        e["resumo"] = "; ".join("%s (%s)" % (k, "pago" if k in e["pagos"] else "em aberto")
                                for k in sorted(e["tipos"]))
        e["detalhe"] = "; ".join("%s R$ %s" % (k, br(v)) for k, v in sorted(e["itens"].items()))
    return desp, avisos


def carregar_andamentos(f) -> dict[str, list[str]]:
    """Todos os andamentos de cada processo (não só o último da lista)."""
    a = ler_tabela_html(f, "ANDAMENTO")
    c_proc = _col(a, "NÚMERO PROCESSO", "NÚMERO DO PROCESSO")
    c_txt = _col(a, "ANDAMENTO")
    out: dict[str, list[str]] = collections.defaultdict(list)
    for _, r in a.iterrows():
        n = digitos(r[c_proc])
        if n and r[c_txt]:
            out[n].append(r[c_txt])
    return dict(out)


def carregar_motivos_pje(f) -> dict[str, str]:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(_bytes(f)), data_only=True)
    ws = wb["Motivos"] if "Motivos" in wb.sheetnames else wb.worksheets[0]
    out = {}
    for r in ws.iter_rows(min_row=2, values_only=True):
        if r and r[0]:
            out[digitos(r[0])] = str(r[6] or "") if len(r) > 6 else ""
    return out


def carregar_achados(f) -> dict[str, str]:
    import openpyxl
    ws = openpyxl.load_workbook(io.BytesIO(_bytes(f)), data_only=True).worksheets[0]
    return {digitos(r[0]): str(r[1]) for r in ws.iter_rows(min_row=2, values_only=True)
            if r and r[0] and len(r) > 1 and r[1]}


# ---------------------------------------------------------------- motivo do encerramento
IMPROC = "Ação improcedente"
PARCIAL = "Ação procedente em parte"
PROC = "Ação procedente"
ACORDO_LIT = "Acordo litisconsorte"


def _resultados_no_texto(t: str) -> set[str]:
    t = sem_acento(t)
    achados = set()
    if re.search(r"procedentes? em parte", t):
        achados.add(PARCIAL)
        t = re.sub(r"procedentes? em parte", " ", t)
    if "acordo litisconsorte" in t or "acordo pelo litisconsorte" in t:
        achados.add(ACORDO_LIT)
    if re.search(r"p[a]?rcialmente procedente", t):
        achados.add(PARCIAL)
    if "improcedente" in t:
        achados.add(IMPROC)
    # "procedente"/"procedentes" isolado, sem "im" antes e sem "parcialmente" antes
    if re.search(r"(?<!im)(?<!parcialmente )(?<!pacialmente )\bprocedentes?\b", t):
        achados.add(PROC)
    return achados


def resultado(n: str, andamentos: dict, motivos_pje: dict) -> tuple[str | None, str, str]:
    """(resultado, fonte, observação). Resultado None quando não apurado ou contraditório."""
    achados = set()
    for txt in andamentos.get(n, []):
        achados |= _resultados_no_texto(txt)
    fonte = "ISJ"
    if not achados:
        tipo = sem_acento(motivos_pje.get(n, ""))
        if "parcialmente procedente" in tipo:
            achados, fonte = {PARCIAL}, "PJe"
        elif "improcedente" in tipo:
            achados, fonte = {IMPROC}, "PJe"
        elif "procedente" in tipo:
            achados, fonte = {PROC}, "PJe"
    if not achados:
        return None, "", "Resultado da ação não apurado"
    if ACORDO_LIT in achados:
        return ACORDO_LIT, fonte, ""
    if len(achados) > 1:
        return None, fonte, "Andamentos com resultados divergentes (%s) — conferir nos autos" % ", ".join(sorted(achados))
    return achados.pop(), fonte, ""


def adimplemento(n: str, andamentos: dict, desp: dict) -> tuple[str | None, str]:
    t = sem_acento(" ".join(andamentos.get(n, [])))
    if "adimplida pelo litisconsorte" in t:
        return "Execução adimplida pelo litisconsorte", "ISJ"
    if "adimplida pela suzano" in t:
        return "Execução adimplida pela Suzano", "ISJ"
    e = desp.get(n)
    if e and e["pagou_exec"] and any("SUZANO" in x.upper() for x in e["empresas"]):
        return "Execução adimplida pela Suzano", "despesas ISJ"
    return None, ""


# ---------------------------------------------------------------- DJEN (texto das decisões)
_RX_IMP = re.compile(r"julg\w*\s+(?:totalmente\s+)?improcedentes?")
_RX_PAR = re.compile(r"julg\w*\s+(?:parcialmente\s+procedentes?|procedentes?\s+em\s+parte)")
_RX_PROC = re.compile(r"julg\w*\s+procedentes?(?!\s+em\s+parte)")
_RX_REFORMA = re.compile(r"\b(?:dar|dou|deu|dando|dado|da-se|dar-lhe|dou-lhe)\s+(?:parcial\s+)?provimento")
_RX_ACORDO = re.compile(r"homolog\w*\s+(?:o\s+|a\s+)?(?:acordo|transacao|conciliacao)")
_RX_SEMMERITO = re.compile(r"sem\s+resolucao\s+(?:do|de)\s+merito|extingo\s+o\s+processo")


def _djen_campo(it: dict, *ks):
    for k in ks:
        if it.get(k) not in (None, ""):
            return it[k]
    return ""


def _djen_data(it: dict) -> _dt.date | None:
    v = str(_djen_campo(it, "data_disponibilizacao", "dataDisponibilizacao"))[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return _dt.datetime.strptime(v, fmt).date()
        except ValueError:
            pass
    return None


def _trecho(t: str, m: re.Match, raio: int = 220) -> str:
    return "…" + t[max(0, m.start() - raio): m.end() + raio].strip() + "…"


def analisar_djen(itens: list[dict]) -> dict:
    """Lê as comunicações do DJEN de um processo e extrai o que interessa ao encerramento.

    Devolve resultado (da sentença mais recente com dispositivo reconhecível),
    data e trecho, se há acórdão posterior que deu provimento a recurso,
    trecho sobre honorários sucumbenciais e datas em que se fala em alvará ou
    devolução de valores. Nada aqui é conclusivo sem o trecho: o trecho vai
    para a planilha de conferência.
    """
    docs = []
    for it in itens:
        bruto = re.sub(r"<[^>]+>", " ", _html.unescape(str(_djen_campo(it, "texto", "conteudo"))))
        docs.append({
            "data": _djen_data(it) or _dt.date.min,
            "tipo": sem_acento(_djen_campo(it, "tipoDocumento", "tipo_documento", "nomeClasse")),
            "t": re.sub(r"\s+", " ", sem_acento(bruto)),
            "link": _djen_campo(it, "link"),
        })
    docs.sort(key=lambda d: d["data"])
    out = {"resultado": None, "data": None, "trecho": "", "link": "", "reforma": None,
           "honorarios": "", "alvaras": [], "devolucoes": [], "acordo": None, "sem_merito": None,
           "qtd": len(docs)}
    for d in docs:
        t = d["t"]
        eh_acordao = "acordao" in d["tipo"] or "acordam" in t
        if not eh_acordao:
            for rx, res in ((_RX_PAR, PARCIAL), (_RX_IMP, IMPROC), (_RX_PROC, PROC)):
                m = rx.search(t)
                if m:
                    out.update(resultado=res, data=d["data"], trecho=_trecho(t, m), link=d["link"],
                               reforma=None)
                    break
            m = re.search(r"honorarios[^.]{0,80}sucumb", t)
            if m:
                out["honorarios"] = _trecho(t, m, 300)
        if eh_acordao and out["resultado"] and d["data"] >= out["data"]:
            m = _RX_REFORMA.search(t)
            if m:
                out["reforma"] = (d["data"], _trecho(t, m))
        m = _RX_ACORDO.search(t)
        if m:
            out["acordo"] = (d["data"], _trecho(t, m))
        m = _RX_SEMMERITO.search(t)
        if m:
            out["sem_merito"] = (d["data"], _trecho(t, m))
        if "alvara" in t:
            out["alvaras"].append(d["data"])
        if re.search(r"devolu\w+\s+(?:de\s+)?(?:saldo|valor|valores|deposito|quantia)", t):
            out["devolucoes"].append(d["data"])
    return out


def _f(d) -> str:
    return d.strftime("%d/%m/%Y") if d and d != _dt.date.min else "data não informada"


def motivo(n: str, andamentos: dict, motivos_pje: dict, desp: dict,
           djen: dict | None = None) -> tuple[str, str, str]:
    """(motivo, base, situação) — situação: Confirmado, Conferir ou Sem base."""
    res, fres, obs = resultado(n, andamentos, motivos_pje)
    adi, fadi = adimplemento(n, andamentos, desp)
    rebaixar = False
    if res is None and djen and djen.get("resultado"):
        res = djen["resultado"]
        fres = "DJEN — sentença publicada em %s" % _f(djen["data"])
        if obs.startswith("Andamentos com resultados divergentes"):
            fres += " (ISJ com andamentos divergentes)"
            rebaixar = True
        if djen.get("reforma"):
            fres += " | ATENÇÃO: acórdão de %s deu provimento a recurso — confirmar se reformou" % _f(djen["reforma"][0])
            rebaixar = True
    if res is None:
        base = obs
        if djen is not None:
            if djen.get("acordo"):
                base += "; DJEN: acordo homologado em %s — identificar quem pagou" % _f(djen["acordo"][0])
            elif djen.get("sem_merito"):
                base += "; DJEN: extinção sem resolução do mérito em %s" % _f(djen["sem_merito"][0])
            else:
                base += "; DJEN: %d publicação(ões), nenhuma com dispositivo reconhecível" % djen.get("qtd", 0)
        base += "; %s (%s)" % (adi, fadi) if adi else ""
        return "", base, "Conferir" if djen and (djen.get("acordo") or djen.get("sem_merito")) else "Sem base"
    sit = "Conferir" if rebaixar else "Confirmado"
    if res in (IMPROC, ACORDO_LIT):
        return "Baixar Provisão. %s." % res, "Resultado: %s" % fres, sit
    if adi:
        return ("Baixar Provisão. %s. %s" % (res, adi),
                "Resultado: %s | Adimplemento: %s" % (fres, fadi), sit)
    return ("Baixar Provisão. %s." % res,
            "Resultado: %s | sem registro de pagamento da execução" % fres, "Conferir")


# ---------------------------------------------------------------- planilha da consulta
def ler_consulta(f) -> tuple[list[dict], list]:
    import openpyxl
    ws = openpyxl.load_workbook(io.BytesIO(_bytes(f)), data_only=True).worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    hdr = [sem_acento(c) for c in rows[0]]

    def idx(nome):
        try:
            return hdr.index(sem_acento(nome))
        except ValueError:
            raise KeyError("A planilha da consulta não tem a coluna '%s'." % nome)
    i_proc, i_acao, i_cls = idx("NÚMERO PROCESSO"), idx("AÇÃO NO ISJ"), idx("CLASSIFICAÇÃO")
    return [{"proc": r[i_proc], "acao": r[i_acao], "cls": r[i_cls], "linha": list(r)}
            for r in rows[1:] if r and r[i_proc]], list(rows[0])


# ---------------------------------------------------------------- processamento
def processar(consulta, despesas, andamentos, modelo, motivos_pje=None, achados=None,
              data_encerramento: _dt.date | None = None,
              solicitante: str = "Controller Suzi",
              advogada: str = "Stéphany Ulhôa Moratti",
              buscar_djen=None, progresso=None) -> dict:
    """`buscar_djen`: função número -> lista de comunicações do DJEN
    (services.consulta_processual.consultar_djen_processo). Se informada,
    cada processo a arquivar é lido no DJEN para completar o motivo, o
    trecho dos honorários e os indícios de alvará/devolução."""
    desp, avisos = carregar_despesas(despesas)
    andam = carregar_andamentos(andamentos)
    mpje = carregar_motivos_pje(motivos_pje) if motivos_pje else {}
    ach = carregar_achados(achados) if achados else {}
    linhas, cab = ler_consulta(consulta)
    data_txt = (data_encerramento or _dt.date.today()).strftime("%d/%m/%Y")

    unificada, aptos, pend = [], [], []
    cont = collections.Counter()
    djen: dict[str, dict] = {}
    if buscar_djen:
        alvo = [digitos(L["proc"]) for L in linhas if L["acao"] == "Arquivar"]
        for k, n in enumerate(alvo, 1):
            if progresso:
                progresso(k, len(alvo), "DJEN")
            try:
                djen[n] = analisar_djen(buscar_djen(n))
            except Exception as exc:  # noqa: BLE001 — falha de rede vira aviso, não interrompe
                avisos.append("DJEN não respondeu para %s: %s" % (n, exc))
    for L in linhas:
        n = digitos(L["proc"])
        e = desp.get(n)
        mot = base = sit = ""
        if L["acao"] == "Arquivar":
            mot, base, sit = motivo(n, andam, mpje, desp, djen.get(n))
            cont[sit] += 1
            (aptos if sit == "Confirmado" else pend).append((L, n, mot, base, sit))
        unificada.append(L["linha"] + [mot, base, sit, e["resumo"] if e else ""])

    # ---- planilha de encerramento (modelo oficial)
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(_bytes(modelo)))
    we = wb["Encerramentos"] if "Encerramentos" in wb.sheetnames else wb.worksheets[0]
    conf = []
    lin = 2
    for L, n, mot, base, sit in aptos:
        e = desp.get(n) or {"onus": 0.0, "restit": 0.0, "detalhe": "", "nao_classificadas": set()}
        onus, restit = e["onus"], e["restit"]
        low = mot.lower()
        if "improcedente" in low:
            tipo = "AÇÃO JULGADA IMPROCEDENTE"
            # garantia/depósito em ação improcedente tende a voltar ao cliente: não é ônus por si só
            modo = "Com ônus" if onus > 0 else "Sem ônus"
        elif "acordo litisconsorte" in low:
            tipo, modo = "ACORDO LITISCONSORTE", "Ônus suportado pelo litisconsorte"
        elif "litisconsorte" in low:
            tipo, modo = "AÇÃO JULGADA PARCIALMENTE PROCEDENTE", "Ônus suportado pelo litisconsorte"
        else:
            tipo = "AÇÃO JULGADA %s" % ("PROCEDENTE" if "procedente." in low and "em parte" not in low
                                        else "PARCIALMENTE PROCEDENTE")
            modo = "Com ônus" if (onus > 0 or restit > 0) else "Sem ônus"
        obs = mot
        if e["detalhe"]:
            obs += " Despesas pagas pelo cliente registradas no ISJ: %s." % e["detalhe"]
        if restit > 0:
            obs += " " + ach.get(n, "Garantia à execução/depósito recursal de R$ %s: liberação ou devolução não verificada." % br(restit))
        we.cell(row=lin, column=1, value=L["proc"])
        we.cell(row=lin, column=2, value=data_txt)
        we.cell(row=lin, column=3, value=tipo)
        we.cell(row=lin, column=4, value=modo)
        we.cell(row=lin, column=5, value=br(onus) if (onus > 0 and restit == 0 and "litisconsorte" not in modo) else "")
        we.cell(row=lin, column=6, value=solicitante)
        we.cell(row=lin, column=7, value=advogada)
        we.cell(row=lin, column=8, value="Não se aplica")
        we.cell(row=lin, column=10, value="Não se aplica")
        we.cell(row=lin, column=12, value=obs)
        lin += 1

        p = L["proc"]
        if restit > 0:
            conf.append([p, "", "Valor do ônus suportado (deixado em branco)", "Conferir",
                         "Despesa definitiva apurada: R$ %s. Há R$ %s em garantia à execução/depósito recursal. %s"
                         % (br(onus), br(restit), ach.get(n, "Confirmar no PJe se houve liberação ao exequente (vira ônus) ou devolução ao cliente.")),
                         e["detalhe"]])
        if "litisconsorte" in modo and onus > 0:
            conf.append([p, "", "Modo de encerramento", "Conferir",
                         "Marcado como ônus do litisconsorte, mas o ISJ registra R$ %s pagos pelo cliente." % br(onus),
                         e["detalhe"]])
        if e["nao_classificadas"]:
            conf.append([p, "", "Despesas não classificadas", "Conferir",
                         "Pagas, mas fora das listas de ônus e de valores restituíveis: %s." % ", ".join(sorted(e["nao_classificadas"])),
                         e["detalhe"]])
        conf.append([p, "", "Economia / proveito econômico", "Sem base",
                     "Exige valor da causa, valor da condenação e cálculo do reclamante — não constam das fontes consultadas.", e["detalhe"]])
        dj = djen.get(n) or {}
        if dj.get("trecho"):
            conf.append([p, "", "Dispositivo da sentença (DJEN)", "Conferir",
                         "%s Publicação: %s." % (dj["trecho"], dj.get("link") or _f(dj["data"])), ""])
        if dj.get("honorarios"):
            conf.append([p, "", "Honorários sucumbenciais", "Conferir",
                         "Trecho da sentença no DJEN: %s" % dj["honorarios"], e["detalhe"]])
        else:
            conf.append([p, "", "Honorários sucumbenciais", "Sem base",
                         "Exige leitura dos autos (pedido e arbitramento em favor dos patronos do cliente)."
                         + (" Não localizado nas publicações do DJEN." if dj else ""), e["detalhe"]])
        if restit > 0 and (dj.get("alvaras") or dj.get("devolucoes")):
            conf.append([p, "", "Garantia / depósito recursal", "Conferir",
                         "DJEN menciona alvará em: %s; devolução de valores em: %s."
                         % (", ".join(_f(x) for x in dj.get("alvaras", [])) or "—",
                            ", ".join(_f(x) for x in dj.get("devolucoes", [])) or "—"), e["detalhe"]])
        conf.append([p, "", "Apenso em tramitação", "Sem base",
                     "Não verificável pelas fontes consultadas. Confirmação obrigatória antes do encerramento.", ""])
    for L, n, mot, base, sit in pend:
        e = desp.get(n)
        conf.append([L["proc"], L["cls"], "Motivo do encerramento", sit, base, e["detalhe"] if e else ""])
    for a in avisos:
        conf.append(["", "", "Leitura do relatório de despesas", "Conferir", a, ""])

    buf = io.BytesIO()
    wb.save(buf)
    return {
        "encerramento": buf.getvalue(),
        "conferencia": _xlsx_conferencia(conf),
        "unificada": _xlsx_unificada(cab + ["MOTIVO (ENCERRAMENTO)", "BASE DO MOTIVO",
                                            "SITUAÇÃO DO MOTIVO", "DESPESAS REGISTRADAS NO ISJ"], unificada),
        "contagem": cont, "aptos": len(aptos), "pendentes": len(pend), "avisos": avisos,
    }


CORES = {"Conferir": "FFF3CD", "Sem base": "F8D7DA"}


def _xlsx_conferencia(linhas: list[list]) -> bytes:
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = openpyxl.Workbook()
    c = wb.active
    c.title = "Conferência"
    c.append(["PROCESSO", "CLASSIFICAÇÃO", "CAMPO", "SITUAÇÃO", "O QUE FALTA", "DESPESAS NO ISJ"])
    for l in linhas:
        c.append(l)
    for i in range(1, 7):
        h = c.cell(row=1, column=i)
        h.fill = PatternFill("solid", fgColor="4D42B7")
        h.font = Font(bold=True, color="FFFFFF", size=10)
        h.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    for i, w in enumerate([24, 13, 28, 12, 70, 46], 1):
        c.column_dimensions[get_column_letter(i)].width = w
    for r in range(2, c.max_row + 1):
        cor = CORES.get(c.cell(row=r, column=4).value)
        for i in range(1, 7):
            c.cell(row=r, column=i).alignment = Alignment(wrap_text=True, vertical="top")
            if cor:
                c.cell(row=r, column=i).fill = PatternFill("solid", fgColor=cor)
    c.freeze_panes = "B2"
    c.auto_filter.ref = "A1:F%d" % c.max_row
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _xlsx_unificada(cab: list, linhas: list[list]) -> bytes:
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Prioridades"
    ws.append(cab)
    for l in linhas:
        ws.append(l)
    nc = len(cab)
    for c in range(1, nc + 1):
        h = ws.cell(row=1, column=c)
        h.fill = PatternFill("solid", fgColor="4D42B7" if c < 8 else ("1B5E20" if c <= nc - 4 else "B8860B"))
        h.font = Font(bold=True, color="FFFFFF", size=10)
        h.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.row_dimensions[1].height = 46
    for c in range(1, nc + 1):
        ws.column_dimensions[get_column_letter(c)].width = 16
    for c, w in {4: 24, 8: 58, 10: 36, 12: 32, nc - 3: 62, nc - 2: 40, nc: 52}.items():
        ws.column_dimensions[get_column_letter(c)].width = w
    for r in range(2, ws.max_row + 1):
        cor = CORES.get(ws.cell(row=r, column=nc - 1).value)
        for c in range(1, nc + 1):
            ws.cell(row=r, column=c).alignment = Alignment(wrap_text=True, vertical="top")
            if cor and c > nc - 4:
                ws.cell(row=r, column=c).fill = PatternFill("solid", fgColor=cor)
        for c in (7, 9):
            ws.cell(row=r, column=c).number_format = "DD/MM/YYYY"
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = "A1:%s%d" % (get_column_letter(nc), ws.max_row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
