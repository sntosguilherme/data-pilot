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
