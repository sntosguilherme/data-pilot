#!/usr/bin/env python3
"""Valida a escolha de ferramentas e sua paridade com as métricas."""

import argparse
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src import metrics
from src.chat import answer_question, load_openrouter_config
from src.data_prep import load_clean_sales
from src.tools import execute_tool


DATA_PATH = PROJECT_ROOT / "data/processed/sales_clean.csv"

# mantém perguntas e expectativas explícitas para verificar também a escolha do modelo
VALIDATION_CASES = [
    {"question": "Qual é a receita total dos pedidos concluídos?", "tool": "get_total_revenue", "metric": "total_revenue", "category": None},
    {"question": "Quantos pedidos foram concluídos?", "tool": "get_total_orders", "metric": "total_orders", "category": None},
    {"question": "Qual é o ticket médio por pedido concluído?", "tool": "get_average_ticket", "metric": "average_ticket", "category": None},
    {"question": "Quantos clientes únicos fizeram pedidos concluídos?", "tool": "get_unique_customers", "metric": "unique_customers", "category": None},
    {"question": "Qual é a taxa de cancelamento dos pedidos?", "tool": "get_cancellation_rate", "metric": "cancellation_rate", "category": None},
    {"question": "Qual é a receita mensal dos pedidos concluídos?", "tool": "get_monthly_revenue", "metric": "monthly_revenue", "category": None},
    {"question": "Qual é a receita média por cliente único?", "tool": "get_average_revenue_per_customer", "metric": "average_revenue_per_customer", "category": None},
    {"question": "Qual é a receita total de Eletrônicos nos pedidos concluídos?", "tool": "get_total_revenue", "metric": "total_revenue", "category": "Eletrônicos"},
]


class DeterministicClient:
    """Simula uma chamada de ferramenta seguida de resposta final."""

    def __init__(self, case):
        arguments = {} if case["category"] is None else {"category": case["category"]}
        function = SimpleNamespace(name=case["tool"], arguments=json.dumps(arguments, ensure_ascii=False))
        self.call = SimpleNamespace(id="validacao", function=function)
        self.chat = SimpleNamespace(completions=self)
        self.count = 0

    def create(self, **kwargs):
        self.count += 1
        if self.count == 1:
            message = SimpleNamespace(content=None, tool_calls=[self.call])
        else:
            message = SimpleNamespace(content="Resultado calculado pela ferramenta.", tool_calls=[])
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def expected_value(case, df):
    return getattr(metrics, case["metric"])(df, category=case["category"])


def evaluate_case(case, df, result):
    """Classifica a ferramenta, a categoria e o valor efetivamente retornados."""
    expected = expected_value(case, df)
    report = {"question": case["question"], "expected_tool": case["tool"],
              "expected_category": case["category"], "expected_value": expected,
              "tool_calls": result.tool_calls, "answer": result.answer, "error": result.error}
    if result.error:
        report.update(status="ERRO_PROVEDOR", detail=result.error)
        return report
    matching = [call for call in result.tool_calls if call.get("name") == case["tool"]]
    if not matching:
        report.update(status="FALHOU", detail="Ferramenta esperada não foi chamada")
        return report
    field = "series" if case["tool"] == "get_monthly_revenue" else "value"
    expected_category = case["category"]
    # valida o argumento recebido e também a categoria resolvida no resultado
    for call in matching:
        arguments = call.get("arguments")
        try:
            if isinstance(arguments, str):
                arguments = json.loads(arguments) if arguments.strip() else {}
            if arguments is None:
                arguments = {}
            if not isinstance(arguments, dict):
                continue
            raw_category = arguments.get("category")
            if raw_category is None or (isinstance(raw_category, str) and not raw_category.strip()):
                category = None
            elif isinstance(raw_category, str):
                category = metrics.resolve_category(df, raw_category)
                if category is None:
                    continue
            else:
                continue
        except (TypeError, ValueError):
            continue
        payload = call.get("result")
        if (isinstance(payload, dict) and category == expected_category
                and payload.get("category") == expected_category
                and field in payload and payload[field] == expected):
            report.update(status="OK", detail="Ferramenta, categoria e resultado conferem")
            return report
    report.update(status="PARCIAL", detail="Ferramenta correta, mas categoria ou resultado divergem")
    return report


def is_transient(error):
    text = error.lower()
    return any(word in text for word in ("limite de requisições", "demorou", "conectar", "não conseguiu atender", "indisponível", "timeout"))


def run_online_case(case, df, *, model=None, retries=2, delay=0.2):
    # repete apenas falhas transitórias, sem repetir escolhas incorretas do modelo
    for attempt in range(retries + 1):
        result = answer_question(case["question"], df, model=model)
        if not result.error or not is_transient(result.error) or attempt == retries:
            break
        time.sleep(delay)
    report = evaluate_case(case, df, result)
    report["attempts"] = attempt + 1
    return report


def run_offline_case(case, df, *, model=None):
    arguments = {} if case["category"] is None else {"category": case["category"]}
    # compara duas execuções diretas e dois ciclos de chat com a métrica de referência
    direct = [execute_tool(case["tool"], arguments, df) for _ in range(2)]
    results = [answer_question(case["question"], df, client=DeterministicClient(case), model=model) for _ in range(2)]
    report = evaluate_case(case, df, results[0])
    other = evaluate_case(case, df, results[1])
    field = "series" if case["tool"] == "get_monthly_revenue" else "value"
    if (report["status"] != "OK" or other["status"] != "OK" or direct[0] != direct[1]
            or direct[0].get(field) != expected_value(case, df)
            or direct[0] != results[0].tool_calls[0]["result"]
            or results[0].tool_calls != results[1].tool_calls
            or results[0].answer != results[1].answer):
        report.update(status="FALHOU", detail="Determinismo ou paridade offline divergente")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Valida métricas e escolha de ferramentas do chat")
    parser.add_argument("--offline", action="store_true", help="usa cliente determinístico sem rede")
    parser.add_argument("--model", help="modelo OpenRouter")
    parser.add_argument("--retries", type=int, default=2, help="tentativas adicionais para falhas transitórias")
    parser.add_argument("--json", type=Path, help="caminho para relatório JSON")
    args = parser.parse_args(argv)
    if args.retries < 0:
        parser.error("--retries deve ser maior ou igual a zero")
    if not args.offline:
        key, _ = load_openrouter_config()
        if not key.strip():
            print("Configure OPENROUTER_API_KEY no ambiente ou no arquivo .env para validar online.")
            return 2
    try:
        df = load_clean_sales(DATA_PATH)
    except (OSError, ValueError) as exc:
        print(f"Não foi possível carregar {DATA_PATH}: {exc}")
        return 2
    # executa cada caso e apresenta o diagnóstico sem incluir credenciais
    reports = [run_offline_case(case, df, model=args.model) if args.offline else
               run_online_case(case, df, model=args.model, retries=args.retries)
               for case in VALIDATION_CASES]
    print(f"{'STATUS':<15} {'FERRAMENTA ESPERADA':<34} PERGUNTA")
    for report in reports:
        print(f"{report['status']:<15} {report['expected_tool']:<34} {report['question']} — {report['detail']}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if all(report["status"] == "OK" for report in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
