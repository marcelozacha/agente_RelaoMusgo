A diferença principal é como você recebe o resultado da execução do agente.

No LangChain/LangGraph, invoke() executa e retorna o resultado final da operação, enquanto stream() permite acompanhar o que acontece durante a execução.

1. invoke() · Executa e retorna

Você envia a entrada, o agente executa todo o ciclo e devolve o resultado quando termina.

response = agent.invoke(
    {"messages": [{"role": "user", "content": "O que é RAG?"}]},
    config=config,
)

print(response["messages"][-1].content)


Fluxo do invoke

Usuário envia pergunta -> [LLM → Tool → LLM → Tool → LLM] -> Retorna resultado final


Mesmo que o agente execute várias tools, você normalmente só recebe o resultado ao término.

Quando usar:
- APIs backend
- Endpoints FastAPI
- Processamento batch
- Tarefas automáticas
- Quando você só precisa do resultado final
- Testes simples do agente

2. stream() · Acompanha a execução

O stream() permite consumir os eventos conforme eles acontecem, sem precisar esperar todo o agente terminar.
O streaming não serve apenas para mostrar tokens. 
No LangGraph, ele também pode expor eventos de execução, atualizações de estado, chamadas de ferramentas e outros dados, dependendo do stream_mode escolhido.

for chunk in agent.stream(
    {"messages": [{"role": "user", "content": "O que é RAG?"}]},
    config=config,
    stream_mode="messages",
):
    message, metadata = chunk
    print(message.text, end="", flush=True)



    Característica	        invoke()	                    stream()
Retorno	                    Resultado completo	            Eventos/chunks progressivos
Exibe tokens em tempo real	Não	                            Sim
Acompanha execução	        Limitado	                    Sim
Tool calls	                Retornadas no resultado final	Podem ser acompanhadas durante execução
Implementação	            Mais simples	                Mais complexa
UX	                        Aguarda resposta	            Resposta progressiva
Backend/API	                Excelente	                    Útil para SSE/WebSocket
Observabilidade	            Resultado final	                Permite acompanhar eventos


stream_mode=["messages", "updates"]

messages -> Captura os chunks de mensagens do LLM, permitindo imprimir a resposta token a token no terminal.
updates _> Captura atualizações dos nós do grafo. Você pode observar o modelo solicitando ferramentas, ferramentas executando e os resultados sendo incorporados ao fluxo.

3. Existe também o astream() e ainvoke()

Quando você trabalha com código assíncrono, como FastAPI, servidores com várias conexões ou aplicações com I/O concorrente, existem as versões async.
Significa que o seu programa pode aguardar operações de I/O sem bloquear a execução de outras tarefas assíncronas.

ainvoke
response = await agent.ainvoke(
    {"messages": [{"role": "user", "content": "Olá"}]},
    config=config,
)


astream
async for chunk in agent.astream(
    {"messages": [{"role": "user", "content": "Olá"}]},
    config=config,
    stream_mode="messages",
):
    message, metadata = chunk
    print(message.text, end="", flush=True)


Para projetos reais, eu usaria esta regra:
- invoke(): quando preciso apenas do resultado.
- stream(): quando quero interação progressiva ou observabilidade do agente.
- ainvoke(): quando estou em uma aplicação assíncrona e não preciso transmitir a resposta.
- astream(): quando estou construindo uma aplicação assíncrona com streaming para usuário.

OBS:
Uma distinção importante: você pode usar stream() sem exibir tokens. Pode consumir somente eventos de tools, estado, métricas ou observabilidade. Streaming é um mecanismo de acompanhamento da execução, não necessariamente uma funcionalidade visual de chat.