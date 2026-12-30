# Contrato de dados de vendas

Este contrato é compartilhado pelo gerador de dados e pelo processo de limpeza.

## Arquivo bruto

O arquivo `data/raw/sales.csv` usa codificação UTF-8, separador `,` e cabeçalho. Suas colunas são:

| Coluna | Tipo e conteúdo |
| --- | --- |
| `order_id` | String, por exemplo `PED-0001`, com duplicados propositais. |
| `order_date` | String com formatos mistos propositais: `YYYY-MM-DD`, `DD/MM/YYYY` ou `YYYY/MM/DD`; pode conter espaços extras. |
| `customer_id` | String, por exemplo `CLI-001`. |
| `category` | String em uma das cinco categorias `Eletrônicos`, `Moda`, `Casa & Decoração`, `Esportes` ou `Livros`; pode conter espaços extras. |
| `city` | String com o nome de uma cidade brasileira. |
| `quantity` | Inteiro maior ou igual a 1. |
| `unit_price` | Valor numérico com sujeira proposital: `.` e `,` são usados como separador decimal. |
| `status` | String com variações propositais de caixa, acentos e espaços: `Concluído`, `concluido`, ` CONCLUÍDO `, `Cancelado`, `cancelado`, `CANCELADO`, `Pendente` ou `pendente`. |

## Arquivo limpo

O arquivo `data/processed/sales_clean.csv` usa UTF-8, separador `;` e vírgula como separador decimal. As colunas aparecem nesta ordem exata:

| Coluna | Tipo e conteúdo |
| --- | --- |
| `order_id` | String. |
| `order_date` | Data em `YYYY-MM-DD` no CSV e `datetime64[ns]` ao carregar. |
| `customer_id` | String. |
| `category` | String. |
| `city` | String. |
| `quantity` | `int64`. |
| `unit_price` | `float64`, arredondado a duas casas decimais. |
| `status` | String ASCII minúscula canônica: `concluido`, `cancelado` ou `pendente`. |
| `revenue` | `float64`, calculado como `round(quantity * unit_price, 2)`. |

## Regras de limpeza

1. Remover espaços no início e no fim das strings, inclusive de `order_id`.
2. Interpretar os formatos mistos de `order_date` informados acima.
3. Normalizar `status` com remoção de espaços nas extremidades, conversão para minúsculas e remoção de acentos; validar o resultado contra `{concluido, cancelado, pendente}`.
4. Converter `unit_price` substituindo `,` por `.`, convertendo para float e arredondando a duas casas decimais.
5. Remover duplicados por `order_id` normalizado, mantendo a primeira ocorrência.
6. Calcular `revenue` como `round(quantity * unit_price, 2)`.
7. Ordenar de forma determinística por `(order_date, order_id)`.

## Leitura e escrita com pandas

Salvar e carregar o arquivo limpo usando o mesmo separador e marcador decimal:

```python
df.to_csv("data/processed/sales_clean.csv", sep=";", decimal=",", index=False)
df = pd.read_csv("data/processed/sales_clean.csv", sep=";", decimal=",", parse_dates=["order_date"])
```
