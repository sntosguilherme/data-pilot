# Chat e ferramentas de vendas

O Python calcula as métricas a partir dos dados limpos; a IA apenas explica os resultados em português e não deve inventar números. O chat usa diretamente o SDK OpenAI conectado ao OpenRouter, sem framework de agentes. As métricas consideram pedidos concluídos, exceto a taxa de cancelamento, que usa todos os pedidos do recorte. Todas aceitam filtro opcional por categoria.

| Ferramenta | Resultado |
| --- | --- |
| `get_total_revenue` | Faturamento dos pedidos concluídos em BRL |
| `get_total_orders` | Número de pedidos concluídos |
| `get_average_ticket` | Faturamento dividido pelo número de pedidos concluídos, em BRL por pedido |
| `get_unique_customers` | Número de clientes distintos com pedidos concluídos |
| `get_cancellation_rate` | Cancelados divididos por todos os pedidos, em percentual |
| `get_monthly_revenue` | Faturamento dos pedidos concluídos por mês, em BRL |
| `get_average_revenue_per_customer` | Faturamento dividido pelo número de clientes únicos, em BRL por cliente |

A média por cliente pode diferir do ticket médio quando um cliente faz vários pedidos.

Configure um arquivo `.env` no projeto:

```dotenv
OPENROUTER_API_KEY=sua_chave
OPENROUTER_MODEL=openrouter/free
```

O modelo padrão é `openrouter/free`. A aplicação envia a pergunta, o histórico e os schemas das ferramentas ao modelo. Quando ele solicita `tool_calls`, o Python valida os argumentos, executa as métricas e devolve os resultados como mensagens de ferramenta. O ciclo continua até a resposta final, limitado por `max_tool_rounds`. Cada chamada executada fica disponível em `ChatResult.tool_calls`.

A chave ausente, limites de requisição, falhas de conexão, timeout, resposta vazia e excesso de rodadas geram mensagens amigáveis em `ChatResult.error`. Modelos gratuitos podem estar indisponíveis ou não suportar ferramentas; nesses casos, tente novamente ou configure outro modelo compatível. Os testes usam cliente e métricas falsos, sem acesso à rede.
