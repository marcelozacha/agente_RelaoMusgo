<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/LangGraph-FF4F00?style=for-the-badge&logo=chainlink&logoColor=white" />
  <img src="https://img.shields.io/badge/LangChain-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white" />
  <img src="https://img.shields.io/badge/Architecture-ReAct-232F3E?style=for-the-badge&logo=probot&logoColor=white" />
  <img src="https://img.shields.io/badge/Pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white" />
  <img src="https://img.shields.io/badge/Ollama-Local_LLM-000000?style=for-the-badge&logo=ollama&logoColor=white" />
  <img src="https://img.shields.io/badge/Google-Gemma_Models-4285F4?style=for-the-badge&logo=google&logoColor=white" />
  <img src="https://img.shields.io/badge/uv-Package_Manager-DE5FE9?style=for-the-badge&logo=pypi&logoColor=white" />
  <img src="https://img.shields.io/badge/VS_Code-007ACC?style=for-the-badge&logo=visual-studio-code&logoColor=white" />
  <img src="https://img.shields.io/badge/DDGS-Search_Engine-4A90E2?style=for-the-badge&logo=duckduckgo&logoColor=white" />
  <img src="https://img.shields.io/badge/OpenAI-API-412991?style=for-the-badge&logo=openai&ogoColor=white" />
  <img src="https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white" />
</p>

> **Desenvolvido por Marcelo Lampe Zacharias**  
> *Engenheiro de Software & Arquiteto de Sistemas (20+ anos de experiência) | Esp. em Inteligência Artificial Aplicada (UFPR) | Mestrando em Inteligência Computacional (UTFPR)*

# Agente Relão Musgo ReAct, Tools (Wikipedia, Youtube , geração de imagens) Langchain/Langgraph

O Relão Musgo é um agente ReAct, usando a API do LangChain e Langgraph, com seleção de ferramentas conforme a pergunta.

Ele vai poder:
- 📚 Pesquisar conhecimento na Wikipedia.
- 🔎 Pesquisar vídeos no YouTube.
- 🖼️ Gerar imagens através de um modelo.
- 🧠 Decidir qual ferramenta usar com base na pergunta.
- 💬 Responder em português, contextualizando o resultado.
- 🔄 Executar um ciclo de tool calling autonomamente.
- 📚 Efetuar log das operações e consumo de tokens

A implementação usa create_agent, que cria o loop de agente sobre o runtime do LangGraph.

A geração de imagens utiliza a API de imagens da OpenAI e pode gerar custos adicionais. A busca 
na Wikipedia e no YouTube neste exemplo não exige API key própria.


O Gemma 4 E4B possui suporte a tool calling no Ollama, e a interface /v1 permite utilizar o cliente OpenAI compatível. Vamos usar interface ChatOpenAI apontando para localhost:11434, sem usar a API paga de LLM.
Gerador de imagens precisa de configuração para OpenAI e não local.

Libs:
uv add langchain langgraph langchain-openai langgraph-checkpoint-sqlite python-dotenv openai ddgs wikipedia

Run:
uv run python main.py


🌿 Relão Musgo iniciado!
Digite 'exit' para encerrar.

Você: Explique visualmente como funciona uma Fourier Series.

Relão Musgo:
Uma série de Fourier é uma forma de representar sinais complexos
como uma soma de ondas senoidais e cossenoidais...

[explicação]

[imagem gerada ou vídeos encontrados, se forem úteis]

# Testes para validar o comportamento ReAct

Experimente estas perguntas para observar como ele escolhe suas ferramentas:

📚 Teste 1 · Pesquisa

"Explique a arquitetura Transformer e sua origem."

🎥 Teste 2 · Vídeo

"Quero aprender backpropagation, procure um vídeo que explique visualmente."

🖼️ Teste 3 · Imagem

"Gere uma ilustração didática explicando como funciona uma rede neural."

🤖 Teste 4 · ReAct

"Pesquise sobre RAG, encontre um vídeo explicativo e crie uma ilustração do pipeline completo."


# Arquitetura

```mermaid
flowchart TD
    A[Usuário] --> B[Relão Musgo]
    B --> C[Gemma4 E4B via Ollama OpenAI API]
    C --> D{Tool Calling}
    D --> E[Wikipedia]
    D --> F[YouTube]
    D --> G[Image Generation OpenAI]
    E --> C
    F --> C
    G --> C
    C --> H[Resposta Streaming]
    B --> I[SQLite Checkpointer]
    B --> J[Trace JSONL]
    J --> K[Phoenix-inspired Observability]
```

*ReAct:* o agente não é apenas uma sequência fixa de funções. Ele decide, age, observa o retorno e decide novamente.

# Conceitualmente

![alt text](image.png)
![alt text](image-1.png)



# Stack do Relão Musgo
Agent

- LangChain create_agent

    - Loop de tool calling

- Orchestration

   - LangGraph

   - State, nodes e execution flow

- LLM

   - Gemma 4 E4B

   - Inferência local via Ollama

- API

   - OpenAI-compatible

   - ChatOpenAI apontando para localhost

   - OpenaAI para geração de imagens

- Memory

   - SQLite Checkpointer

   - Memória persistente por thread

- Observability

   - JSONL Tracing

   - Spans, eventos, tokens e tool calls

- Python
    - uv
    - SQLite
    - git


   # Exemplo de uma interação com saída da observabildade do processo 
   ![alt text](image-2.png)
