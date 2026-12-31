# Métricas de vendas

`src.metrics` recebe o DataFrame de `load_clean_sales()` e não altera a entrada. As colunas `order_date`, `customer_id`, `category`, `status` e `revenue` são obrigatórias, inclusive em DataFrames vazios; a ausência de alguma delas gera `ValueError`.

As métricas usam pedidos com status `concluido`, exceto `cancellation_rate`, que considera todos os pedidos no recorte. Resultados monetários e percentuais são arredondados a duas casas.

| Função | Regra |
| --- | --- |
| `total_revenue` | Soma de `revenue` dos pedidos concluídos |
| `total_orders` | Número de pedidos concluídos |
| `average_ticket` | Receita total dividida pelo número de pedidos concluídos |
| `unique_customers` | Clientes distintos com pedidos concluídos |
| `cancellation_rate` | Pedidos cancelados divididos pelo total de pedidos do recorte, multiplicado por 100 |
| `monthly_revenue` | Soma da receita por mês com pedidos concluídos, em ordem cronológica, com `month` no formato `YYYY-MM` e `revenue` numérico |
| `average_revenue_per_customer` | Receita total dividida pelo número de clientes distintos com pedidos concluídos; esta melhoria considera clientes recorrentes uma única vez |

Com recorte vazio ou denominador zero, funções numéricas retornam zero e a série mensal retorna `[]`. Meses sem pedidos concluídos não aparecem na série. `monthly_revenue` aceita datas como datetime ou strings interpretáveis pelo pandas.

Todas as métricas aceitam `category=None`: `None`, string vazia ou só com espaços não restringem os pedidos. Uma categoria informada é comparada ignorando espaços nas extremidades, caixa e acentos; uma categoria inexistente resulta em recorte vazio. `list_categories(df)` lista os rótulos presentes não vazios em ordem alfabética; `resolve_category(df, category)` retorna o primeiro rótulo correspondente nessa ordem ou `None`; `filter_by_category(df, category)` retorna o recorte, incluindo todas as variantes que normalizem para o mesmo nome.

```python
from src.data_prep import load_clean_sales
from src.metrics import average_revenue_per_customer, cancellation_rate, monthly_revenue

vendas = load_clean_sales("data/processed/sales_clean.csv")
receita_por_cliente = average_revenue_per_customer(vendas, "  eletronicos ")
cancelamento_percentual = cancellation_rate(vendas)
serie_mensal = monthly_revenue(vendas, "Moda")
```

## Séries para gráficos

`revenue_by_category(df)` compara a receita concluída e a participação de cada categoria. `top_cities_by_revenue(df, category=None, limit=5)` ordena cidades pela receita concluída e inclui o número de pedidos; empates seguem a ordem alfabética e o limite deve ser positivo. `order_status_breakdown(df, category=None)` apresenta contagens e percentuais dos status de todos os pedidos do recorte. Séries sem dados retornam lista vazia.
