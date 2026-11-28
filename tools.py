
# tools.py

import os
import base64
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv
from langchain.tools import tool
from ddgs import DDGS
import wikipedia

from observability import (
    trace_tool_start,
    trace_tool_end,
)

load_dotenv()


@tool
def wikipedia_search(query: str) -> str:
    """
    Pesquisa conceitos, fatos, ciência, história e informações
    enciclopédicas na Wikipedia.
    """

    span_id = trace_tool_start(
        "wikipedia_search",
        {"query": query},
    )

    try:
        wikipedia.set_lang("pt")

        results = wikipedia.search(query, results=3)

        if not results:
            output = "Nenhum resultado encontrado na Wikipedia."
        else:
            page = wikipedia.page(
                results[0],
                auto_suggest=False,
            )

            output = (
                f"Título: {page.title}\n"
                f"URL: {page.url}\n\n"
                f"Resumo:\n{page.summary[:5000]}"
            )

        trace_tool_end(
            span_id,
            "wikipedia_search",
            output,
        )

        return output

    except Exception as e:
        output = f"Erro Wikipedia: {e}"

        trace_tool_end(
            span_id,
            "wikipedia_search",
            output,
            status="error",
        )

        return output


@tool
def youtube_search(query: str) -> str:
    """
    Busca vídeos no YouTube para encontrar aulas, demonstrações,
    tutoriais e explicações visuais de um assunto.
    """

    span_id = trace_tool_start(
        "youtube_search",
        {"query": query},
    )

    try:
        results = DDGS().text(
            f"site:youtube.com/watch {query}",
            max_results=5,
        )

        videos = []

        for item in results or []:
            title = item.get("title", "Sem título")
            url = item.get("href", "")

            if url:
                videos.append(
                    f"Título: {title}\nURL: {url}"
                )

        output = (
            "\n\n".join(videos)
            if videos
            else "Nenhum vídeo encontrado."
        )

        trace_tool_end(
            span_id,
            "youtube_search",
            output,
        )

        return output

    except Exception as e:
        output = f"Erro na busca do YouTube: {e}"

        trace_tool_end(
            span_id,
            "youtube_search",
            output,
            status="error",
        )

        return output


@tool
def generate_image(prompt: str) -> str:
    """
    Cria uma imagem ilustrativa usando a API de imagens da OpenAI.
    Use quando uma representação visual original ajudar a explicar
    o assunto. Salva a imagem localmente.
    """

    span_id = trace_tool_start(
        "generate_image",
        {"prompt": prompt},
    )

    try:
        api_key = os.getenv("OPENAI_API_KEY")

        if not api_key:
            output = (
                "Geração de imagens indisponível. "
                "Configure OPENAI_API_KEY no .env."
            )

            trace_tool_end(
                span_id,
                "generate_image",
                output,
                status="error",
            )

            return output

        from openai import OpenAI

        client = OpenAI(api_key=api_key)

        response = client.images.generate(
            model=os.getenv(
                "OPENAI_IMAGE_MODEL",
                "gpt-image-1",
            ),
            prompt=prompt,
            size="1024x1024",
            quality="medium",
            output_format="png",
            n=1,
        )

        image_base64 = response.data[0].b64_json

        image_bytes = base64.b64decode(image_base64)

        output_dir = Path("generated_images")
        output_dir.mkdir(exist_ok=True)

        filename = (
            "relaomusgo_"
            + datetime.now().strftime("%Y%m%d_%H%M%S")
            + ".png"
        )

        image_path = output_dir / filename
        image_path.write_bytes(image_bytes)

        output = (
            "Imagem gerada com sucesso.\n"
            f"Arquivo: {image_path.resolve()}"
        )

        trace_tool_end(
            span_id,
            "generate_image",
            output,
        )

        return output

    except Exception as e:
        output = f"Erro ao gerar imagem: {e}"

        trace_tool_end(
            span_id,
            "generate_image",
            output,
            status="error",
        )

        return output


tools = [
    wikipedia_search,
    youtube_search,
    generate_image,
]
