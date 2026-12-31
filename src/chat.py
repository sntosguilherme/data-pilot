"""Chat OpenRouter com execução explícita das ferramentas Python."""

from dataclasses import dataclass, field
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI, APIError, APIConnectionError, APITimeoutError, APIStatusError, RateLimitError

from src.tools import TOOLS, execute_tool

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_MODEL = "openrouter/free"
SYSTEM_PROMPT = (
    "Você é um assistente de análise de vendas. O Python calcula os resultados e a IA apenas explica. "
    "Nunca invente números e sempre use as ferramentas para responder sobre os dados. "
    "Responda em português, explicando as unidades e limitações dos resultados."
)


@dataclass
class ChatResult:
    answer: str
    tool_calls: list[dict[str, object]] = field(default_factory=list)
    model: str = DEFAULT_OPENROUTER_MODEL
    error: str | None = None


def load_openrouter_config():
    """Carrega chave e modelo configurados no ambiente ou no arquivo dotenv."""
    # prioriza o ambiente e o arquivo local antes do arquivo do projeto
    load_dotenv(Path.cwd() / ".env")
    load_dotenv(PROJECT_ROOT / ".env")
    return os.getenv("OPENROUTER_API_KEY", ""), os.getenv("OPENROUTER_MODEL", "").strip() or DEFAULT_OPENROUTER_MODEL


def create_openrouter_client(api_key=None, base_url=OPENROUTER_BASE_URL):
    """Cria um cliente OpenAI configurado para o OpenRouter."""
    if api_key is None:
        api_key, _ = load_openrouter_config()
    if not api_key or not api_key.strip():
        raise ValueError("Configure OPENROUTER_API_KEY para usar o chat")
    return OpenAI(api_key=api_key.strip(), base_url=base_url)


def answer_question(question, df, *, history=None, client=None, model=None, max_tool_rounds=4, metric_registry=None):
    """Responde usando ferramentas até alcançar uma resposta ou o limite."""
    # seleciona o modelo e preserva as chamadas mesmo em caso de erro
    _, configured_model = load_openrouter_config()
    selected_model = model or configured_model
    calls = []

    def failure(message):
        return ChatResult(answer=message, tool_calls=calls, model=selected_model, error=message)

    if not question or not question.strip():
        return failure("Digite uma pergunta para começar.")
    try:
        if client is None:
            client = create_openrouter_client()
        # monta a conversa na ordem esperada pelo modelo
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(history or [])
        messages.append({"role": "user", "content": question})
        rounds = 0
        # permite uma resposta final após a última rodada de ferramentas
        while True:
            response = client.chat.completions.create(
                model=selected_model, messages=messages, tools=TOOLS, tool_choice="auto"
            )
            if not response.choices or response.choices[0].message is None:
                return failure("O modelo retornou uma resposta vazia. Tente novamente.")
            message = response.choices[0].message
            tool_calls = message.tool_calls or []
            if not tool_calls:
                if not message.content or not message.content.strip():
                    return failure("O modelo retornou uma resposta vazia. Tente novamente.")
                return ChatResult(answer=message.content, tool_calls=calls, model=selected_model)
            if rounds >= max_tool_rounds:
                return failure("O limite de rodadas de ferramentas foi atingido. Tente reformular a pergunta.")
            rounds += 1
            # preserva as chamadas do assistente para associar os resultados
            messages.append({
                "role": "assistant", "content": message.content,
                "tool_calls": [
                    {"id": call.id, "type": "function", "function": {"name": call.function.name, "arguments": call.function.arguments}}
                    for call in tool_calls
                ],
            })
            # executa cada chamada e devolve o resultado serializado ao modelo
            for call in tool_calls:
                name, arguments = call.function.name, call.function.arguments
                result = execute_tool(name, arguments, df, metric_registry=metric_registry)
                calls.append({"name": name, "arguments": arguments, "result": result})
                messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result, ensure_ascii=False)})
    # traduz falhas de configuração e do provedor em mensagens para a interface
    except ValueError:
        return failure("Não foi possível iniciar o chat. Verifique a chave e a configuração do OpenRouter.")
    except RateLimitError:
        return failure("O limite de requisições foi atingido. Aguarde e tente novamente.")
    except APITimeoutError:
        return failure("A solicitação demorou demais. Tente novamente.")
    except APIConnectionError:
        return failure("Não foi possível conectar ao OpenRouter. Verifique a conexão e tente novamente.")
    except (APIStatusError, APIError):
        return failure("O OpenRouter não conseguiu atender à solicitação. O modelo gratuito pode estar indisponível ou não suportar ferramentas; tente outro modelo.")
