import datetime as dt

import pandas as pd
import streamlit as st

from services import consulta_processual as cp


def renderizar() -> None:
    st.subheader("Consulta Processual Automatizada")

    st.write(
        """
        Consulta de uma só vez todos os processos da planilha de prioridades
        do ISJ, em todos os TRTs e no TST, pela API Pública do DataJud (CNJ),
        sem login em cada tribunal. Opcionalmente, busca as publicações do
        DJEN em nome da OAB informada.
        """
    )
    st.caption(
        "O DataJud é alimentado pelos tribunais com atraso variável e não traz o "
        "teor das decisões. Antes de arquivar ou encerrar, confirme nos autos."
    )

    st.divider()

    arquivos = st.file_uploader(
        "1. Planilha(s) de prioridades exportada(s) do ISJ",
        type=["xlsx"],
        accept_multiple_files=True,
        key="cp_prioridades",
    )

    with st.expander("2. Publicações no DJEN (opcional)"):
        usar_djen = st.checkbox("Buscar publicações em nome da OAB", key="cp_djen")
        col1, col2, col3 = st.columns(3)
        oab = col1.text_input("Número da OAB", key="cp_oab")
        uf = col2.text_input("UF da OAB", max_chars=2, key="cp_uf")
        dias = col3.number_input("Últimos N dias", min_value=1, max_value=60, value=7, key="cp_dias")

    if not arquivos:
        st.info("Envie ao menos uma planilha para habilitar a consulta.")
        return

    linhas = cp.ler_prioridades(arquivos)
    st.write("Processos lidos: **%d**" % len(linhas))

    if not st.button("Consultar", type="primary"):
        return

    barra = st.progress(0.0, text="Consultando DataJud…")

    def progresso(k, total, rotulo):
        barra.progress(k / max(total, 1), text="Lote %d de %d — %s" % (k, total, rotulo))

    registros, erros = cp.consultar_datajud([l["dig"] for l in linhas], progresso)
    barra.empty()

    djen = None
    if usar_djen and oab and uf:
        hoje = dt.date.today()
        try:
            djen = cp.tabela_djen(cp.consultar_djen(oab, uf, hoje - dt.timedelta(days=int(dias)), hoje))
        except Exception as e:  # noqa: BLE001 — o erro é mostrado ao usuário
            st.warning("DJEN não respondeu: %s" % e)

    saida = cp.montar_resultado(linhas, registros)

    if erros:
        st.error("Alguns lotes falharam e precisam ser repetidos:\n\n" + "\n".join("- " + e for e in erros))

    cols = st.columns(4)
    cont = cp.resumo(saida)
    for c, rotulo in zip(cols, ["Lançar andamento", "Arquivar", "Verificar",
                                "Sem alteração na movimentação processual"]):
        c.metric(rotulo if len(rotulo) < 20 else "Sem alteração", cont.get(rotulo, 0))

    st.dataframe(pd.DataFrame(saida, columns=cp.CABECALHO), use_container_width=True, hide_index=True)
    if djen:
        st.write("Publicações no DJEN: **%d**" % len(djen))
        st.dataframe(pd.DataFrame(djen), use_container_width=True, hide_index=True)

    st.download_button(
        "Baixar planilha",
        data=cp.gerar_excel(saida, erros, djen),
        file_name="consulta_processual_%s.xlsx" % dt.date.today().strftime("%Y%m%d"),
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
