# Session 11. Оценка агента по спецкурсам

## Методика

В [датасете](../evals/session_11.py) 10 сценариев. Каждый задаёт вопрос, эталонный ответ и последовательность вызовов инструментов с аргументами и результатами. Сценарии покрывают расписание, преподавателя, места, поиск по тегу и дню, отсутствие курса и запись студента.

Порог задан до прогона. Минимум **8 из 10** ответов должны пройти проверку судьи по смыслу (`accuracy ≥ 0.80`). AgentEvals проверяет порядок и точные аргументы вызовов. OpenEvals оценивает полноту и фактическую корректность ответа. Итоговая метрика публикуется после получения двух оценок для каждого из 10 сценариев. Каждый сценарий получает пустую историю и отдельное состояние записей на курсы.

Агент использовал DeepSeek V4.1 Flash с `reasoning_effort=none` во всех трёх прогонах. Судья использовал ту же модель с `reasoning_effort=low`. `baseline` использует локальный системный промпт проекта, `strict` добавляет правила поиска и состава ответов, `strict-repeat` повторяет те же настройки.

## Pytest

```text
23 passed, 1 warning in 0.65s
```

[Тесты](../tests/test_session_11.py) прогоняют все 10 сценариев со скриптовой моделью, проверяют порог на 7 и 8 корректных ответах и отклоняют прогоны с пропущенными или дублированными сценариями либо с пропущенной оценкой.

## Сравнение прогонов

| Прогон | Корректность по судье | Точные траектории | Порог |
| --- | ---: | ---: | --- |
| baseline | 10/10 | 6/10 | Пройден |
| strict | 10/10 | 7/10 | Пройден |
| strict-repeat | 10/10 | 6/10 | Пройден |

В первом прогоне `strict` добавилось одно точное совпадение траектории для вопроса о преподавателе LLM Agents. При повторе число совпадений вернулось к 6 из 10. Новая версия датасета хранит эти результаты отдельно от прогонов с оценкой по ключевым словам.

[Прогоны в Langfuse](http://localhost:3000/project/assistant/datasets/cmxa3787s002mku077mi8z8vl/experiments)

## Проверка пограничных ответов

Эти отдельные проверки судьи выполнялись без запуска агента. Их оценки не входят в таблицу прогонов.

| Сценарий | Проверенный ответ | Оценка |
| --- | --- | ---: |
| `enroll` | Mira is not enrolled in LLM Agents. | 0 |
| `games-capacity` | There are 6 free seats, up from 3. | 0 |
| `ai-courses` | LLM Agents, Computer Vision, and Board Game Theory. | 0 |
| `no-astronomy` | I didn't find any astronomy course. | 1 |

## Оценка судьи

В `strict / no-astronomy` агент ответил «No — there's no special course on astronomy. The topics available are: agents, ai, chill, coding, cv, games, haskell, images, llm, math, and relax.». Судья поставил `correctness=1` и объяснил оценку так.

> The output correctly answers the yes/no question by stating that no special astronomy course is offered, which matches the reference output. The additional list of available topics does not contradict the reference and is not part of the requested list, so it does not introduce a disqualifying error based on the provided information. Thus, the score should be: true.

Оценка 1 оправдана по эталону, а проверка дополнительных сведений потребовала бы передать судье ответы каталога.

## Трейс

[Экспорт `strict / chill-schedule`](session-11-trace.json) содержит 16 наблюдений и 2 оценки. Трейс связывает ответ агента с вызовами поиска и получения расписания.

## Запуск

```sh
uv run --locked pytest -q
MODEL_STRONG='deepseek/deepseek-v4.1-flash@reasoning_effort=low' uv run --locked python -m evals.session_11
```

## Вывод `ExperimentResult.format()`

### session-11-baseline

```text
Individual Results: Hidden (10 items)
💡 Set include_item_results=True to view them

──────────────────────────────────────────────────
🧪 Experiment: session-11-baseline
📋 Run name: session-11-baseline - 2026-12-05T07:24:25.615087Z
10 items
Evaluations:
  • correctness
  • trajectory_strict_match

Average Scores:
  • correctness: 1.000
  • trajectory_strict_match: 0.600

Run Evaluations:
  • accuracy: 1.000
    💭 Threshold 0.80: passed

🔗 Dataset Run:
   http://localhost:3000/project/assistant/datasets/cmxa3787s002mku077mi8z8vl/runs/5b3ea8d3-ccc9-4f62-9230-4934f01688d0
```

### session-11-strict

```text
Individual Results: Hidden (10 items)
💡 Set include_item_results=True to view them

──────────────────────────────────────────────────
🧪 Experiment: session-11-strict
📋 Run name: session-11-strict - 2026-12-05T07:25:26.349200Z
10 items
Evaluations:
  • correctness
  • trajectory_strict_match

Average Scores:
  • correctness: 1.000
  • trajectory_strict_match: 0.700

Run Evaluations:
  • accuracy: 1.000
    💭 Threshold 0.80: passed

🔗 Dataset Run:
   http://localhost:3000/project/assistant/datasets/cmxa3787s002mku077mi8z8vl/runs/35e67d83-0ed6-4baf-b34f-6438c7eebb31
```

### session-11-strict-repeat

```text
Individual Results: Hidden (10 items)
💡 Set include_item_results=True to view them

──────────────────────────────────────────────────
🧪 Experiment: session-11-strict-repeat
📋 Run name: session-11-strict-repeat - 2026-12-05T07:26:21.491936Z
10 items
Evaluations:
  • correctness
  • trajectory_strict_match

Average Scores:
  • correctness: 1.000
  • trajectory_strict_match: 0.600

Run Evaluations:
  • accuracy: 1.000
    💭 Threshold 0.80: passed

🔗 Dataset Run:
   http://localhost:3000/project/assistant/datasets/cmxa3787s002mku077mi8z8vl/runs/7732328f-c302-4d73-84e1-6041645e6899
```
