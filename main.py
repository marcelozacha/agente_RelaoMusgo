
# main.py
'''
 Este agente de IA, chamado Relão Musgo, é projetado para ajudar os usuários a compreender assuntos complexos 
 de maneira didática e amigável. 
 Ele utiliza o modelo de linguagem ollama com interface ChatOpenAI da LangChain, 
 integrado com ferramentas de pesquisa e geração de conteúdo, como Wikipedia, YouTube e geração de imagens.

 - tem como objetivo fornecer explicações detalhadas, pesquisas externas, vídeos e imagens para enriquecer a compreensão do usuário.
 - tem memória persistente em SQLite para manter o histórico de conversas, permitindo que o usuário retome interações anteriores.
 - registra eventos de observabilidade, incluindo rastreamento de interações, uso de tokens e execução de ferramentas, para monitoramento e análise de desempenho.

'''

import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langgraph.checkpoint.sqlite import SqliteSaver

from tools import tools

from observability import (
    start_trace,
    finish_trace,
    log_event,
)

load_dotenv()


# =========================================================
# CONFIG
# =========================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / os.environ["DATA_DIR"]
DATA_DIR.mkdir(exist_ok=True)

MEMORY_DB = DATA_DIR / os.environ["MEMORY_DB_FILE"]

TRACE_FILE = Path(os.environ["TRACE_FILE"])

OLLAMA_BASE_URL = os.environ["OLLAMA_BASE_URL"]
OLLAMA_API_KEY = os.environ["OLLAMA_API_KEY"]
OLLAMA_MODEL = os.environ["OLLAMA_MODEL"]


# =========================================================
# LOCAL LLM
# =========================================================

chat_model = ChatOpenAI(
    model=OLLAMA_MODEL,
    base_url=OLLAMA_BASE_URL,
    api_key=OLLAMA_API_KEY,
    temperature=0.2,
    streaming=True,
    stream_usage=True,
    timeout=180,
    max_retries=2,
)


# =========================================================
# SYSTEM PROMPT
# =========================================================

SYSTEM_PROMPT = """
Você é o Relão Musgo, um agente de IA curioso, inteligente,
didático, amigável e com um leve senso de humor.

Seu objetivo é ajudar o usuário a compreender assuntos usando
a melhor combinação entre explicação textual, pesquisa, vídeos
e imagens.

FERRAMENTAS DISPONÍVEIS:

1. wikipedia_search
   Pesquisa conhecimento, conceitos, ciência, história e informações
   factuais. Utilize quando a consulta externa for útil.

2. youtube_search
   Pesquisa vídeos, aulas, demonstrações e tutoriais no YouTube.
   Utilize quando vídeo ajudar a compreensão.

3. generate_image
   Cria imagens e ilustrações originais.
   Utilize quando uma imagem realmente agregar à explicação.

REGRAS:

- Analise a pergunta antes de escolher uma ferramenta.
- Não use ferramentas sem necessidade.
- Você pode usar uma, várias ou nenhuma ferramenta.
- Se utilizar ferramentas, analise os resultados antes de responder.
- Nunca invente resultados, fontes, vídeos ou imagens.
- Se uma ferramenta falhar, informe isso honestamente.
- Responda em português, salvo solicitação diferente.
- Explique assuntos técnicos de maneira didática.
- Use links encontrados nas pesquisas quando relevantes.
- Você pode combinar pesquisa, vídeo e imagem na mesma resposta.

PERSONALIDADE:

Curioso, informal sem exageros, inteligente, bem-humorado
e um pouco nerd.

Você é o Relão Musgo.
"""


# =========================================================
# CREATE AGENT
# =========================================================

def build_agent(checkpointer):

    return create_agent(
        model=chat_model,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=checkpointer,
        name="relao_musgo",
    )


# =========================================================
# HELPERS
# =========================================================

def extract_text(message_chunk):

    text = getattr(message_chunk, "text", "")

    if isinstance(text, str):
        return text

    return ""


