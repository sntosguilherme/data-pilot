# Preparação dos dados de vendas

O pipeline lê o CSV bruto em UTF-8, separado por vírgulas, preservando os valores como strings. As colunas obrigatórias seguem o contrato em `docs/data-contract.md`; a ausência de uma delas gera erro.

A limpeza remove espaços nas extremidades, interpreta datas nos formatos `YYYY-MM-DD`, `DD/MM/YYYY` e `YYYY/MM/DD` e normaliza o status para minúsculas sem acentos. Apenas `concluido`, `cancelado` e `pendente` são aceitos. Quantidades devem ser inteiros positivos; preços devem ser numéricos e não negativos, aceitando ponto ou vírgula decimal e sendo arredondados a duas casas. Linhas incompletas ou inválidas são descartadas. Para cada `order_id`, mantém-se a primeira linha válida. O faturamento é calculado multiplicando quantidade pelo preço já arredondado, com resultado arredondado a duas casas; a saída é ordenada por data e identificador.

O CSV limpo usa UTF-8, ponto e vírgula (`;`) entre campos, vírgula (`,`) decimal e datas `YYYY-MM-DD`. O diretório de saída é criado automaticamente.

Execute na raiz do projeto:

```bash
python -m src.data_prep
python -m src.data_prep --input caminho/bruto.csv --output caminho/limpo.csv
```

Pela API Python:

```python
from src.data_prep import prepare_sales_file, load_clean_sales

prepare_sales_file("data/raw/sales.csv", "data/processed/sales_clean.csv")
vendas = load_clean_sales("data/processed/sales_clean.csv")
```

Os testes usam dados sintéticos e verificam formatos de data e preço, normalização, rejeição de registros inválidos, duplicatas, cálculo e ordenação, além da gravação e leitura do CSV limpo.
