Ниже — короткая инструкция по шагам для фронтенда. Основа: базовый URL http://<host>:8000/api.

Общие принципы
Все запросы — JSON, Content-Type: application/json.

Работа ведётся в контексте турнира tournament_id (обычно 1).

Последовательность:

создать спортсмена;

создать заявку;

посев по заплывам;

ввод результатов;

расчёт дисциплины;

финализация и чтение личного/командного зачёта.

1. Спортсмены
Создать:

POST /athletes/

body:

first_name: string

last_name: string

team_id: int | null

sex: "M" | "F" | null

birth_year: int

ответ: id, age_group_id, остальные поля.

Список:

GET /athletes/ — список всех спортсменов.

2. Заявки (entries)
Создать заявку в дисциплину турнира:

POST /tournaments/{tournament_id}/entries/

body:

athlete_id: int

discipline_id: int

heat_id: int | null (обычно не задаётся)

lane: int | null (обычно не задаётся)

age_group_id вычисляется автоматически по возрасту спортсмена.

ответ: id (entry_id), tournament_id, athlete_id, discipline_id.

Список заявок турнира:

GET /tournaments/{tournament_id}/entries/.

3. Посев по заплывам и дорожкам
Распределить заявки по заплывам/дорожкам (одна дисциплина + возрастная группа):

POST /heats/discipline/{discipline_id}/seed

query:

tournament_id: int

age_group_id: int

lanes_per_heat: int (например, 6 или 8)

ответ:

heats: [{ heat_id, entries: [{ entry_id, heat_id, lane, athlete_id, athlete_name }] }].

Считать заплывы с результатами:

GET /tournaments/{tournament_id}/results/heats/{discipline_id}?age_group_id=...

ответ: по каждому heat: entry_id, lane, athlete_name, time_ms, status, points.

4. Ввод/правка результатов
Ручной ввод/обновление результата по заявке:

POST /tournaments/{tournament_id}/results/manual

body:

entry_id: int

raw_time: "MM:SS:ms" | null (например, "00:35:80", null для DQ/DNF/DNS)

status: "ok" | "dq" | "dnf" | "dns"

поведение:

если результат для entry_id есть — обновится;

если нет — создастся.

5. Расчёт дисциплины и просмотр протокола
Пересчёт мест и очков в дисциплине:

POST /tournaments/{tournament_id}/results/calculate/discipline/{discipline_id}?age_group_id=...&is_relay=false

пересчитывает place и points для всех результатов ok с временем.

Протокол дисциплины:

GET /tournaments/{tournament_id}/results/discipline/{discipline_id}?age_group_id=...

ответ:

discipline_name, age_group,

results: [{ id, athlete_name, time_ms, status, place, points }].

6. Личный и командный зачёт, финализация
Пересчёт личного зачёта для конкретного спортсмена (опционально):

POST /tournaments/{tournament_id}/results/calculate/personal/{athlete_id}

ответ: total_points, disciplines_completed.

Пересчёт командного зачёта для команды (опционально):

POST /tournaments/{tournament_id}/results/calculate/team/{team_id}

ответ: total_points.

Финализация турнира (запись итоговых standings в БД):

POST /tournaments/{tournament_id}/results/actions/finalize

агрегирует очки по всем дисциплинам, считает личный и командный итог, проставляет места.

Личный итог по турниру:

GET /tournaments/{tournament_id}/results/standings/personal

ответ:

standings: [{ athlete_id, athlete_name, points, place, completed_disciplines, dnf_count, dq_count, dns_count }].

Командный итог по турниру:

GET /tournaments/{tournament_id}/results/standings/team

ответ:

standings: [{ team_id, team_name, points, place }].

Рекомендуемый сценарий для фронта
Для одного турнира и дисциплины:

Создать всех спортсменов (POST /athletes/).

Создать заявки (POST /tournaments/{tid}/entries/).

Вызвать посев (POST /heats/discipline/{did}/seed?...).

Получить список заплывов с ФИО и entry_id (GET /.../results/heats/{did}) и по ним делать ввод результатов (POST /.../results/manual).

После окончания дистанции вызвать расчёт дисциплины (POST /.../calculate/discipline/{did}).

В конце сессии/турнира вызвать финализацию (POST /.../actions/finalize) и читать личный/командный зачёт (GET /.../standings/personal, GET /.../standings/team).