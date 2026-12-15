# Навигация по проекту

🇬🇧 [English](README.md) | 🇷🇺 **Русский**

## Документация

### Документация проекта

- 📖 [Context](dev/ru/Context.md): назначение и границы проекта, принципы исследования игровых данных и разработки scfile.
- 📖 [Game Assets](dev/ru/Game%20Assets.md): организация и хранение игровых ресурсов, способы доступа к ним.
- 📖 [Game Formats](dev/ru/Game%20Formats.md): назначение игровых форматов, взаимосвязи между ними и особенности представления и экспорта данных.
- 📖 [Assets Catalog](dev/ru/Assets%20Catalog.md): расположение игровых ресурсов по предметным категориям.
- 📖 [Glossary](dev/ru/Glossary.md): терминология библиотеки, приложения и игровых данных.

### Публичная документация

Документация по использованию приложения и библиотеки опубликована на [Read the Docs](https://sc-file.readthedocs.io/).

- 📁 [`public/`](public/): исходники и конфигурация Sphinx.
  - 📁 [`locale/ru/LC_MESSAGES/`](public/locale/ru/LC_MESSAGES/): переводы на русский язык.
  - ⚙ [`conf.py`](public/conf.py): конфигурация Sphinx.
- 🐍 [`scripts/docs.py`](../scripts/docs.py): установка, просмотр, сборка и обновление переводов.

## Структура репозитория

- 📁 [`scfile/`](../scfile/): исходный код библиотеки и приложения.
  - 📁 [`core/`](../scfile/core/): базовые классы обработчиков форматов, декодеров и энкодеров, управление ресурсами.
  - 📁 [`content/`](../scfile/content/): промежуточное представление данных (`Content`).
  - 📁 [`io/`](../scfile/io/): структурированный ввод-вывод бинарных данных.
  - 📁 [`formats/`](../scfile/formats/): реализации файловых форматов, сгруппированные по форматам.
    - 🐍 [`registry.py`](../scfile/formats/registry.py): реестр обработчиков и путей конвертации.
  - 📁 [`convert/`](../scfile/convert/): операции конвертации, объединения анимаций и экспорта карт.
  - 📁 [`app/`](../scfile/app/): слой приложения, общий для CLI и GUI.
    - 📁 [`cli/`](../scfile/app/cli/): интерфейс командной строки.
      - 📁 [`cmd/`](../scfile/app/cli/cmd/): команды CLI.
    - 📁 [`gui/`](../scfile/app/gui/): графический интерфейс.
      - 📁 [`assets/`](../scfile/app/gui/assets/): графические ресурсы интерфейса.
      - 🐍 [`strings.py`](../scfile/app/gui/strings.py): локализация GUI.
      - 🐍 [`styles.py`](../scfile/app/gui/styles.py): стили интерфейса.
    - 📁 [`tasks/`](../scfile/app/tasks/): управление выполнением задач приложения.
    - 🐍 [`launcher.py`](../scfile/app/launcher.py): запуск приложения.
- 📁 [`docs/`](./): документация проекта и исходники read the docs.
- 📁 [`addons/`](../addons/): аддоны для сторонних приложений.
- 📁 [`tests/`](../tests/): тесты библиотеки, приложения и инструментов разработки.
  - 📁 [`assets/`](../tests/assets/): тестовые бинарные ресурсы.
- 📁 [`tools/`](../tools/): вспомогательные инструменты разработки.
  - 📁 [`assets/`](../tools/assets/): ресурсы инструментов.
  - 📁 [`cmd/`](../tools/cmd/): реализации команд.
  - 📁 [`configs/`](../tools/configs/): конфигурации инструментов.
- 📁 [`templates/`](../templates/): бинарные шаблоны игровых форматов для 010 Editor.
- 📁 [`scripts/`](../scripts/): вспомогательные скрипты обслуживания проекта.
  - 🐍 [`build.py`](../scripts/build.py): сборка приложения с помощью PyInstaller.
  - 📁 [`hooks/`](../scripts/hooks/): хуки PyInstaller.
  - ⚙ [`installer.iss`](../scripts/installer.iss): конфигурация установщика Inno Setup.
- 📁 [`assets/`](../assets/): графические ресурсы проекта.
- 📁 [`.github/workflows/`](../.github/workflows/): конфигурации CI/CD.
- ⚙ [`pyproject.toml`](../pyproject.toml): метаданные пакета, зависимости и конфигурация инструментов Python.
- 📖 [`README.md`](../README.md), 📖 [`README-RU.md`](../README-RU.md): описание проекта на английском и русском языках.

### Дополнительные материалы

- 📖 [Development Tools](../tools/README.md): использование инструментов разработки.
- 📖 [010 Editor Binary Templates](../templates/README.md): перечень, установка и использование бинарных шаблонов.
