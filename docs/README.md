# Documentação da camada de dados

- [Contrato de dados](data-contract.md): formatos, colunas e regras compartilhadas.
- [Geração de dados](data-generation.md): dados sintéticos, seed e anomalias.
- [Preparação de dados](data-preparation.md): limpeza, validação e persistência.

Na raiz do projeto, execute o fluxo completo:

```sh
.venv/bin/python scripts/generate_sales.py
PYTHONPATH=. .venv/bin/python -m src.data_prep
PYTHONPATH=. .venv/bin/pytest -v
```

O gerador cria `data/raw/sales.csv` e a preparação grava `data/processed/sales_clean.csv`.

## Etapa 2: métricas e chat

- [Contrato de métricas e ferramentas](metrics-and-tools-contract.md): interfaces compartilhadas e regras de integração.
- [Métricas](metrics.md): fórmulas, filtros e exemplos de uso.
- [Chat e ferramentas](chat-and-tools.md): ferramentas e integração com o OpenRouter.

Para o arquivo `data/processed/sales_clean.csv` atual, os valores de referência são: faturamento de R$ 3.479.881,54; 1.167 pedidos concluídos; ticket médio de R$ 2.981,90; 320 clientes únicos; taxa de cancelamento de 14,40%; e receita média de R$ 10.874,63 por cliente. As métricas de faturamento e clientes consideram pedidos concluídos; a taxa de cancelamento usa todos os pedidos.

## Etapa 3: painel e conversa

O [guia do aplicativo](app.md) descreve o painel de vendas e o chat. Na raiz do projeto, execute:

```sh
streamlit run app.py
```

Veja as capturas do [painel](prints/painel.png) e do [chat](prints/chat.png).

## Etapa 4: validação

O [guia de validação](validation.md) explica os testes de ferramentas e chat. Na raiz do projeto, execute a validação online com:

```sh
python scripts/validate_chat.py
```
