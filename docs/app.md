# Painel e chat de vendas

Na raiz do projeto, inicie a interface com:

```sh
.venv/bin/streamlit run app.py
```

`src/dashboard.py` carrega os dados limpos, gera o CSV processado a partir do bruto quando necessário e prepara os indicadores, a formatação brasileira e o gráfico Plotly. `app.py` reúne a interface e exibe o modelo OpenRouter e o estado de configuração da chave sem mostrar seu valor. Para usar o chat, configure `OPENROUTER_API_KEY` no ambiente ou no arquivo `.env`; `OPENROUTER_MODEL` é opcional.

Em **Painel de Vendas**, selecione uma categoria ou todas elas para ver seis indicadores, incluindo receita média por cliente, e a evolução mensal de receita; a tabela mensal pode ser aberta abaixo do gráfico. Receitas e clientes consideram pedidos concluídos, enquanto a taxa de cancelamento usa todos os pedidos do recorte.

Em **Conversa com os Dados**, escreva uma pergunta ou selecione uma sugestão. O histórico permanece durante a sessão, pode ser limpo e mostra as ferramentas consultadas com seus argumentos e resultados. O painel e o chat usam o mesmo conjunto de dados e as mesmas funções de `src.metrics`: o Python calcula os valores e a IA os explica.
