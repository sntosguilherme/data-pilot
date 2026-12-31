# Data Pilot

Projeto final da trilha de Python para Dados e IA do Santander.

Aplicação para explorar dados sintéticos de vendas em um painel interativo e fazer perguntas sobre os indicadores em um chat. As métricas são calculadas em Python; o chat usa o OpenRouter para explicar os resultados.

## Capturas de tela

**Painel de vendas**

![Painel de vendas com indicadores e receita mensal](docs/prints/painel.png)

**Gráficos de vendas**

![Gráficos de receita por categoria, cidades e situação dos pedidos](docs/prints/painel-graficos.png)

**Conversa com os dados**

![Chat respondendo a uma pergunta sobre o faturamento total](docs/prints/chat.png)

## Como executar

Na raiz do projeto, crie o ambiente virtual e instale as dependências:

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Para usar o chat, copie `.env.example` para `.env` e configure `OPENROUTER_API_KEY`. O modelo é opcional e pode ser definido em `OPENROUTER_MODEL`.

```sh
cp .env.example .env
streamlit run app.py
```

O painel pode ser usado sem chave de API. Para executar os testes:

```sh
PYTHONPATH=. python -m pytest -q
```

## Documentação

- [Visão geral da documentação e fluxo de dados](docs/README.md)
- [Aplicativo, painel e chat](docs/app.md)
- [Contrato de dados](docs/data-contract.md), [geração](docs/data-generation.md) e [preparação](docs/data-preparation.md)
- [Métricas](docs/metrics.md), [chat e ferramentas](docs/chat-and-tools.md) e [contrato de integração](docs/metrics-and-tools-contract.md)
- [Validação do chat](docs/validation.md)
