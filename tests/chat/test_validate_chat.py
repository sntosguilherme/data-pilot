"""Testes offline do diagnóstico de paridade e escolha de ferramentas."""

import json

import pytest

from scripts import validate_chat as validation
from src.chat import ChatResult
from src.data_prep import load_clean_sales


@pytest.fixture(scope="module")
def sales():
    return load_clean_sales(validation.DATA_PATH)


def result_for(case, sales):
    arguments = {} if case["category"] is None else {"category": case["category"]}
    payload = validation.execute_tool(case["tool"], arguments, sales)
    return ChatResult(answer="Resposta", tool_calls=[{"name": case["tool"], "arguments": json.dumps(arguments), "result": payload}], model="teste")


# valida todos os casos com o arquivo processado e o ciclo real do chat simulado
def test_offline_cli_and_json(tmp_path, capsys):
    output = tmp_path / "relatorios" / "resultado.json"
    assert validation.main(["--offline", "--json", str(output)]) == 0
    reports = json.loads(output.read_text(encoding="utf-8"))
    assert len(reports) == len(validation.VALIDATION_CASES) == 8
    assert all(report["status"] == "OK" for report in reports)
    assert {report["expected_tool"] for report in reports} == {case["tool"] for case in validation.VALIDATION_CASES}
    assert "Eletrônicos" in capsys.readouterr().out


# distingue ferramenta ausente, falha do provedor e divergências de categoria ou valor
def test_status_classification(sales):
    case = validation.VALIDATION_CASES[-1]
    result = result_for(case, sales)
    assert validation.evaluate_case(case, sales, result)["status"] == "OK"
    result.tool_calls[0]["arguments"] = '{}'
    assert validation.evaluate_case(case, sales, result)["status"] == "PARCIAL"
    result = result_for(case, sales)
    result.tool_calls[0]["result"]["value"] = -1
    assert validation.evaluate_case(case, sales, result)["status"] == "PARCIAL"
    result.tool_calls[0]["name"] = "get_total_orders"
    assert validation.evaluate_case(case, sales, result)["status"] == "FALHOU"
    result.error = "Provedor indisponível"
    assert validation.evaluate_case(case, sales, result)["status"] == "ERRO_PROVEDOR"


def test_category_alias_and_invalid_arguments(sales):
    case = validation.VALIDATION_CASES[-1]
    result = result_for(case, sales)
    result.tool_calls[0]["arguments"] = '{"category":" ELETRONICOS "}'
    assert validation.evaluate_case(case, sales, result)["status"] == "OK"
    result.tool_calls[0]["arguments"] = '{'
    assert validation.evaluate_case(case, sales, result)["status"] == "PARCIAL"


# controla falhas transitórias e confirma que o número de tentativas é limitado
def test_retry_transient(sales, monkeypatch):
    case = validation.VALIDATION_CASES[0]
    results = iter([ChatResult("aguarde", [], "teste", "O limite de requisições foi atingido"), result_for(case, sales)])
    monkeypatch.setattr(validation, "answer_question", lambda *args, **kwargs: next(results))
    delays = []
    monkeypatch.setattr(validation.time, "sleep", delays.append)
    report = validation.run_online_case(case, sales, retries=2, delay=0.01)
    assert report["status"] == "OK" and report["attempts"] == 2 and delays == [0.01]


def test_no_retry_for_nontransient_error(sales, monkeypatch):
    monkeypatch.setattr(validation, "answer_question", lambda *args, **kwargs: ChatResult("erro", [], "teste", "configuração inválida"))
    monkeypatch.setattr(validation.time, "sleep", lambda _: pytest.fail("não deve esperar"))
    report = validation.run_online_case(validation.VALIDATION_CASES[0], sales)
    assert report["status"] == "ERRO_PROVEDOR" and report["attempts"] == 1


# verifica que a falta da chave é informada antes de tentar acessar a rede
def test_missing_key(monkeypatch, capsys):
    monkeypatch.setattr(validation, "load_openrouter_config", lambda: ("  ", "openrouter/free"))
    monkeypatch.setattr(validation, "answer_question", lambda *args, **kwargs: pytest.fail("não deve chamar o modelo"))
    assert validation.main([]) == 2
    assert "OPENROUTER_API_KEY" in capsys.readouterr().out


def test_offline_fails_on_direct_divergence(sales, monkeypatch):
    case = validation.VALIDATION_CASES[0]
    monkeypatch.setattr(validation, "execute_tool", lambda *args, **kwargs: {"value": -1})
    assert validation.run_offline_case(case, sales)["status"] == "FALHOU"


def test_offline_script_runs_outside_project(tmp_path):
    import os
    from pathlib import Path
    import subprocess
    import sys

    project_root = Path(__file__).resolve().parents[2]
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [sys.executable, str(project_root / "scripts/validate_chat.py"), "--offline"],
        cwd=tmp_path, env=env, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("OK ") == 8
