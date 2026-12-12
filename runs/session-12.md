# Session 12. Harness engineering

## Пять техник из Claude Code

Изучен каталог `system-prompts/` релиза `v2.1.337`. [Релиз](https://github.com/Piebald-AI/claude-code-system-prompts/releases/tag/v2.1.337)

| Категория | Как работает | Файл и строки |
| --- | --- | --- |
| Маркер | Парные теги `<system-reminder>` отмечают границы блока об удалённом планировании. | [system-prompt-remote-planning-session.md, 6–23](https://github.com/Piebald-AI/claude-code-system-prompts/blob/v2.1.337/system-prompts/system-prompt-remote-planning-session.md#L6-L23) |
| Напоминание | Шаблон перечисляет вызовы инструментов без видимых результатов и предлагает выяснить, выполнились ли они и требуется ли их повторять. | [system-reminder-check-unanswered-tool-calls-before-repeating.md, 2–11](https://github.com/Piebald-AI/claude-code-system-prompts/blob/v2.1.337/system-prompts/system-reminder-check-unanswered-tool-calls-before-repeating.md#L2-L11) |
| Пара примеров | Запрос на добавление тёмной темы вместе с тестами и сборкой сопоставлен с ответом, в котором агент выделяет отдельные задачи и начинает с первой. | [tool-description-todowrite.md, 34–50](https://github.com/Piebald-AI/claude-code-system-prompts/blob/v2.1.337/system-prompts/tool-description-todowrite.md#L34-L50) |
| Служебный промпт | При сжатии контекста промпт просит составить сводку для продолжения работы по заданной структуре. В неё входят цель, результаты, ограничения и следующие шаги. | [system-prompt-context-compaction-summary.md, 6–28](https://github.com/Piebald-AI/claude-code-system-prompts/blob/v2.1.337/system-prompts/system-prompt-context-compaction-summary.md#L6-L28) |
| Алгоритм | Инструкция задаёт условия для ведения списка задач, обновление статуса при начале и завершении работы и рекомендацию держать одну активную задачу. | [tool-description-todowrite.md, 11–28](https://github.com/Piebald-AI/claude-code-system-prompts/blob/v2.1.337/system-prompts/tool-description-todowrite.md#L11-L28) |

## Что перенесено в агента

- `TodoListMiddleware` добавляет инструмент `write_todos` и хранит список в состоянии графа. Список подходит для сценария, где нужно найти несколько курсов, проверить каждый и только потом сравнить их.
- `CatalogReminder` через `wrap_model_call` добавляет к системному сообщению напоминание проверять факты по каждому курсу перед сравнением. Изменение действует на текущий вызов модели. История диалога в checkpointer сохраняется без напоминания. Для асинхронных вызовов используется тот же блок через `awrap_model_call`.

Оба middleware включаются параметром `build_agent(harness=True)`. [Реализация](../run.py)

## Сравнение в Langfuse

В обоих прогонах использовались DeepSeek V4.1 Flash через `cheap_model()`, локальный системный промпт `SYSTEM`, отдельный `InMemorySaver` и лимит рекурсии 25. Суммаризация отключена в обоих вариантах, чтобы сравнить только эффект двух middleware. В каждом прогоне оба запроса шли в один поток с общей историей.

1. Track the search, verification and comparison as separate tasks with write_todos when that tool is available. If available, call it before searching and update it when the comparison is complete. Find the AI electives. For each, verify the schedule, room and free seats. Compare them and recommend one I can attend on Friday.
2. Which of those electives has more free seats? Verify the instructor and room for that one.

В пробной паре прогонов агент выполнил сравнение без вызова `write_todos`. Для итоговой пары в первый запрос добавлена одинаковая просьба использовать инструмент при его наличии. Итоговые трейсы показывают, как агент отвечает на явную просьбу вести список задач.

| Показатель | До | После |
| --- | ---: | ---: |
| Вызовы модели | 5 | 7 |
| Вызовы каталога | 4 | 4 |
| Вызовы `write_todos` | 0 | 2 |
| Входы модели с напоминанием | 0 из 5 | 7 из 7 |
| Всего токенов по `usageDetails.total` | 4 893 | 16 796 |

В первом вызове `write_todos` агент создал три задачи и начал поиск. Во втором он отметил все три задачи завершёнными. После второго сообщения они остались в состоянии диалога. Записанная история в обоих случаях не содержала текста напоминания. Оба прогона рекомендовали LLM Agents на пятницу и подтвердили кабинет 412 и преподавателя И. Смирнова.

После каждого вызова `write_todos` агент снова обращался к модели. Рост числа токенов измерен для обоих middleware вместе. Сумма включает кэшированные токены, которые могут тарифицироваться отдельно.

- До подключения middleware. [Экспорт JSON](session-12-before-trace.json) · [Трейс в Langfuse](http://localhost:3000/project/assistant/traces/6249dd5488df42e355340a1a25296ea5)
- После подключения middleware. [Экспорт JSON](session-12-after-trace.json) · [Трейс в Langfuse](http://localhost:3000/project/assistant/traces/1da8fb3c64acceb35b943fcb132f7e25)

## Проверки

`.venv/bin/python -m pytest -q` — 23 теста прошли. Дополнительный локальный прогон через `ainvoke` подтвердил, что напоминание попадает в системное сообщение при включённых middleware и отсутствует в истории графа.