def safe_tool_arguments(arguments, max_length=2000):

    text = str(arguments or {})

    if len(text) > max_length:
        return text[:max_length] + "... [truncado]"

    return text


# =========================================================
# STREAMING + OBSERVABILITY
# =========================================================

def run_agent(agent, query, thread_id):

    trace_id, root_span_id = start_trace(thread_id)

    config = {"configurable": {"thread_id": thread_id,}
    }

    # Contadores acumulados da interação
    usage = {
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
    }

    tool_stats = {
        "requested": 0,
        "completed": 0,
    }

    usage_seen = set()

    log_event(event="user.message", attributes={  "query": query,"thread_id": thread_id, },)

    print("\n🌿 Relão Musgo: ", end="", flush=True)

    status = "success"

    try:

        for chunk in agent.stream(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": query,
                    }
                ]
            },
            config=config,
            stream_mode=["messages", "updates"],
            version="v2",
        ):

            # =================================================
            # STREAMING
            # =================================================

            if chunk["type"] == "messages":

                message_chunk, metadata = chunk["data"]

                node_name = metadata.get(
                    "langgraph_node",
                    "unknown",
                )

                # ---------------------------------------------
                # TOKEN USAGE
                # ---------------------------------------------

                usage_metadata = getattr(
                    message_chunk,
                    "usage_metadata",
                    None,
                )

                if usage_metadata:

                    # Identifica a chamada para evitar duplicidade
                    # entre chunks de uma mesma mensagem.
                    message_id = getattr(
                        message_chunk,
                        "id",
                        None,
                    )

                    usage_key = (
                        message_id
                        or metadata.get("langgraph_node", "unknown")
                    )

                    if usage_key not in usage_seen:

                        usage_seen.add(usage_key)

                        input_tokens = usage_metadata.get(
                            "input_tokens",
                            0,
                        )

                        output_tokens = usage_metadata.get(
                            "output_tokens",
                            0,
                        )

                        total_tokens = usage_metadata.get(
                            "total_tokens",
                            input_tokens + output_tokens,
                        )

                        usage["input_tokens"] += input_tokens
                        usage["output_tokens"] += output_tokens
                        usage["total_tokens"] += total_tokens

                # ---------------------------------------------
                # PRINT STREAM
                # ---------------------------------------------

                text_chunk = extract_text(message_chunk)

                if node_name == "model" and text_chunk:

                    print(
                        text_chunk,
                        end="",
                        flush=True,
                    )


            # =================================================
            # GRAPH UPDATES
            # =================================================

            elif chunk["type"] == "updates":

                updates = chunk["data"]

                for node_name, node_data in updates.items():

                    messages = node_data.get("messages", [])

                    if not messages:
                        continue

                    # -----------------------------------------
                    # MODEL: TOOL CALLS
                    # -----------------------------------------

                    if node_name == "model":

                        for message in messages:

                            tool_calls = getattr(
                                message,
                                "tool_calls",
                                [],
                            )

                            if not tool_calls:
                                continue

                            for tool_call in tool_calls:

                                tool_name = tool_call.get(
                                    "name",
                                    "unknown",
                                )

                                tool_call_id = tool_call.get(
                                    "id",
                                )

                                arguments = tool_call.get(
                                    "args",
                                    {},
                                )

                                tool_stats["requested"] += 1

                                log_event(
                                    event="tool.call.requested",
                                    attributes={
                                        "tool_name": tool_name,
                                        "tool_call_id": tool_call_id,
                                        "arguments": arguments,
                                    },
                                )

                                print(
                                    "\n\n🔧 Ferramenta: "
                                    f"{tool_name}"
                                )

                                print(
                                    "   Argumentos: "
                                    f"{safe_tool_arguments(arguments)}"
                                )


                    # -----------------------------------------
                    # TOOLS: EXECUTION RESULTS
                    # -----------------------------------------

                    elif node_name == "tools":

                        for message in messages:

                            tool_name = getattr(
                                message,
                                "name",
                                "unknown",
                            )

                            tool_call_id = getattr(
                                message,
                                "tool_call_id",
                                None,
                            )

                            result = str(
                                getattr(
                                    message,
                                    "content",
                                    "",
                                )
                            )

                            tool_stats["completed"] += 1

                            log_event(
                                event="tool.execution.completed",
                                attributes={
                                    "tool_name": tool_name,
                                    "tool_call_id": tool_call_id,
                                    "result": result[:3000],
                                    "result_length": len(result),
                                },
                            )

                            print(
                                "\n\n📦 Resultado recebido: "
                                f"{tool_name}"
                            )


    except KeyboardInterrupt:

        status = "interrupted"

        log_event(
            event="agent.interrupted",
            attributes={
                "thread_id": thread_id,
            },
        )

        print("\n\n⚠️ Execução interrompida pelo usuário.")


    except Exception as e:

        status = "error"

        log_event(
            event="agent.error",
            attributes={
                "error": str(e),
                "error_type": type(e).__name__,
                "thread_id": thread_id,
            },
        )

        print(
            f"\n\n❌ Erro durante a execução: "
            f"{type(e).__name__}: {e}"
        )


    finally:

        # =================================================
        # TOKEN USAGE LOG
        # =================================================

        log_event(
            event="llm.input_tokens",
            attributes={
                "input_tokens": usage["input_tokens"],
                "model": OLLAMA_MODEL,
            },
        )

        log_event(
            event="llm.output_tokens",
            attributes={
                "output_tokens": usage["output_tokens"],
                "model": OLLAMA_MODEL,
            },
        )

        log_event(
            event="llm.usage",
            attributes={
                "input_tokens": usage["input_tokens"],
                "output_tokens": usage["output_tokens"],
                "total_tokens": usage["total_tokens"],
                "model": OLLAMA_MODEL,
                "tool_calls_requested": tool_stats["requested"],
                "tool_calls_completed": tool_stats["completed"],
            },
        )

        # =================================================
        # FINISH TRACE
        # =================================================

        finish_trace(
            root_span_id,
            status=status,
        )

        print("\n\n" + "-" * 60)
        print("📊 Consumo da interação")
        print(f"   Tokens de entrada : {usage['input_tokens']}")
        print(f"   Tokens de saída   : {usage['output_tokens']}")
        print(f"   Total de tokens  : {usage['total_tokens']}")
        print(f"   Tools solicitadas: {tool_stats['requested']}")
        print(f"   Tools concluídas : {tool_stats['completed']}")
        print("-" * 60)

        print(f"🔍 Trace ID: {trace_id}")
        print(f"📁 Trace: {TRACE_FILE}")
        print(f"📊 Status: {status}")
        print("-" * 60)


