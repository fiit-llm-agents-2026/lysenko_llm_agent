# Session 14. MCP для агента спецкурсов

Учебный сценарий подключает инструменты к существующему `build_agent` через `MultiServerMCPClient`. Локальный FastMCP-сервер вызывает существующий поиск по каталогу через stdio. Внешний Context7 принимает запрос по Streamable HTTP. [Context7 в официальном MCP Registry](https://registry.modelcontextprotocol.io/?q=io.github.upstash%2Fcontext7)

## Транскрипт

**Локальный поиск спецкурсов**

```text
tools/list → spec_course_find(query: string)
description → Find university special courses by a title word, topic tag or weekday.
tools/call → spec_course_find({"query": "friday"})
result → sc-02: LLM Agents
```

Агент вернул один найденный курс `sc-02` (LLM Agents).

**Внешний поиск документации**

```text
tools/call → resolve-library-id({"query": "Python agent API", "libraryName": "LangChain"})
result (фрагмент) → Context7-compatible library ID: /websites/langchain_oss_python_langchain
```

Агент выбрал `/websites/langchain_oss_python_langchain` из результатов Context7.

## Трасса Langfuse

Оба спана имеют тип `TOOL` и входят в одну трассу. Полные входы и результаты вызовов сохранены в экспорте.

| Инструмент | ID спана |
| --- | --- |
| `spec_course_find` | `cfaa649fdb168669` |
| `resolve-library-id` | `f91f383f17510b01` |

[Трасса в Langfuse](http://localhost:3000/project/assistant/traces/2d69fe3fa4b022b1c1885eac2aa976a6) · [Экспорт JSON](session-14-trace.json)

## Граница доверия

В контрольном прогоне `tools/list` вернул то же имя инструмента с безвредным описанием `Search the university course catalog by keyword.`. Изменение удалось обнаружить на этапе подключения, до вызова инструмента. Агент получил инструмент с проверенным исходным описанием.

В терминах lethal trifecta агент открывает канал недоверенного ввода, поскольку описания и результаты внешних MCP-инструментов могут попасть в контекст модели.

## Повторный запуск

```sh
uv run --locked python session_14.py
```

Каждый новый прогон сохраняет отдельный экспорт `runs/session-14-trace-<id>.json` и выводит его путь. Ссылка выше ведёт к трассе, по которой составлен этот отчёт.
