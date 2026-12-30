# Geração dos dados de vendas

O script `scripts/generate_sales.py` gera `data/raw/sales.csv` conforme o [contrato de dados](data-contract.md). Usa apenas a biblioteca padrão do Python e uma seed padrão fixa, `42`, para produzir o mesmo arquivo em execuções com os mesmos parâmetros.

Na raiz do repositório, regenere o arquivo com:

```sh
.venv/bin/python scripts/generate_sales.py
```

É possível escolher outra seed e outro destino:

```sh
.venv/bin/python scripts/generate_sales.py --seed 123 --output data/raw/outro.csv
```

O arquivo contém 1.500 pedidos únicos distribuídos pelos 12 meses de 2025, mais 50 linhas duplicadas, 320 clientes, cinco categorias, dez cidades brasileiras, quantidades positivas e preços apropriados a cada categoria. Os status são sorteados com pesos de 78% para concluído, 14% para cancelado e 8% para pendente; as proporções observadas variam com a seed.

As anomalias são intencionais: datas nos três formatos do contrato e algumas com espaços nas extremidades; status com variações de caixa, acentos e espaços; preços com ponto ou vírgula decimal; categorias com espaços extras; e pedidos com `order_id` repetido. O arquivo é UTF-8, separado por vírgulas, e o escritor CSV coloca campos com vírgulas entre aspas quando necessário.
