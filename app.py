"""Painel de vendas e conversa sobre os dados."""

import streamlit as st

from src import chat, metrics
from src.dashboard import (ALL_CATEGORIES_LABEL, build_monthly_revenue_figure,
                           compute_dashboard_kpis, ensure_clean_dataset, format_brl)


SUGGESTIONS = (
    "Qual é o faturamento total?",
    "Qual é a receita média por cliente?",
    "Qual é o faturamento de Eletrônicos?",
    "Qual é a taxa de cancelamento?",
)


def main():
    st.set_page_config(page_title="Data Pilot — Painel & Chat de Vendas", page_icon="📊", layout="wide")
    api_key, model = chat.load_openrouter_config()
    # mostra a configuração sem expor a chave
    with st.sidebar:
        st.title("📊 Data Pilot")
        st.caption("O Python calcula, a IA só explica.")
        menu = st.radio("Menu", ("Painel de Vendas", "Conversa com os Dados"))
        st.caption(f"Modelo ativo: {model}")
        st.caption("Chave OpenRouter configurada" if api_key and api_key.strip() else "Chave OpenRouter não configurada")

    try:
        df = ensure_clean_dataset()
    except (FileNotFoundError, ValueError, OSError) as exc:
        st.error(f"Não foi possível carregar os dados: {exc}")
        return

    # atualiza os indicadores e a série conforme a categoria selecionada
    if menu == "Painel de Vendas":
        st.title("Painel de Vendas")
        selection = st.selectbox("Categoria", [ALL_CATEGORIES_LABEL, *metrics.list_categories(df)])
        category = None if selection == ALL_CATEGORIES_LABEL else selection
        kpis = list(compute_dashboard_kpis(df, category).values())
        for offset in range(0, len(kpis), 3):
            columns = st.columns(3)
            for column, kpi in zip(columns, kpis[offset:offset + 3]):
                column.metric(kpi["label"], kpi["formatted"], help=kpi["help"])
        series = metrics.monthly_revenue(df, category)
        st.plotly_chart(build_monthly_revenue_figure(series, category), width="stretch")
        with st.expander("Ver tabela de receita mensal"):
            st.dataframe([{"Mês": row["month"], "Receita": format_brl(row["revenue"])} for row in series], width="stretch", hide_index=True)
        return

    st.title("Conversa com os Dados")
    if not api_key or not api_key.strip():
        st.info("Configure OPENROUTER_API_KEY no arquivo .env para conversar com os dados.")
    if "messages" not in st.session_state:
        st.session_state.messages = []
    columns = st.columns(2)
    selected_question = None
    for index, question in enumerate(SUGGESTIONS):
        if columns[index % 2].button(question, key=f"suggestion_{index}"):
            selected_question = question
    if st.button("Limpar conversa"):
        st.session_state.messages = []

    # recupera o histórico e os resultados das ferramentas consultadas
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("tool_calls"):
                with st.expander("Ferramentas consultadas"):
                    for call in message["tool_calls"]:
                        st.write(f"Ferramenta: {call['name']}")
                        st.json({"argumentos": call["arguments"], "resultado": call["result"]})
    question = st.chat_input("Pergunte sobre as vendas") or selected_question
    # envia a pergunta com o histórico anterior e registra a resposta
    if question:
        history = [{"role": message["role"], "content": message["content"]} for message in st.session_state.messages]
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        result = chat.answer_question(question, df, history=history)
        st.session_state.messages.append({"role": "assistant", "content": result.answer, "tool_calls": result.tool_calls})
        with st.chat_message("assistant"):
            st.markdown(result.answer)
            if result.tool_calls:
                with st.expander("Ferramentas consultadas"):
                    for call in result.tool_calls:
                        st.write(f"Ferramenta: {call['name']}")
                        st.json({"argumentos": call["arguments"], "resultado": call["result"]})


if __name__ == "__main__":
    main()
