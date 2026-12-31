# Contrato de métricas, ferramentas e chat — Etapa 2

Este documento define as interfaces compartilhadas para implementação paralela. A entrada é o DataFrame retornado por `load_clean_sales()`, conforme o [contrato de dados](data-contract.md): `order_id`, `order_date`, `customer_id`, `category`, `city`, `quantity`, `unit_price`, `status` e `revenue`. Cada linha representa um pedido deduplicado; os status canônicos são `concluido`, `cancelado` e `pendente`.

## `src/metrics.py`

Todas as funções recebem `df: pd.DataFrame` no formato limpo, são puras e não modificam o DataFrame de entrada. Todas validam a presença das colunas `order_date`, `customer_id`, `category`, `status` e `revenue`, inclusive para entradas vazias, e levantam `ValueError` com mensagem clara que identifique as colunas ausentes.

### Categorias

- `list_categories(df: pd.DataFrame) -> list[str]`: retorna os rótulos únicos não vazios presentes em `category`, em ordem alfabética crescente; para dados vazios, retorna `[]`.
- `resolve_category(df: pd.DataFrame, category: str | None) -> str | None`: retorna `None` para `None`, string vazia ou só com espaços e também para categoria inexistente. Para uma correspondência, retorna o rótulo canônico exatamente como presente no DataFrame, por exemplo `Eletrônicos`.
- `filter_by_category(df: pd.DataFrame, category: str | None = None) -> pd.DataFrame`: para `None` ou string vazia após `strip`, retorna todas as linhas; para categoria informada, retorna as linhas correspondentes ou um recorte vazio se não houver correspondência.

A comparação entre a entrada e cada rótulo de `df["category"]` remove espaços nas extremidades, converte para minúsculas e remove acentos com normalização Unicode NFKD e remoção de marcas combinantes. Por exemplo, `  ELETRONICOS  ` corresponde a `Eletrônicos`. Caso múltiplos rótulos distintos tenham a mesma forma normalizada, `resolve_category` escolhe o primeiro em `list_categories` e o filtro inclui todas as linhas com essa forma normalizada. A limpeza de dados fornece os rótulos canônicos do contrato.

### Métricas

Todas as funções abaixo aceitam `df: pd.DataFrame` e `category: str | None = None`; aplicam primeiro o filtro descrito acima. Usam apenas pedidos com `status == "concluido"`, exceto `cancellation_rate`, que considera todos os pedidos do recorte. Valores monetários e percentuais são arredondados a duas casas com `round(..., 2)`.

| Assinatura | Resultado |
| --- | --- |
| `total_revenue(df, category=None) -> float` | Soma de `revenue` dos concluídos; `0.0` se vazio. |
| `total_orders(df, category=None) -> int` | Número de pedidos concluídos; `0` se vazio. |
| `average_ticket(df, category=None) -> float` | `total_revenue / total_orders`; `0.0` se não houver pedidos concluídos. |
| `unique_customers(df, category=None) -> int` | Número de valores únicos de `customer_id` em pedidos concluídos; `0` se vazio. |
| `cancellation_rate(df, category=None) -> float` | `(número de cancelados / total de pedidos do recorte) * 100`, em percentual de 0 a 100; `0.0` se o recorte estiver vazio. |
| `monthly_revenue(df, category=None) -> list[dict[str, object]]` | Lista de `{"month": "YYYY-MM", "revenue": float}`, ordenada por mês crescente, somando o faturamento dos concluídos em cada mês presente; `[]` se não houver concluídos. Não cria meses sem pedidos concluídos. |
| `average_revenue_per_customer(df, category=None) -> float` | `total_revenue / unique_customers` para concluídos; `0.0` se não houver clientes únicos. |

### Séries adicionais para o painel e o chat

- `revenue_by_category(df)` soma a receita concluída por categoria e retorna `category`, `revenue` e `share_pct`, ordenados por receita decrescente; não recebe filtro de categoria, pois apresenta a comparação completa
- `top_cities_by_revenue(df, category=None, limit=5)` retorna `city`, `revenue` e `orders` concluídos, por receita decrescente e cidade crescente em empates; `limit` deve ser inteiro positivo e a coluna `city` é obrigatória
- `order_status_breakdown(df, category=None)` considera todos os pedidos do recorte e retorna `status`, `orders` e `share_pct` na ordem concluído, cancelado e pendente, apenas para status presentes

As três séries retornam `[]` quando não há linhas elegíveis. Receitas e percentuais usam duas casas; se a receita total for zero, a participação por categoria é zero.

## `src/tools.py`

Não usar framework de agentes. `TOOLS: list[dict[str, object]]` contém definições no formato OpenAI tools: cada item tem `type: "function"` e `function` com `name`, `description` e `parameters`. Os schemas são objetos com `required: []` e `additionalProperties: false`. As métricas por recorte aceitam `category` opcional de tipo `string`; `get_top_cities` também aceita `limit` inteiro opcional, mínimo 1 e padrão 5. `get_revenue_by_category` não aceita parâmetros, pois sempre compara todas as categorias.

| Nome da ferramenta | Função de `src.metrics` | `unit` | Campo do resultado |
| --- | --- | --- | --- |
| `get_total_revenue` | `total_revenue` | `BRL` | `value` |
| `get_total_orders` | `total_orders` | `pedidos` | `value` |
| `get_average_ticket` | `average_ticket` | `BRL` | `value` |
| `get_unique_customers` | `unique_customers` | `clientes` | `value` |
| `get_cancellation_rate` | `cancellation_rate` | `%` | `value` |
| `get_monthly_revenue` | `monthly_revenue` | `BRL` | `series` |
| `get_average_revenue_per_customer` | `average_revenue_per_customer` | `BRL/cliente` | `value` |
| `get_revenue_by_category` | `revenue_by_category` | `BRL` | `series` |
| `get_top_cities` | `top_cities_by_revenue` | `BRL` | `series` |

