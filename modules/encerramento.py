import datetime as dt

import streamlit as st

from services import encerramento as en

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def renderizar() -> None:
    st.subheader("Encerramento Suzano")

    st.write(
        """
        Apura o motivo do encerramento dos processos marcados como **Arquivar**
        na Consulta Processual e preenche a planilha de encerramento no modelo
        oficial, com a planilha de conferência dos pontos pendentes.
        """
    )
    st.caption(
        "Só entram na planilha de encerramento os processos com motivo confirmado. "
        "Valores com garantia ou depósito recursal ficam em branco até a conferência dos alvarás."
    )

    st.divider()

    c1, c2 = st.columns(2)
    consulta = c1.file_uploader("1. Planilha gerada pela Consulta Processual", type=["xlsx"], key="en_consulta")
    modelo = c2.file_uploader("2. Modelo oficial de encerramento", type=["xlsx"], key="en_modelo")
    c3, c4 = st.columns(2)
    despesas = c3.file_uploader("3. ISJ — Despesas (Analítico Escritório)", type=["xls", "html", "htm"], key="en_desp")
    andamentos = c4.file_uploader("4. ISJ — Registro de Atualização de Andamentos", type=["xls", "html", "htm"], key="en_and")

    with st.expander("Opcionais"):
        o1, o2 = st.columns(2)
        motivos = o1.file_uploader("Motivos apurados no PJe (aba Motivos)", type=["xlsx"], key="en_mot")
        achados = o2.file_uploader("Achados por processo (A: processo, B: observação)", type=["xlsx"], key="en_ach")
        p1, p2, p3 = st.columns(3)
        data = p1.date_input("Data do encerramento", value=dt.date.today(), format="DD/MM/YYYY", key="en_data")
        solicitante = p2.text_input("Solicitante", value="Controller Suzi", key="en_sol")
        advogada = p3.text_input("Advogada responsável", value="Stéphany Ulhôa Moratti", key="en_adv")

    if not all([consulta, modelo, despesas, andamentos]):
        st.info("Envie os quatro arquivos obrigatórios para habilitar o processamento.")
        return

    if not st.button("Processar", type="primary"):
        return

    try:
        r = en.processar(consulta, despesas, andamentos, modelo, motivos, achados,
                         data, solicitante, advogada)
    except (KeyError, ValueError) as e:
        st.error("Não foi possível ler os arquivos: %s" % e)
        return

    m1, m2, m3 = st.columns(3)
    m1.metric("Na planilha de encerramento", r["aptos"])
    m2.metric("Motivo a conferir", r["contagem"].get("Conferir", 0))
    m3.metric("Sem base", r["contagem"].get("Sem base", 0))
    if r["avisos"]:
        st.warning("Valores ilegíveis no relatório de despesas (não somados):\n\n"
                   + "\n".join("- " + a for a in r["avisos"]))

    hoje = dt.date.today().strftime("%Y%m%d")
    d1, d2, d3 = st.columns(3)
    d1.download_button("Planilha de encerramento", r["encerramento"],
                       "Planilha_Encerramento_%s.xlsx" % hoje, XLSX)
    d2.download_button("Conferência", r["conferencia"], "Encerramento_CONFERENCIA_%s.xlsx" % hoje, XLSX)
    d3.download_button("Prioridades com motivo", r["unificada"], "prioridades_UNIFICADA_%s.xlsx" % hoje, XLSX)
