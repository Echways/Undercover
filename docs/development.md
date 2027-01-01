# Разработка

Нужны Python 3.13 или 3.14 и Poetry 2.1+. Из корня репозитория выполните следующие команды.

```sh
poetry install
poetry check --lock
poetry run ruff check .
poetry run ruff format --check .
poetry run mypy
poetry run pytest -m "not integration"
```

Полный прогон требует доступного Docker. Testcontainers создаёт отдельные PostgreSQL и Redis. Проверьте, что интеграционные тесты не пропущены.

```sh
poetry run pytest -rs --cov --cov-report=xml
poetry run python .github/scripts/coverage_gate.py --min-line 90 --min-branch 85 coverage.xml
```

Для запуска вне Docker задайте в `.env` адреса доступных с хоста PostgreSQL и Redis и выполните `poetry run undercover-bot`. Стандартный Compose не публикует порты баз на хост. Для запуска всего стека используйте [инструкцию в README](../README.md).

## Карта проекта

| Каталог | Назначение |
| --- | --- |
| `src/undercover/bot` | Диспетчер, обработчики Telegram, диалоги, таймеры и блокировки |
| `src/undercover/game` | Правила, состояния, голосование и статистика |
| `src/undercover/db` | Модели SQLAlchemy, репозитории и миграции Alembic |
| `src/undercover/redis` | Ключи и сериализация состояния сессий |
| `src/undercover/media`, `texts` | Рендеринг карточек и тексты интерфейса |
| `tests` | Тесты, имитация Telegram и сценарии партий |
| `deploy` | Сборка контейнера и пример словаря |
| `tools` | Подготовка и предпросмотр карточек |
| `.github` | CI, проверка покрытия и обновление зависимостей |

Точка входа `undercover.main` проверяет подключения и обновляет схему перед запуском polling. Настройки Alembic лежат в `pyproject.toml`. После изменений моделей проверьте миграции на тестовой базе через `poetry run alembic upgrade head` и `poetry run alembic check`.

Для предпросмотра выполните `poetry run python tools/card_preview.py`. Сгенерированные файлы попадут в `docs/preview` и не войдут в Git.

## Интерфейс Telegram

В `bot/rich.py` общий обработчик запросов преобразует текст, фотографии и клавиатуры в [Rich Messages](https://core.telegram.org/bots/api#sendrichmessage). Редактирование использует `editMessageText` с полем `rich_message`. Имена и названия категорий передаются строками внутри блоков. Ручное экранирование HTML не требуется.

Кнопки сохраняют исходные `callback_data`. Зелёный цвет отмечает подтверждение или выбор, красный предупреждает об отмене или завершении. Для обновлений таймера бот хранит идентификатор фотографии в Redis. У старых карточек без этого поля по-прежнему обновляется подпись. Всплывающие уведомления Telegram принимают только текст.

После изменения экранов проверьте `poetry run pytest tests/test_rich.py`. В тестовом чате пройдите набор игроков, смену состава и повторную партию. Убедитесь, что после обновления таймера фотография остаётся на месте, а кнопки завершённого хода исчезают.