### Execução

```python
def execute_tool(
    name: str,
    arguments: dict[str, object] | str | None,
    df: pd.DataFrame,
    *,
    metric_registry: dict[str, Callable] | None = None,
) -> dict[str, object]: ...
```

`metric_registry` permite injetar funções em testes isolados: aceita como chaves os nomes das funções na coluna `Função de src.metrics` da tabela e também `"resolve_category"` e `"list_categories"`. As métricas por recorte aceitam `(df, category=...)`; `revenue_by_category` recebe apenas `df`, e `top_cities_by_revenue` também aceita `limit`. Os helpers seguem as assinaturas da seção de categorias. Para cada função ou helper necessário à execução, usa-se a implementação injetada quando a chave estiver presente; somente as funções ou helpers ausentes no registro são resolvidos por importação tardia de `src.metrics`. Se `metric_registry` for `None`, todas as funções e helpers necessários são obtidos por importação tardia. Com todas as dependências necessárias injetadas, não se importa `src.metrics`, permitindo testes em worktree onde esse módulo ainda não exista.

A execução segue estas regras:

1. Se `name` não estiver na tabela, retorna `{"error": ...}` com mensagem em português que lista os nomes válidos, sem executar métrica.
2. `arguments=None` equivale a `{}`. Para string, interpretar JSON com segurança; JSON inválido retorna `{"error": ...}`. Um valor decodificado que não seja objeto, propriedades extras, `limit` inválido ou `category` presente que não seja string também retornam `{"error": ...}` em português, sem executar métrica.
3. Uma categoria ausente, vazia ou só com espaços equivale a `None`. Para categoria não vazia, usar `resolve_category`; se não houver correspondência, retornar `{"error": ..., "available_categories": [...]}`, com a lista obtida por `list_categories`, sem executar métrica.
4. Executar a função mapeada conforme sua assinatura: `revenue_by_category` recebe apenas o DataFrame; `top_cities_by_revenue` recebe o DataFrame, a categoria canônica ou `None` e o limite; as demais recebem o DataFrame e a categoria canônica ou `None`. Retornar um objeto serializável em JSON com `tool` igual a `name`, `category` canônica ou `None`, `unit` conforme a tabela e o campo `value` ou `series` correspondente. Exemplo: `{"tool": "get_total_orders", "category": "Eletrônicos", "unit": "pedidos", "value": 12}`.

## `src/chat.py`

Usar o SDK OpenAI apontado para o OpenRouter, sem framework de agentes. Expor:

```python
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_MODEL = "openrouter/free"

@dataclass
class ChatResult:
    answer: str
    tool_calls: list[dict[str, object]]
    model: str
    error: str | None = None

def load_openrouter_config() -> tuple[str, str]: ...
def create_openrouter_client(
    api_key: str | None = None,
    base_url: str = OPENROUTER_BASE_URL,
) -> OpenAI: ...
def answer_question(
    question: str,
    df: pd.DataFrame,
    *,
    history: list[dict[str, str]] | None = None,
    client: object | None = None,
    model: str | None = None,
    max_tool_rounds: int = 4,
    metric_registry: dict[str, Callable] | None = None,
) -> ChatResult: ...
```

`load_openrouter_config()` chama `load_dotenv()` e devolve `(OPENROUTER_API_KEY, OPENROUTER_MODEL)`; a chave ausente é representada por string vazia e o modelo ausente ou vazio usa `DEFAULT_OPENROUTER_MODEL`. `create_openrouter_client()` usa a chave explícita quando fornecida; caso contrário, carrega a configuração. Valida que a chave não está vazia após remover espaços e levanta `ValueError` claro em português quando faltar. O cliente usa a `base_url` fornecida.

`answer_question()` resolve o modelo pelo argumento explícito ou pela configuração, usa o cliente injetado quando fornecido e, caso contrário, cria o cliente configurado. Envia ao modelo `SYSTEM_PROMPT` em português, o histórico opcional na ordem recebida e a pergunta atual, junto com `TOOLS` e `tool_choice="auto"`. O prompt deve afirmar explicitamente que Python calcula, a IA apenas explica, nunca deve inventar números e deve sempre usar ferramentas.

Enquanto a resposta do modelo contiver `tool_calls`, processa até `max_tool_rounds` rodadas de chamadas: preserva a mensagem do assistente com as chamadas, executa cada uma por `execute_tool` com `df` e `metric_registry`, registra em `ChatResult.tool_calls` um objeto `{"name": ..., "arguments": ..., "result": ...}` por chamada, na ordem de execução, e anexa uma mensagem `role="tool"` com o identificador da chamada e o resultado serializado como JSON. `arguments` no registro preserva os argumentos recebidos do modelo. Em seguida, chama novamente o modelo para obter a resposta final em português. Uma rodada pode conter várias chamadas; após a última rodada permitida, a resposta seguinte pode ser final, mas novas chamadas excedem o limite e não são executadas.

A resposta final não vazia preenche `answer` e deixa `error=None`; `model` identifica o modelo selecionado. Chave ausente, limite de requisições, timeout, erro da API do OpenRouter, excesso de rodadas ou resposta final vazia retornam `ChatResult` com mensagem amigável em português em `answer`, descrição do erro em `error`, modelo selecionado e registros de ferramentas já executadas, sem propagar esses erros para quebrar o aplicativo. Não expor a chave nas mensagens de erro.

## Convenções da Etapa 2

- Todos os comentários `#` são em português, começam com letra minúscula e não terminam com ponto final.
- Os commits são atômicos e escritos em português.