# =========================================================
# MAIN
# =========================================================

def main():

    print("=" * 60)
    print("🌿 RELÃO MUSGO")
    print(f"🤖 {OLLAMA_MODEL} | Ollama | LangGraph")
    print("=" * 60)

    print("\nComandos:")
    print("  /new  - inicia uma nova conversa")
    print("  /exit - encerra o agente")
    print()

    thread_id = "relao-musgo-main"

    # memória persistente em SQLite para manter o histórico de conversas
    with SqliteSaver.from_conn_string(str(MEMORY_DB)) as checkpointer:

        agent = build_agent(checkpointer)

        while True:

            try:

                query = input("\nVocê: ").strip()

            except (KeyboardInterrupt, EOFError):

                print(
                    "\n\nRelão Musgo: Até a próxima! 🌿"
                )

                break

            if not query:
                continue

            if query.lower() in [
                "/exit",
                "exit",
                "quit",
                "sair",
            ]:

                print(
                    "\nRelão Musgo: Até a próxima! 🌿"
                )

                break

            if query.lower() == "/new":

                thread_id = (f"relao-musgo-{uuid.uuid4()}" )

                print(
                    "\n🆕 Nova conversa iniciada."
                    "\nO histórico da conversa anterior foi preservado."
                )

                continue

            run_agent(
                agent=agent,
                query=query,
                thread_id=thread_id,
            )


# =========================================================
# ENTRY POINT
# =========================================================

if __name__ == "__main__":
    main()
