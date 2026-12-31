from pathlib import Path

from streamlit.testing.v1 import AppTest

from src import chat, metrics
from src.data_prep import load_clean_sales
from src.dashboard import format_brl


ROOT = Path(__file__).resolve().parents[2]


def test_dashboard_and_category_filter(monkeypatch):
    monkeypatch.setattr(chat, "load_openrouter_config", lambda: ("", "modelo-teste"))
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    assert not app.exception
    assert len(app.metric) == 6
    assert app.metric[0].value == "R$ 3.479.881,54"
    assert app.metric[5].value == "R$ 10.874,63"
    assert len(app.get("plotly_chart")) == 1
    # confirma que o filtro atualiza os indicadores renderizados
    app.selectbox[0].select("Eletrônicos").run()
    assert not app.exception
    df = load_clean_sales(ROOT / "data/processed/sales_clean.csv")
    assert app.metric[0].value == format_brl(metrics.total_revenue(df, "Eletrônicos"))


def test_chat_navigation_and_question(monkeypatch):
    monkeypatch.setattr(chat, "load_openrouter_config", lambda: ("", "modelo-teste"))
    received = []

    def fake_answer(question, df, **kwargs):
        received.append((question, len(df), kwargs))
        return chat.ChatResult(answer="Resposta de teste", tool_calls=[{
            "name": "get_total_revenue", "arguments": "{}", "result": {"value": 42}
        }], model="modelo-teste")

    # simula o provedor para validar conversa e histórico sem chamada externa
    monkeypatch.setattr(chat, "answer_question", fake_answer)
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    app.radio[0].set_value("Conversa com os Dados").run()
    assert not app.exception
    assert len(app.info) == 1
    app.chat_input[0].set_value("Qual a receita?").run()
    assert not app.exception
    assert received[0][0:2] == ("Qual a receita?", 1500)
    assert received[0][2]["history"] == []
    assert len(app.chat_message) == 2
    assert any(expander.label == "Ferramentas consultadas" for expander in app.expander)
    next(button for button in app.button if button.label == "Limpar conversa").click().run()
    assert not app.exception
    assert len(app.chat_message) == 0
