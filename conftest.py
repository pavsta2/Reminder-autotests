"""
Корневой conftest.py. Сам фреймворк фикстур живёт в fixtures/conftest.py —
подключаем его как плагин, чтобы структура репозитория (fixtures/ отдельно
от tests/) совпадала с Project Instructions, а pytest всё равно подхватывал
фикстуры/хуки из него для всех тестов в tests/.

НАЙДЕНО (2026-11-15): pytest автоматически подхватывает conftest.py только
из каталогов-ПРЕДКОВ собираемых тестовых файлов. `fixtures/` — сосед `tests/`,
а не предок, поэтому БЕЗ явного `pytest_plugins` ниже fixtures/conftest.py
НЕ ПОДХВАТЫВАЛСЯ ВООБЩЕ для тестов в tests/ui/.
"""

from __future__ import annotations

# Подключаем fixtures/conftest.py как плагин
pytest_plugins = ["fixtures.conftest"]
