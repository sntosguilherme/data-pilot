# Validação de paridade do chat

O validador compara os resultados das ferramentas do chat com as funções de `src.metrics`, usadas como referência para os indicadores do painel. Ele lê `data/processed/sales_clean.csv` e cobre as sete ferramentas, inclusive receita média por cliente e uma pergunta filtrada por Eletrônicos. Execute os comandos na raiz do projeto, após preparar os dados.

```bash
PYTHONPATH=. .venv/bin/python scripts/validate_chat.py --offline
```

No modo offline, um cliente simulado solicita a ferramenta e a categoria esperadas. Cada caso executa a ferramenta diretamente e o ciclo completo de `answer_question` duas vezes, comparando resultados e determinismo com a métrica direta. Esse modo não testa a escolha de ferramentas por um modelo real e não acessa a rede.

Para verificar a escolha do modelo ao vivo, configure `OPENROUTER_API_KEY` no ambiente ou em `.env`; opcionalmente configure `OPENROUTER_MODEL`. Então execute:

```bash
PYTHONPATH=. .venv/bin/python scripts/validate_chat.py --retries 2 --json relatorios/validacao-chat.json
PYTHONPATH=. .venv/bin/python scripts/validate_chat.py --model openrouter/free
```

O modo online compara a ferramenta escolhida, o argumento de categoria e o valor retornado com a métrica direta. Em falhas transitórias, tenta novamente até o número de tentativas adicionais informado em `--retries`, com breve espera. O relatório JSON opcional inclui diagnóstico e chamadas, sem incluir a chave de API.

| Status | Significado |
| --- | --- |
| `OK` | Ferramenta esperada, categoria e resultado conferem |
| `PARCIAL` | Ferramenta esperada foi chamada, mas categoria ou resultado divergiram |
| `FALHOU` | Ferramenta esperada não foi chamada ou houve divergência no teste offline |
| `ERRO_PROVEDOR` | O chat retornou um erro, por exemplo indisponibilidade ou limite do provedor |

O código de saída é 0 quando todos os casos estão `OK`, 1 quando algum caso diverge ou falha e 2 quando falta a chave online ou não é possível ler os dados. A disponibilidade e o suporte a ferramentas variam entre modelos gratuitos. Em caso de escolha incorreta, examine as perguntas e chamadas no JSON, ajuste as descrições e sinônimos de negócio em `src/tools.py`, rode os testes offline e repita a validação online. Não confunda ticket médio por pedido com receita média por cliente.
