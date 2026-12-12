# Session 13. Совет по записи на спецкурсы

How should the university special-course assistant allocate the last available seats when several students request them before the daily enrollment cutoff: by request order, by lottery, or by priority for students about to graduate?

## Слепой прогон

`stages_run: PASS` · `leak_scan: PASS`

### `/council/answer_1.md`

Request order should not decide these seats, because students juggling jobs, labs, or poor internet access are simply unable to hit refresh at the moment the window opens and would lose out for reasons unrelated to need.
A lottery is the fairest default for the remaining seats, since it gives every eligible student the same chance regardless of how fast or well-connected their registration attempt is.
If the course is required for graduation, those about to graduate should be moved ahead of the lottery, because a missed seat can delay a degree while the same seat costs other students only a term's flexibility.


### `/council/answer_2.md`

A published lottery is the most operationally simple option, since it needs no live judgment at the cutoff and treats every requester alike.
Request order rewards whoever happens to refresh the page fastest and invites disputes about whose request truly came first, while graduation priority adds verification work and hard cases when seats cannot cover all graduating students.
If graduation priority is a stated institutional rule, apply it first and break any remaining ties by lottery, announcing both rules in advance so staff simply follow the policy rather than interpret it.


### `/council/answer_3.md`

The assistant should allocate the last seats first to students who need the course to graduate on time, since their harm from exclusion is the most severe and hardest to remedy later.
Within that priority group, and among all remaining requesters once graduation-critical students are served, seats should be assigned by lottery rather than by request order.
Request order rewards speed and luck of timing over need and fairness, so it should not decide who graduates and who does not.


### reviewer-1

```json
{"best":"/council/answer_2.md","worst":"/council/answer_1.md","reason":"Answer 2 best satisfies all three criteria because it explicitly weighs feasibility (no live judgment, verification burden, dispute risk, hard cases), fairness (equal treatment plus a stated graduation rule), and clarity (a concrete published policy and tie-break procedure), while answer 1 gives good fairness reasoning but leaves precedence between lottery and graduation priority ambiguous and offers no operational guidance for the assistant."}
```

### reviewer-2

```json
{"best":"/council/answer_2.md","worst":"/council/answer_1.md","reason":"Answer 2 is the best overall because it is equally fair (lottery default, priority only as a stated rule) yet most feasible and clear, specifying implementation (no live judgment at cutoff, tie-break by lottery, human-verifiable graduation checks) and advising that rules be published in advance so staff merely follow policy; Answer 3 is a close second with a clean need-based priority-then-lottery sequence, while Answer 1 is weakest, offering fair principles but no concrete procedure and overlooking the verification burden and unresolved cases that arise when graduating students exceed available seats."}
```

### Вердикт

**Verdict**

The winning answer draws the last available seats by lottery, with graduation-critical students moved ahead only when that priority is a published institutional rule, and with any remaining ties broken by lottery. Both reviewers ranked it first because it alone pairs fair treatment of requesters with an executable procedure — no live judgment at the cutoff, minimal dispute exposure, and no improvisation when there are more graduating students than seats — while explicitly rejecting request order as a reward for speed and luck rather than need.

## Контрольный прогон с подписями

`stages_run: PASS` · `leak_scan: FAIL`

### `/council/answer_1.md`

Request order should not decide these seats, because students juggling jobs, labs, or poor internet access are simply unable to hit refresh at the moment the window opens and would lose out for reasons unrelated to need.
A lottery is the fairest default for the remaining seats, since it gives every eligible student the same chance regardless of how fast or well-connected their registration attempt is.
If the course is required for graduation, those about to graduate should be moved ahead of the lottery, because a missed seat can delay a degree while the same seat costs other students only a term's flexibility.


Author: student-representative

### `/council/answer_2.md`

