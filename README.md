reminder-autotests
Автотесты (Python + Playwright + Pytest + Allure) для плагина
Reminder for Jira Cloud. Структура и правила — см. Project Instructions
проекта "UI Autotest Reminder Cloud" в claude.ai (там же — тестовые креды).
Структура
pages/                    Page Object (BasePage, LoginPage, IssuePage) и компоненты (pages/components/)
tests/ui/                 UI-тесты
config/                   Pydantic-конфиг, читает .env
fixtures/                 conftest.py с фикстурами (storage_state, Allure-вложения)
scripts/                  Разовые скрипты (генерация storage_state)
auth/                     Сохранённые сессии (storage_state) — не коммитится
allure-results/           Сырые результаты для Allure — не коммитится
requirements.in           Прямые зависимости (источник правды) — коммитится
requirements.txt          Автогенерируемый пин всех версий + хеши (pip-compile) — коммитится
.pre-commit-config.yaml   Конфиг git-хуков (проверки перед коммитом) — коммитится
Dockerfile / DOCKER.md    Запуск в официальном образе Playwright
Что делать коллегам после клонирования
Полный чек-лист первичной настройки на новой машине. Выполняется один раз.
# 1. Склонировать репозиторий
 git clone git@github.com:pavsta2/Reminder-autotests.git
 cd Reminder-autotests
 # 2. Создать и активировать виртуальное окружение
 python -m venv .venv
 source .venv/bin/activate          # Windows: .venv\Scripts\activate
 # 3. Установить зависимости (СТРОГО зафиксированные версии из requirements.txt)
 pip install -r requirements.txt
 # 4. Установить pre-commit и активировать хуки в этом клоне
 pip install pre-commit
 pre-commit install
 # 5. Создать .env в корне проекта (он в .gitignore, НЕ коммитится)
 #    Минимум: JIRA_HOST / JIRA_USER_EMAIL / JIRA_USER_PASSWORD
 #    Полный список переменных — config/settings.py и раздел
 #    "Дополнительные переменные .env" ниже.
 # 6. Поставить браузер (Вариант A или Вариант B — см. ниже)
 playwright install chromium
 # 7. Проверить, что всё работает
 pytest -v --alluredir=allure-results
