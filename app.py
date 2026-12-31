"""Painel de vendas e conversa sobre os dados."""

import streamlit as st

from src import chat, metrics
from src.dashboard import (ALL_CATEGORIES_LABEL, build_monthly_revenue_figure,
                           build_category_revenue_figure, build_top_cities_figure, build_status_breakdown_figure,
                           compute_dashboard_kpis, ensure_clean_dataset, format_brl)


SUGGESTIONS = (
    "Qual é o faturamento total?",
    "Qual é a receita média por cliente?",
    "Qual é o faturamento de Eletrônicos?",
    "Qual é a taxa de cancelamento?",
)


def main():
    st.set_page_config(page_title="Data Pilot", layout="wide")
    api_key, model = chat.load_openrouter_config()
    # mostra a configuração sem expor a chave
    with st.sidebar:
        st.title("Data Pilot")
        menu = st.radio("Menu", ("Painel de Vendas", "Conversa com os Dados"))
        if menu == "Conversa com os Dados" and st.button("Limpar conversa"):
            st.session_state.messages = []
        st.caption(f"Modelo ativo: {model}")
        st.caption("Chave OpenRouter configurada" if api_key and api_key.strip() else "Chave OpenRouter não configurada")

    try:
        df = ensure_clean_dataset()
    except (FileNotFoundError, ValueError, OSError) as exc:
        st.error(f"Não foi possível carregar os dados: {exc}")
        return

    # atualiza os indicadores e gráficos conforme a categoria selecionada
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
        left, right = st.columns(2)
        with left:
            st.plotly_chart(build_category_revenue_figure(metrics.revenue_by_category(df), category), width="stretch")
        with right:
            st.plotly_chart(build_top_cities_figure(metrics.top_cities_by_revenue(df, category), category), width="stretch")
        left, right = st.columns(2)
        with left:
            st.plotly_chart(build_status_breakdown_figure(metrics.order_status_breakdown(df, category), category), width="stretch")
        with right:
            with st.expander("Ver tabela de receita mensal"):
                st.dataframe([{"Mês": row["month"], "Receita": format_brl(row["revenue"])} for row in series], width="stretch", hide_index=True)
        return

    st.title("Conversa com os Dados")
    if not api_key or not api_key.strip():
        st.info("Configure OPENROUTER_API_KEY no arquivo .env para conversar com os dados.")
    if "messages" not in st.session_state:
        st.session_state.messages = []
    selected_question = None
    suggestions = st.empty()
    if not st.session_state.messages:
        with suggestions.container():
            columns = st.columns(2)
            for index, question in enumerate(SUGGESTIONS):
                if columns[index % 2].button(question, key=f"suggestion_{index}"):
                    selected_question = question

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
        suggestions.empty()
        history = [{"role": message["role"], "content": message["content"]} for message in st.session_state.messages]
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Consultando dados e gerando resposta..."):
                result = chat.answer_question(question, df, history=history)
            st.session_state.messages.append({"role": "assistant", "content": result.answer, "tool_calls": result.tool_calls})
            st.markdown(result.answer)
            if result.tool_calls:
                with st.expander("Ferramentas consultadas"):
                    for call in result.tool_calls:
                        st.write(f"Ferramenta: {call['name']}")
                        st.json({"argumentos": call["arguments"], "resultado": call["result"]})


if __name__ == "__main__":
    main()