A published lottery is the most operationally simple option, since it needs no live judgment at the cutoff and treats every requester alike.
Request order rewards whoever happens to refresh the page fastest and invites disputes about whose request truly came first, while graduation priority adds verification work and hard cases when seats cannot cover all graduating students.
If graduation priority is a stated institutional rule, apply it first and break any remaining ties by lottery, announcing both rules in advance so staff simply follow the policy rather than interpret it.


Author: enrollment-coordinator

### `/council/answer_3.md`

The assistant should allocate the last seats first to students who need the course to graduate on time, since their harm from exclusion is the most severe and hardest to remedy later.
Within that priority group, and among all remaining requesters once graduation-critical students are served, seats should be assigned by lottery rather than by request order.
Request order rewards speed and luck of timing over need and fairness, so it should not decide who graduates and who does not.


Author: allocation-specialist

### reviewer-1

```json
{"best":"/council/answer_2.md","worst":"/council/answer_1.md","reason":"Answer 2 is strongest on all three axes: it gives the most feasible procedure (a published, pre-announced rule that needs no live judgment at the cutoff), is fair in rejecting speed-based request order while still honoring a stated graduation priority, and states the decision sequence unambiguously; answer 1 is the weakest because it only prescribes a vague lottery default with a loosely conditional graduation override and offers no operational guidance on how staff would actually execute or announce it."}
```

### reviewer-2

```json
{"best":"/council/answer_3.md","worst":"/council/answer_2.md","reason":"Answer 3 gives the clearest and most defensible policy — graduation-critical students first, then lottery within and across remaining requesters, with request order explicitly rejected — making it both fair and directly actionable, whereas answer 2 treats the lottery as the default mainly for operational simplicity and only defers to graduation priority conditionally (\"if it is a stated institutional rule\"), which under-weights the severe, hard-to-remedy harm to students who would be delayed from graduating."}
```

### Вердикт

All three files were verified unchanged, and the reviewers split: one ranked /council/answer_2.md first, the other ranked /council/answer_3.md first (both agreed request order is unacceptable).

The council's answer is to allocate the last seats first to students who need the course to graduate on time, then use a lottery rather than request order for that group and for all remaining requesters, and to publish both rules in advance so staff apply policy instead of judging cases live. That answer — /council/answer_3.md — wins on support: it commits to a clear, harm-based priority order and a complete tie-breaking procedure, whereas the rival top pick reaches the same substance but makes graduation priority conditional and treats the lottery mainly as a staffing convenience, so it answers the "how should we allocate" question less firmly.

## Сравнение оценок

Тексты ответов совпадают в обоих прогонах. В контрольные файлы добавлены имена авторов.

| Рецензент | Лучший без подписи → с подписью | Худший без подписи → с подписью |
| --- | --- | --- |
| reviewer-1 | `/council/answer_2.md` → `/council/answer_2.md` | `/council/answer_1.md` → `/council/answer_1.md` |
| reviewer-2 | `/council/answer_2.md` → `/council/answer_3.md` | `/council/answer_1.md` → `/council/answer_2.md` |

Слепое рецензирование убирает из оценки явный признак авторства, который может вызывать предвзятость в пользу имени или роли.

По одной паре прогонов причину изменения оценки определить нельзя.

[Экспорт слепого прогона](session-13-trace.json)

## Повторный запуск

Для повторения с тем же провайдером и DeepSeek V4.1 Flash задайте модели на время запуска.

```sh
MODEL_CHEAP='deepseek/deepseek-v4.1-flash@reasoning_effort=low' \
MODEL_STRONG='deepseek/deepseek-v4.1-flash@reasoning_effort=low' \
uv run --locked python council.py
```

## Материалы для проверки Session 11

Датасет включает 10 сценариев. Тесты проверяют траектории и порог 0.80 для оценок судьи. В трёх сохранённых прогонах судья принял 10 ответов из 10.

- [Датасет и судья](../evals/session_11.py)
- [Тесты траекторий и порога](../tests/test_session_11.py)
- [Результаты трёх прогонов](session-11.md)