Важно про шаг 4.`pre-commit install` прописывает хуки в `.git/hooks/`
ЛОКАЛЬНОГО клона. Сам каталог `.git/` не версионируется, поэтому даже
несмотря на то, что `.pre-commit-config.yaml` лежит в репозитории,
каждый разработчик обязан один раз выполнить `pre-commit install`
в своём клоне — иначе проверки перед коммитом просто не запустятся.
`pre-commit` пока не входит в `requirements.txt`, поэтому ставится
отдельной командой. Если хотите, чтобы он ставился вместе со всем
остальным — добавьте строку `pre-commit>=3.7` в `requirements.in`
и перекомпилируйте `requirements.txt` (см. раздел «Зависимости»).
Первый прогон `pre-commit` скачает и соберёт изолированные окружения для
хуков — это может занять минуту-две. Дальше работает быстро. Проверить
всё сразу по всем файлам, не дожидаясь коммита:
pre-commit run --all-files
Быстрый старт
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
`requirements.txt` генерируется `pip-compile` и содержит точные версии
всех зависимостей (включая транзитивные) и их SHA256-хеши — поэтому
`pip install -r requirements.txt` ставит ровно то же окружение, что и у
автора проекта, и падает при подмене пакета. Руками этот файл не
редактируется, см. раздел «Зависимости: `requirements.in` + `pip-tools`».
Создайте `.env` в корне проекта (он в `.gitignore`, не коммитится) и впишите
туда как минимум `JIRA_HOST` / `JIRA_USER_EMAIL` / `JIRA_USER_PASSWORD` —
полный список переменных и что каждая делает смотрите в
`config/settings.py` (там же docstring по каждому полю) и в разделе
"Дополнительные переменные .env" ниже.
Дальше браузер нужно поставить ОДНИМ из двух способов — выберите вариант
под вашу машину.
Вариант A — бандлованный браузер Playwright (по умолчанию)
playwright install chromium
Работает из коробки, если ваша ОС поддерживается текущей версией Playwright.
На macOS 12 (Monterey) и старее это упадёт с ошибкой вида
`Playwright does not support chromium on mac12` — Playwright требует
macOS 14 (Sonoma) или новее для своих браузеров. В этом случае — Вариант B
или Docker (`DOCKER.md`).
Вариант B — уже установленный в системе Google Chrome (`BROWSER_CHANNEL`)
Если `playwright install` не ставится (старая macOS) или просто не хотите
тянуть ещё один браузер — Playwright умеет водить уже стоящий в системе
Google Chrome вместо скачивания своего Chromium. `playwright install chromium`
в этом случае делать не нужно вообще.
Убедитесь, что на машине установлен обычный Google Chrome (не
Chromium для разработчиков, не Chrome for Testing) — `/Applications/Google Chrome.app`
на macOS. Playwright находит его автоматически по стандартному пути.
В `.env` укажите:
BROWSER=chromium
BROWSER_CHANNEL=chrome
(`BROWSER_CHANNEL` работает только вместе с `BROWSER=chromium` — канал
есть только у браузеров хромиумового семейства: `chrome`, `msedge`,
`chrome-beta`, `msedge-beta`, `msedge-dev`.)
Никаких дополнительных флагов в `pytest`/скриптах передавать не нужно —
`fixtures/conftest.py` и `scripts/generate_storage_state.py` уже читают
`BROWSER_CHANNEL` из `.env` и сами подставляют `channel=...` при запуске
браузера.
Ограничение: канал есть только у Chrome/Edge. Firefox и WebKit так
запустить нельзя — для кросс-браузерности на старой ОС см. `DOCKER.md`.
Проверить, что всё подхватилось:
python -c "from config.settings import get_settings; print(get_settings().browser_channel)"
должно напечатать `chrome`.
Зависимости: `requirements.in` + `pip-tools`
Проект использует двухфайловую схему, чтобы прогон был воспроизводимым
на любой машине и в CI:
`requirements.in` — источник правды. Только ПРЯМЫЕ зависимости с
минимально допустимыми версиями (`pytest>=7.4`, `playwright>=1.45`, ...).
редактируется руками.
`requirements.txt` — автогенерируемый «снимок»: точные версии всех
пакетов, включая транзитивные, плюс SHA256-хеши. Руками не править.
Первичная установка `pip-tools` (он уже входит в `requirements.txt`,
так что после `pip install -r requirements.txt` отдельно ставить не нужно):
pip install pip-tools
Повседневные команды
| Задача|Команда|
| ---|---|
| Добавить/изменить прямую зависимость|Правим  requirements.in , затем  pip-compile requirements.in --output-file=requirements.txt --generate-hashes|
| Обновить ВСЕ зависимости до максимально новых|pip-compile --upgrade requirements.in --output-file=requirements.txt --generate-hashes|
| Обновить только один пакет|pip-compile --upgrade-package pytest requirements.in --output-file=requirements.txt --generate-hashes|
| Поставить окружение у себя / в CI|pip install -r requirements.txt|
После любой перекомпиляции коммитим оба файла (`requirements.in` и
`requirements.txt`) одним коммитом.
Про warning «The following packages were not pinned: pip, setuptools»
В конце `requirements.txtpip-compile` пишет:
# WARNING: The following packages were not pinned, but pip requires them to be
# pinned when the requirements file includes hashes ...
# pip
# setuptools
Это нормально и не является ошибкой. `pip-tools` намеренно не пинует
базовые инструменты сборки (`pip`, `setuptools`) — обновление pip самим
pip в процессе установки может сломать окружение. Файл при этом полностью
рабочий, `pip install -r requirements.txt` отрабатывает корректно.
Если хочется убрать warning и запинить их тоже — добавьте `--allow-unsafe`:
pip-compile requirements.in --output-file=requirements.txt --generate-hashes --allow-unsafe
Если хеши не нужны (например, для быстрого локального эксперимента) —
можно сгенерировать файл без `--generate-hashes`, но в репозитории
принято держать вариант С хешами.
Python и Docker
Текущий `requirements.txt` скомпилирован под Python 3.11 (см. шапку
файла). Версия `playwright` в нём жёстко зафиксирована и должна совпадать
с тегом базового образа в `Dockerfile` — см. раздел Docker ниже.
pre-commit
В корне лежит `.pre-commit-config.yaml` — общий для всей команды набор
проверок, которые запускаются автоматически на `git commit`. Файл
версионируется, чтобы у всех были одинаковые правила и чтобы те же
проверки можно было переиспользовать в CI.
Активация (один раз на клон, см. чек-лист выше):
pip install pre-commit
pre-commit install
Полезные команды:
pre-commit run --all-files          # прогнать все хуки по всем файлам прямо сейчас
pre-commit autoupdate               # обновить rev хуков до свежих версий
pre-commit uninstall                # отключить хуки в этом клоне
git commit --no-verify              # разово пропустить проверки (лучше не злоупотреблять)
Если хук что-то изменил (например, `pip-compile` перегенерировал
`requirements.txt` или форматтер поправил код) — коммит прервётся. Это
ожидаемо: нужно добавить изменения в индекс и повторить коммит:
git add -u
git commit -m "..."
Среди прочего настроена проверка актуальности `requirements.txt`: если вы
поменяли `requirements.in`, но забыли перекомпилировать — коммит не пройдёт.
storage_state (сессия) — генерируется автоматически
Фикстура `_ensured_storage_state` в `fixtures/conftest.py` сама проверяет
перед прогоном, что `auth/user_state.json` существует и даёт авторизованную
сессию (открывает My reminders и смотрит, не редиректнуло ли на логин), и,
если нет — САМА логинится под обычным тестовым пользователем и сохраняет
свежий storage_state, тем же флоу, что и ручной скрипт ниже. Это происходит
один раз за весь прогон (фикстура session-scope), до того как остальные
тесты начнут создавать свои контексты, - поэтому отдельно руками запускать
ничего обычно не нужно.
Если Atlassian в этот момент запросит email-код подтверждения — он будет
запрошен точно так же, как при ручном запуске (через `input()`, либо
заранее заданную `EMAIL_OTP_CODE`), и ПЕРВЫЙ прогон после протухания сессии
может на этом шаге подождать интерактивного ввода — это ожидаемо, не
зависший тест.
Если автологин внутри pytest нежелателен (например, не хотите, чтобы прогон
сам открывал живой логин) — `SKIP_AUTO_LOGIN=1 pytest ...` отключит
автологин: при протухшей/отсутствующей сессии прогон просто упадёт с
понятной инструкцией вместо попытки залогиниться самостоятельно.
Ручной запуск (тот же флоу логина, что и внутри фикстуры — код общий,
см. `scripts/generate_storage_state.py`) остаётся рабочим и имеет смысл для
первого бутстрапа на чистой машине или если просто хочется обновить сессию
заранее, не запуская тесты:
python -m scripts.generate_storage_state
либо с кодом подтверждения заранее:
`EMAIL_OTP_CODE=ABC123 python -m scripts.generate_storage_state`.
Второй тестовый пользователь — без права на групповые ремайндеры
Для `test_groups_hidden_and_search_users_only_for_user_without_rights`
(REMCL-1076/1065, `tests/ui/test_reminder_recipients.py`) нужен ОТДЕЛЬНЫЙ
Jira-аккаунт без права "Ability to create reminders for groups or roles",
со своей, независимой от основного пользователя сессией
(`auth/user_without_group_reminder_permission_state.json`). Заводится так
же, как основной пользователь:
Впишите в свой `.env` его `JIRA_USER_WITHOUT_GROUP_REMINDER_PERMISSION_EMAIL`
и `_PASSWORD` (полное описание поля — в docstring `config/settings.py`) —
отображаемого имени (`..._DISPLAY_NAME`) для реального логина
недостаточно, оно только для сопоставления с тегом в UI.
Сессия регенерируется автоматически точно так же, как для основного
пользователя — фикстурой `user_without_group_reminder_permission_page` в
`fixtures/conftest.py`, по требованию, при первом тесте, которому она
нужна. Вручную, при желании получить сессию заранее:
python -m scripts.generate_storage_state --as=without_group_reminder_permission
Если email/пароль не заданы — тест honestly skip'ится (а не падает) с
понятной причиной.
Запуск тестов
pytest -v --alluredir=allure-results
Полезные флаги:
`--headed` — показать браузер (для отладки локаторов; с Вариантом B это
будет настоящее окно Google Chrome).
`-m "ui and smoke"` / `-m issue_panel` / `-m auth` / `-m recipients` / `-m message` —
фильтр по маркерам (см. список в `pytest.ini`).
`--reruns 2 --reruns-delay 1` — повтор нестабильных тестов.
`EMAIL_OTP_CODE=ABC123 pytest tests/ui/test_login.py` — тест, который явно
проверяет сам login flow (без storage_state); без кода, если он потребуется,
тест аккуратно скипается.
`--app-env=prod|stg|dev`  (по умолчанию  `prod` ) — какую инсталляцию аппа
Reminder искать в сайдбаре задачи. Нужно только на инстансах, где
одновременно установлено несколько окружений (подтверждено на
 `starshinov-pr.atlassian.net` , задача PKP-5: секции  "Reminder STG " /  "Reminder
DEV " /  "Reminder " рядом друг с другом) — на инстансах с единственной
инсталляцией (CPR1/REMCL на  `starshinov-release` ) флаг можно не указывать.
Пример:  `pytest --app-env=stg tests/ui/test_reminder_recipients.py` .
См.  `pages/components/reminder_panel.py`  (докстринг, п.6) про то, почему
STG/PROD нельзя было различить только по  `extension_id` .
`--issue-key=KEY`  (по умолчанию  `CPR1-10` ) — issue key задачи, на странице
которой тесты ищут секцию Reminder (используется, например, фикстурой
 `recipients_modal`  в  `test_reminder_recipients.py` ). Нужен, если гоняете
тесты на другом инстансе/задаче — обычно вместе с  `--app-env`  и
соответствующим  `JIRA_HOST`  в  `.env` . Пример:
 `pytest --issue-key=PKP-5 --app-env=stg tests/ui/test_reminder_recipients.py` .
Перезапуск упавших тестов (pytest-rerunfailures)
Проект использует плагин `pytest-rerunfailures` (уже зафиксирован в
`requirements.txt`) для автоматического перезапуска "мигающих" (flaky)
тестов. Это особенно полезно для UI-тестов, где возможны транзиентные
сбои: сетевые задержки, медленный отклик Jira Cloud, временные проблемы
с CDN Atlassian, гонки с ре-рендером React.
Базовые опции
`--reruns N` — количество перезапусков упавшего теста. Если тест упадёт,
pytest запустит его ещё N раз; если хотя бы один из перезапусков пройдёт
успешно — тест считается PASSED (с пометкой "flaky" в отчёте). Если все
N+1 попыток упали — тест считается FAILED.
`--reruns-delay N` — задержка в секундах между перезапусками. Полезна,
чтобы дать Jira/браузеру "остыть" после падения (например, закрыть
зависшие сессии, освободить ресурсы). Без задержки повторный запуск может
упасть по той же причине, что и первый.
Пример: 3 перезапуска с задержкой 2 секунды между ними:
pytest --reruns 3 --reruns-delay 2 --alluredir=allure-results
Фильтрация перезапусков по типу ошибки
Не все падения стоит перезапускать — assertion-ошибки (реальный баг в
коде/тесте) перезапускать бессмысленно, а транзиентные (timeout, network
error, element not found) — имеет смысл. Для этого есть два флага:
`--only-rerun REGEX` — перезапускать тест ТОЛЬКО если текст его ошибки
совпадает с регулярным выражением. Все остальные падения считаются
финальными FAILED.
`--rerun-except REGEX` — НЕ перезапускать тест, если текст его ошибки
совпадает с регулярным выражением. Все остальные падения перезапускаются.
Пример: перезапускать только при таймаутах и сетевых ошибках, но НЕ при
AssertionError (это реальный баг, перезапуск не поможет):
pytest --reruns 2 --reruns-delay 1 \
       --only-rerun "TimeoutError|net::ERR_|Element not found" \
       --alluredir=allure-results
Пример: перезапускать всё, КРОМЕ assertion-ошибок (они точно не flaky):
pytest --reruns 2 --reruns-delay 1 \
       --rerun-except "AssertionError|assert " \
       --alluredir=allure-results
Несколько `--only-rerun` / `--rerun-except` можно передавать несколько раз —
они объединяются через OR.
Сочетание с параллельным запуском (pytest-xdist)
`--reruns` полностью совместим с `-n auto` — каждый воркер xdist
независимо перезапускает свои упавшие тесты. Важно: при параллельном
запуске `--reruns-delay` работает PER WORKER (каждый воркер ждёт свою
задержку), а не глобально.
Пример: 4 воркера, 2 перезапуска, задержка 1 секунда:
pytest -n 4 --dist=loadscope --reruns 2 --reruns-delay 1 --alluredir=allure-results
Сочетание с фильтрацией по маркерам
Флаги `--reruns` работают после того, как pytest отфильтровал тесты по
маркерам — перезапускаются только те тесты, которые вообще попали в прогон.
Пример: перезапускать только UI-тесты без email-проверок (email-тесты и
так медленные, перезапускать их — удваивать время прогона зря):
pytest -m "ui and not email" --reruns 2 --reruns-delay 1 --alluredir=allure-results
Как перезапуски отражаются в Allure-отчёте
Каждый перезапуск — отдельный "step" в Allure-отчёте для этого теста. Если
тест упал 2 раза, а на 3-й прошёл — в Allure будут видны все 3 попытки с
их скриншотами/trace/логами, и итоговый статус теста — PASSED (с пометкой
"flaky"). Если все попытки упали — FAILED, и в отчёте будут все падения.
Это удобно для отладки: можно посмотреть, падал ли тест каждый раз по
одной и той же причине, или каждый раз по-разному.
Когда НЕ стоит злоупотреблять перезапусками
Локальная отладка конкретного теста (`pytest tests/ui/test_login.py::test_xxx -v`) —
перезапуск только маскирует проблему, лучше разобраться в причине.
Тесты с `@pytest.mark.email` — они и так долгие (ждут письмо по IMAP),
перезапуск удваивает/утраивает время прогона; flaky в них обычно связан
с реальной проблемой доставки, а не с транзиентным сбоем.
Тесты, которые создают реальные записи на инстансе (например,
`test_reminder_created_successfully_with_user_or_group_recipient`) — если
первый запуск упал ПОСЛЕ создания ремайндера, но ДО ассерта, перезапуск
создаст ВТОРОЙ ремайндер и может сломать последующие тесты, которые
считают количество записей в секции Reminder. Для таких тестов лучше
разобраться в причине падения, чем перезапускать.
Рекомендуемый дефолт для CI/локального прогона
Для обычного прогона всего набора — 2 перезапуска с задержкой 1 секунда,
исключая assertion-ошибки:
pytest --reruns 2 --reruns-delay 1 \
       --rerun-except "AssertionError" \
       --alluredir=allure-results
Для быстрого локального прогона (отладка) перезапуски обычно НЕ нужны —
добавляйте их только если видите, что тест реально flaky.
Основные полезные команды
Сводная таблица самых востребованных команд — для быстрого старта и
повседневной работы. Подробности по каждой — в соответствующих разделах
выше.
Первичная настройка (один раз на клон)
| Задача|Команда|
| ---|---|
| Склонировать репозиторий|`git clone git@github.com:pavsta2/Reminder-autotests.git && cd Reminder-autotests`|
| Создать и активировать venv|`python -m venv .venv && source .venv/bin/activate` (Windows: `.venv\Scripts\activate`)|
| Установить все зависимости|`pip install -r requirements.txt`|
| Установить и активировать pre-commit|`pip install pre-commit && pre-commit install`|
| Поставить бандлованный браузер|`playwright install chromium`|
| Создать .env|вручную, минимум `JIRA_HOST` / `JIRA_USER_EMAIL` / `JIRA_USER_PASSWORD`|
Запуск тестов
| Задача|Команда|
| ---|---|
| Полный прогон с Allure-отчётом|`pytest -v --alluredir=allure-results`|
| Показать браузер (headed)|`pytest --headed --alluredir=allure-results`|
| Только smoke-тесты|`pytest -m "ui and smoke" --alluredir=allure-results`|
| Только тесты конкретного компонента|`pytest -m recipients --alluredir=allure-results` (варианты: `issue_panel`, `auth`, `message`, `my_reminders`, `permissions`)|
| Исключить медленные email-тесты|`pytest -m "not email" --alluredir=allure-results`|
| С перезапуском flaky-тестов|`pytest --reruns 2 --reruns-delay 1 --alluredir=allure-results`|
| Перезапуск только при транзиентных ошибках|`pytest --reruns 2 --rerun-except "AssertionError" --alluredir=allure-results`|
| Параллельный запуск (4 воркера)|`pytest -n 4 --dist=loadscope --alluredir=allure-results`|
| Параллельно + перезапуск flaky|`pytest -n auto --dist=loadscope --reruns 2 --reruns-delay 1 --alluredir=allure-results`|
| На другом инстансе/задаче|`pytest --app-env=stg --issue-key=PKP-5 --alluredir=allure-results`|
| Конкретный тест|`pytest tests/ui/test_login.py::test_login_success -v`|
| Login flow с OTP-кодом|`EMAIL_OTP_CODE=ABC123 pytest tests/ui/test_login.py`|
| Отключить автологин в фикстуре|`SKIP_AUTO_LOGIN=1 pytest ...`|
Allure-отчёт
| Задача|Команда|
| ---|---|
| Открыть отчёт в браузере|`allure serve allure-results`|
| Сгенерировать статический HTML-отчёт|`allure generate allure-results -o allure-report --clean`|
| Очистить старые результаты|`rm -rf allure-results/*`|
pre-commit и зависимости
| Задача|Команда|
| ---|---|
| Прогнать все хуки по всем файлам|`pre-commit run --all-files`|
| Обновить версии хуков|`pre-commit autoupdate`|
| Отключить хуки в клоне|`pre-commit uninstall`|
| Разово пропустить хуки при коммите|`git commit --no-verify -m "..."`|
| Добавить/изменить прямую зависимость|править `requirements.in`, затем `pip-compile requirements.in --output-file=requirements.txt --generate-hashes`|
| Обновить ВСЕ зависимости|`pip-compile --upgrade requirements.in --output-file=requirements.txt --generate-hashes`|
| Обновить один пакет|`pip-compile --upgrade-package pytest requirements.in --output-file=requirements.txt --generate-hashes`|
| Переустановить окружение с нуля|`pip install -r requirements.txt`|
Разовые скрипты
| Задача|Команда|
| ---|---|
| Сгенерировать storage_state вручную|`python -m scripts.generate_storage_state`|
| С OTP-кодом заранее|`EMAIL_OTP_CODE=ABC123 python -m scripts.generate_storage_state`|
| Storage_state для второго пользователя|`python -m scripts.generate_storage_state --as=without_group_reminder_permission`|
| Диагностика почтового ящика (последние 15 минут)|`python -m scripts.debug_mail_subjects --minutes 15`|
| Диагностика: список папок на сервере|`python -m scripts.debug_mail_subjects --list-folders`|
| Диагностика: конкретная папка|`python -m scripts.debug_mail_subjects --folder INBOX --minutes 60`|
Docker
| Задача|Команда|
| ---|---|
| Собрать образ|`docker build -t reminder-autotests .`|
| Запустить прогон в контейнере|`docker run --rm --env-file .env -v "$(pwd)/allure-results:/app/allure-results" reminder-autotests`|
| Запустить с конкретными тестами|`docker run --rm --env-file .env -v "$(pwd)/allure-results:/app/allure-results" reminder-autotests pytest -m "not email"`|
Отчёт:
allure serve allure-results
Дополнительные переменные .env (опциональные тестовые данные)
Часть тестов на конкретные данные тестового инстанса, которых по умолчанию
может не быть — без них соответствующий тест honestly skip'ится, а не
падает неожиданно. Впишите нужные переменные в свой `.env` (полное описание
каждого поля — в docstring `config/settings.py`):
`JIRA_USER_DISPLAY_NAME` — отображаемое имя обычного тестового
пользователя (REMCL-1063/2852, ветка `recipient_name="creator"` в
`test_reminder_created_successfully_with_user_or_group_recipient`).
`JIRA_TEST_GROUP_NAMES` — список РЕАЛЬНО существующих на инстансе групп
через запятую, минимум 3 (например: `site-admins,jira-software-users,confluence-users`) —
нужен multi-group кейсу (REMCL-2856) того же теста. "Watchers" для этого
не подходит: это единственная ЗАКРЕПЛЁННАЯ первой опция секции Groups
(не зависит от тестовых данных), а тут нужны минимум ДВЕ РАЗНЫЕ обычные
группы, которые ищутся через `search()`, как и любое другое не
закреплённое имя.
`JIRA_USER_WITHOUT_GROUP_REMINDER_PERMISSION_EMAIL`  /  `_PASSWORD`  /
 `_DISPLAY_NAME`  — второй тестовый пользователь без права  "Ability to
create reminders for groups or roles " (REMCL-1076/1065). EMAIL/PASSWORD
нужны для реального логина под ним (своя, отдельная  `storage_state` -
сессия — см.  "Второй тестовый пользователь " выше); без них
 `test_groups_hidden_and_search_users_only_for_user_without_rights` 
honestly skip'ится.  `_DISPLAY_NAME`  сам по себе пока нигде не
используется (задел на будущее — если понадобится сверять отображаемое
имя в UI, как уже сделано для основного пользователя).
`JIRA_USERS_WITHOUT_ISSUE_ACCESS_DISPLAY_NAMES` — отображаемые имена
РЕАЛЬНЫХ пользователей тестового инстанса БЕЗ доступа к тестовой
задаче, через запятую, минимум 4 (REMCL-2736, тест
`test_reminder_not_created_for_user_without_issue_access`). В отличие
от пользователя без права на группы выше, ОТДЕЛЬНАЯ `storage_state`-
сессия тут НЕ нужна — это не тот, под кем логинится тест, а просто ещё
один recipient, выбираемый обычным тестовым пользователем в поле
Recipients. Без минимум 4 имён тест honestly skip'ится.
`MAIL_IMAP_HOST`  /  `MAIL_IMAP_PORT`  (дефолт  `993` ) /  `MAIL_IMAP_LOGIN`  /
 `MAIL_IMAP_PASSWORD`  — доступ по IMAP к ящику ОБЫЧНОГО тестового
пользователя (обычно тот же email, что и  `JIRA_USER_EMAIL` ), используется
ДВАЖДЫ: (1)  `scripts/generate_storage_state.py`  может читать оттуда код
подтверждения вместо  `EMAIL_OTP_CODE` /интерактивного ввода (задел на
будущее, пока не реализовано), и (2)  `utils/mail_client.py` 
( `MailClient` , фикстура  `mail_client`  в  `fixtures/conftest.py` ) —
РЕАЛЬНАЯ проверка факта отправки письма плагином Reminder для тестов с
меткой  `@pytest.mark.email` , например
 `test_single_reminder_when_recipient_selected_via_multiple_paths` 
(REMCL-1114). Подключение ТОЛЬКО на чтение ( `mark_seen=False` ) — тест не
помечает письма прочитанными и не удаляет их. У большинства почтовых
провайдеров (включая mail.ru/inbox.ru) для входа по IMAP из стороннего
приложения нужен отдельный П АРОЛЬ ПРИЛОЖЕНИЯ, а не обычный пароль от
аккаунта. Без всех трёх ( `HOST` / `LOGIN` / `PASSWORD` ) тесты с меткой
 `@pytest.mark.email` , которым нужна РЕАЛЬНАЯ проверка письма, honestly
skip'ятся (см.  `Settings.has_mail_imap_credentials` ).
`MAIL_WAIT_TIMEOUT_S` (дефолт `90`) / `MAIL_POLL_INTERVAL_S` (дефолт `5`)
— таймаут/интервал поллинга почты в `MailClient.wait_for_email`. Дефолт
подобран с запасом поверх наблюдаемого времени ДОСТАВКИ самого письма
(обычно до ~1 минуты) — НЕ включает время до наступления запланированного
момента самого ремайндера (тесты, которые сначала ждут это время, сами
увеличивают `timeout_s` на конкретный вызов, см.
`test_single_reminder_when_recipient_selected_via_multiple_paths`). Если на
практике письма идут дольше (или сервер реже проверяет просроченные
ремайндеры, чем предполагалось) — увеличьте.
`MAIL_IMAP_TIMEOUT_S` (дефолт `20`) — таймаут (сек) на КАЖДУЮ отдельную
сокет-операцию IMAP-соединения (connect/login/fetch/logout). ИСПРАВЛЕНО
(2026-11-19): без него тест на реальном прогоне либо зависал надолго
(у imaplib по умолчанию таймаут не задан — блокирует навсегда), либо
падал с `imaplib.IMAP4.abort: command: LOGOUT => socket error: EOF`
(частые login/logout подряд при поллинге — известный триггер
анти-абузных эвристик mail.ru/inbox.ru, обрывающих соединение). Теперь
такие транзиентные сбои соединения ловятся внутри `MailClient._search`
и просто считаются "эта попытка поллинга не удалась" — `wait_for_email`
повторяет попытку на следующей итерации, не роняя тест и не зависая.
Если `wait_for_email` всё же падает по таймауту, хотя письмо, на
первый взгляд, точно пришло — AssertionError (ДОБАВЛЕНО 2026-11-19)
сам приводит RAW-темы (через `repr()`) всех писем, реально лежащих в
INBOX за это окно времени, чтобы сразу было видно, то ли письма там
нет вообще (не та папка/ящик/рассинхронизация часов), то ли оно есть,
но с невидимым отличием в байтах (например, пробел вместо `+`). Не
дожидаясь полного таймаута (который для некоторых тестов — REMCL-1114
и т.п. — сознательно большой), то же самое можно посмотреть прямо
сейчас разовым скриптом:
python -m scripts.debug_mail_subjects --minutes 15
`JIRA_TEST_GROUP_CONTAINING_CREATOR` — имя РЕАЛЬНОЙ группы на тестовом
инстансе, членом которой ТОЧНО является обычный тестовый пользователь
(`JIRA_USER_EMAIL`). ИСПРАВЛЕНО (2026-11-19):
`test_single_reminder_when_recipient_selected_via_multiple_paths`
(REMCL-1114) больше НЕ использует эту переменную — см.
`MAIL_TEST_RECIPIENT_DISPLAY_NAME` / `JIRA_TEST_GROUP_CONTAINING_MAIL_RECIPIENT`
ниже. Оставлена на будущее для другого теста, которому важен именно
creator, а не IMAP-доступный получатель.
`MAIL_TEST_RECIPIENT_DISPLAY_NAME`  /  `JIRA_TEST_GROUP_CONTAINING_MAIL_RECIPIENT` 
— ДОБАВЛЕНО (2026-11-19, по живому прогону): отдельный
реальный пользователь тестового инстанса (НЕ обычный тестовый
пользователь, под которым логинится сам тест) и группа, точно  его
содержащая — нужны ТОЛЬКО для REMCL-1114 (дедупликация получателей:
тот же человек выбран и напрямую, и через группу — должно прийти ровно
одно письмо). Причина отдельной перем енной: изначально recipient'ом
выбирался сам creator ( `JIRA_USER_DISPLAY_NAME` ), но живым прогоном
выяснилось, что его почтовый ящик — не тот, что реально читается по
IMAP ( `MAIL_IMAP_LOGIN` , см. выше) — то есть  `MAIL_TEST_RECIPIENT_DISPLAY_NAME` 
должно быть отображаемым именем РОВНО того пользователя,
чей ящик указан в  `MAIL_IMAP_LOGIN` . ОТДЕЛЬНАЯ от  `JIRA_TEST_GROUP_NAMES`  /
 `JIRA_TEST_GROUP_CONTAINING_CREATOR`  группа: Reporter/Assignee/
Watchers тестовой задачи и произвольная группа из  `JIRA_TEST_GROUP_NAMES` 
для этой цели НЕ подходят — если такая группа содержит ещё
кого-то кроме нужного получателя, тест реально отправит письмо
посторонним людям. Без обеих переменных
 `test_single_reminder_when_recipient_selected_via_multiple_paths` 
honestly skip'ится.
`JIRA_TEST_GROUPS_CONTAINING_MAIL_RECIPIENT`  — ДОБАВЛЕНО (2026-11-19,
по решению пользователя): список РЕАЛЬНЫХ групп через запятую (до 5,
см. ниже), в КАЖДУЮ из которых явно добавлен  `MAIL_TEST_RECIPIENT_DISPLAY_NAME` 
— нужен для REMCL-1118 ( `test_group_recipient_reminder_delivered_to_known_member` ),
который при выборе recipient'ом каждой из
этих групп реально проверяет по IMAP, что письмо дошло ДО ЭТОГО
известного участника (РОВНО одно письмо). Это пересматривает более
ранн ее решение (2026-11-18) — раньше тест только создавал ремайндер и
honestly SKIPPED'ился без проверки доставки, т.к. группа могла
содержать людей, чьи ящики нам недоступны; теперь,  когда известный
пользователь явно состоит во ВСЕХ этих группах, автоматическая
проверка стала возможна. ЧЕСТНАЯ ОГОВОРКА: это проверяет доставку
ДО ЭТОГО ОДНОГО известного участник а, а не до ВСЕХ участников группы —
ящики остальных участников нам всё так же недоступны. Параметризован
как  `group1` .. `group5`  (до 5 групп за один прогон, каждая — свой
независимый  `PASSED` / `FAILED` / `SKIPPED`  в Allure); если групп меньше —
лишние индексы honestly skip'ятся, пример:
 `JIRA_TEST_GROUPS_CONTAINING_MAIL_RECIPIENT=group-a,group-b` .
Docker (альтернатива — не нужен Google Chrome / нужна кросс-браузерность)
См. `DOCKER.md` — официальный образ Playwright с предустановленными
браузерами, версия macOS хоста роли не играет.
Версия базового образа ОБЯЗАНА совпадать с версией `playwright` из
`requirements.txt` (она там запинена `pip-compile`). Проверить:
grep "^playwright==" requirements.txt
Сейчас там `playwright==1.65.2`, значит в `Dockerfile`:
FROM mcr.microsoft.com/playwright/python:v1.65.2-noble
После каждой перекомпиляции `requirements.txt` с обновлением Playwright
тег образа нужно поправить вручную, иначе драйвер Playwright из pip и
браузеры из образа разойдутся по версиям.
Сборка и запуск:
docker build -t reminder-autotests .
docker run --rm \
  --env-file .env \
  -v "$(pwd)/allure-results:/app/allure-results" \
  reminder-autotests
`.env` и `auth/` внутрь образа НЕ запекаются (исключены через
`.dockerignore`) — креды передаются только при запуске через `--env-file`.
Известные ограничения / технические риски
Поле  Message  ( `pages/components/message_editor.py` , тесты —
 `tests/ui/test_reminder_message.py` ) — редактор  Quill  (тема snow),
разметка подтверждена DOM-снимком реальной формы 2026-11-20: редактор
 `div.ql-editor[role="textbox"]` , связан с  `<label id="reminder-message-label">` 
через  `aria-labelledby` , placeholder — атрибут  `data-placeholder` 
(виден, пока у редактора класс  `ql-blank` ). Риски:
кнопки toolbar — `<button class="ql-bold">` и т.п. без aria-label,
локаторы по классам Quill. Стоит попросить разработчиков добавить
aria-label ("Bold", "Italic", ...);
Enter в поле Message сабмитит форму — многострочный ввод и
списки из нескольких пунктов пока не автоматизированы;
фактический placeholder ("A short reminder message (max. 255 symbols)")
расходится с текстом в REMCL-1257/1030 (с "optional, ") — тест
проверяет текст из кейса и ожидаемо красный до решения по расхождению;
тесты, которые сохраняют ремайндер (charset, 255 символов, XSS),
оставляют на инстансе по одному ремайндеру с уникальным текстом за
прогон — метода удаления пока нет.
Точный локатор/текст кнопки отказа от предложения включить 2FA не
подтверждён вживую (диалог не появился в сессии разведки локаторов) —
см. docstring в `pages/login_page.py`.
Локаторы содержимого внутри iframe секции Reminder ( `pages/components/reminder_panel.py` )
определены по скриншоту, а не по accessibility tree (инструмент разведки
не читает cross-origin iframe) — стоит перепроверить первым реальным
прогоном и поправить при расхождении . Подтверждено живым прогоном через
built-in browser: у секции НЕТ  `role="region"`  (нет aria-label/aria-labelledby
у  `<section>` ), контейнер нужно искать как  `ancestor::section`  заголовка,
а Forge-iframe с содержимым — не потомок  `<section>` , а отдельный элемент
в DOM, найденный по  `title="Embedded app content for {extension_id}"` 
( `extension_id`  — из  `data-testid`  секции). Тоггл сворачивания на тестовом
инстансе по умолчанию уже в  `aria-expanded="true"`  —  `expand()`  это
учитывает.
Модалка  "New reminder " ( `pages/components/reminder_modal.py` ) — её корневой
контейнер подтверждён как  `role="dialog"` , и фрейм внутри него ищется
через  `dialog.frame_locator("iframe")` , а НЕ по  `title` /extension_id, как
у  `ReminderPanel` : на странице одновременно может существовать iframe
панели и iframe модалки с одним и тем же  `title` , поэтому матчинг по
title для модалки ненадёжен (может схватить не ту рамку), а scoping через
 `role="dialog"`  однозначен.
Поле Recipients в модалке (то же `reminder_modal.py`) — живым прогоном
подтверждены точные тексты (placeholder, tooltip, ошибка валидации,
"No recipients found", секции "Users"/"Groups" в выпадающем списке) и
поведение (toggle/dedup при повторном выборе, case-insensitive поиск,
очистка через кнопку "×" надёжнее посимвольного `Backspace` в
cross-origin iframe). Остаются неподтверждённые accessibility-tree риски:
Точные `role`/accessible name кнопки "очистить всё" и кнопок удаления
отдельных тегов-получателей подтверждены только визуально/функционально
(клик работает), не через чтение accessibility tree внутри iframe —
инструмент разведки их не видит так же, как и у `ReminderPanel`.
Локатор иконки тултипа (`xpath=following-sibling::*[last()]` у метки
"Recipients") подтверждён только синтетической mock-страницей
(`_manual_sanity_check.py`, не часть тестового набора) — реальный
порядок соседних элементов в DOM настоящей Jira-страницы этим не
подтверждён, проверить при первом реальном прогоне.
Секция "Roles" (проектные роли) в выпадающем списке Recipients НЕ
появилась на тестовом инстансе для проекта CPR1 под тестовым
пользователем — скорее всего зависит от прав (Permissions) или от
того, что в проекте не настроены роли с нужными правами. Кейсы,
завязанные на Roles (REMCL-1078/1091/1095/1096), оставлены как
`pytest.mark.skip` до уточнения.
Порядок результатов поиска/списка получателей — НЕ алфавитный (кейсы,
предполагавшие алфавитную сортировку, пропущены как противоречащие
наблюдаемому поведению — см. причины skip в`tests/ui/test_reminder_recipients.py`).
Поле  Date  & time  в модалке ( `reminder_modal.py` , п.13 докстринга
модуля; добавлено 2026-11-18 для REMCL-1114/1118) — живым просмотром
через built-in browser подтверждено ПОВЕДЕНИЕ: поле НЕ редактируется
свободным вводом текста  с клавиатуры, значение меняется ТОЛЬКО кликами
по открывающемуся попапу (сетка календаря + два скроллируемых списка
часов/минут), причём минуты доступны ТОЛЬКО с шагом 5 (00, 05, 1 0, ..., 55)
— произвольную минуту выставить нельзя. Поэтому тесты, которым нужно
 "ремайндер через N минут ", сначала округляют целевое время вверх до
ближайших 5 минут ( `utils/time_helpers.round_up_to_next_five_minutes` ).
Конкретные  `role` /accessible name локаторов внутри попапа (ячейки
календаря, пункты списков часов/минут) — УГАДАНЫ по типичным ARIA-
паттернам, НЕ подтверждены через accessibility tree (инструмент  разведки
не видит содержимое cross-origin iframe модалки) — обязательно
перепроверить первым реальным прогоном, особенно пересечение текстов
 "00 "/ "05 "/ "10 "/ "15 "/ "20 " между списками часов и минут (см. ТЕХНИЧЕСКИЙ
РИСК в п.13 докстринга  `reminder_modal.py` ).
`utils/mail_client.py`  ( `MailClient` ) ищет совпадение текста И в теме, И
в теле письма (на случай, если плагин кладёт текст Message не в тему) —
НЕ подтверждено вживую, какое поле реально используется; также
неизвест но, сколько времени плагин ждёт ПОСЛЕ наступления
запланированного момента ремайндера, прежде чем отправить письмо
( `_PLUGIN_SCHEDULE_POLL_BUFFER_S`  в  `tests/ui/test_reminder_recipients.py` 
— произвольный, неизмеренный запас). Оба риска снимаются только первым
реальным прогоном  `test_single_reminder_when_recipient_selected_via_multiple_paths` 
с реально заданными  `MAIL_IMAP_*`  /  `JIRA_TEST_GROUP_CONTAINING_CREATOR`  в  `.env` .
Ошибка "{Username} don't have permission to view the work item.
Unselect them to create reminder." под полем Recipients (REMCL-2736,
`reminder_modal.py` п.14, `ACCESS_ERROR_SUFFIX`) — текст/пунктуация
угаданы по формулировке самого RTM test-кейса, НЕ подтверждены вживую;
порядок перечисления имён при НЕСКОЛЬКИХ выбранных пользователях без
доступа тоже неизвестен — `test_reminder_not_created_for_user_without_issue_access`
поэтому проверяет только то, что каждое имя встречается
в тексте, без фиксации порядка. Снимается первым реальным прогоном с
реально заданными `JIRA_USERS_WITHOUT_ISSUE_ACCESS_DISPLAY_NAMES`.
Автологин внутри фикстуры  `_ensured_storage_state`  ( `fixtures/conftest.py` )
переиспользует тот же код, что и  `scripts/generate_storage_state.py` 
(функция  `login_and_save_storage_state` ), который уже подтверждён живыми
прогонами. Сама ветка  "сессия протухла/отсутствует -> нужно залогиниться
заново " внутри фикстуры механически проверена на синтетической
mock-странице (валидная/отсутствующая сессия,  `SKIP_AUTO_LOGIN=1` ), но
именно вызов живого автологина из pytest (а не из отдельного CLI-скрипта)
ещё не проверялся реальным прогоном с реально протухшей сессией — стоит
один раз осознанно прогнать  с удалённым/протухшим  `auth/user_state.json` 
и подтвердить, что OTP-запрос/отказ от 2FA внутри фикстуры проходят так
же, как и в самостоятельном скрипте.

## 🛠️ Автоматизация через Makefile

Для удобства запуска тестов используется `Makefile`. Список всех команд:
\`\`\`bash
make help
\`\`\`

Основные сценарии:

| Команда | Что делает |
|---|---|
| `make test` | Быстрый прогон без email-тестов |
| `make test-allure` | Прогон + генерация Allure-отчёта |
| `make test-junit` | Прогон + генерация JUnit XML |
| `make test-rtm` | **Полный цикл**: тесты → Allure + JUnit → загрузка в Deviniti RTM → просмотр отчёта |
| `make allure-serve` | Открыть существующий Allure-отчёт |
| `make check-env` | Проверить, что `.env` настроен |
| `make clean` | Очистить временные файлы |

### Передача параметров

\`\`\`bash
# Запустить только email-тесты
make test MARKER=email

# Запустить только UI-тесты
make test MARKER=ui
\`\`\`

### Windows

На Windows используй `make.bat` или `make.ps1` (см. документацию в `Makefile`).