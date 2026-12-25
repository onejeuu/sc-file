# Project Navigation

🇬🇧 **English** | 🇷🇺 [Русский](README-RU.md)

## Documentation

### Project Documentation

Describes game data and development principles. It can be used for independent game research and the development of custom tools.

- 📖 [Context](dev/en/Context.md): project purpose and scope, principles of game data research and scfile development
- 📖 [Assets Catalog](dev/en/Assets%20Catalog.md): game resource locations by category.
- 📖 [Game Assets](dev/en/Game%20Assets.md): organisation and storage of game resources, and how they are accessed.
- 📖 [Game Formats](dev/en/Game%20Formats.md): purpose of game formats, relationships between them, and specifics of data representation and export.
- 📖 [Glossary](dev/en/Glossary.md): library, application and game data terminology.

### Public Documentation

Intended for application and library users. It is published on [Read the Docs](https://sc-file.readthedocs.io/).

- 📁 [`public/`](public/): Sphinx sources and configuration.
  - 📁 [`locale/ru/LC_MESSAGES/`](public/locale/ru/LC_MESSAGES/): Russian translations.
  - ⚙ [`conf.py`](public/conf.py): Sphinx configuration.
- 🐍 [`scripts/docs.py`](../scripts/docs.py): install, preview, build and translation commands.

## Repository Structure

- 📁 [`scfile/`](../scfile/): library and application source code.
  - 📁 [`core/`](../scfile/core/): base abstractions and shared mechanisms for handling file formats.
  - 📁 [`content/`](../scfile/content/): intermediate data representation (`Content`).
  - 📁 [`io/`](../scfile/io/): structured binary I/O.
  - 📁 [`formats/`](../scfile/formats/): file format implementations grouped by format.
    - 🐍 [`registry.py`](../scfile/formats/registry.py): registry of handlers and conversion routes.
  - 📁 [`convert/`](../scfile/convert/): implementation of data transformation workflows.
  - 📁 [`app/`](../scfile/app/): application layer shared by CLI and GUI.
    - 📁 [`cli/`](../scfile/app/cli/): command-line interface.
      - 📁 [`cmd/`](../scfile/app/cli/cmd/): CLI commands.
    - 📁 [`gui/`](../scfile/app/gui/): graphical user interface.
      - 📁 [`assets/`](../scfile/app/gui/assets/): interface graphics.
      - 🐍 [`strings.py`](../scfile/app/gui/strings.py): GUI localization.
      - 🐍 [`styles.py`](../scfile/app/gui/styles.py): interface styles.
    - 📁 [`tasks/`](../scfile/app/tasks/): application task execution.
    - 🐍 [`launcher.py`](../scfile/app/launcher.py): application startup.
- 📁 [`docs/`](./): project documentation and Read the Docs source files.
- 📁 [`addons/`](../addons/): add-ons for external applications.
- 📁 [`tests/`](../tests/): tests for the library, application and development tools.
  - 📁 [`assets/`](../tests/assets/): binary test assets.
- 📁 [`tools/`](../tools/): development tools.
  - 📁 [`assets/`](../tools/assets/): tool assets.
  - 📁 [`cmd/`](../tools/cmd/): command implementations.
  - 📁 [`configs/`](../tools/configs/): tool configurations.
- 📁 [`templates/`](../templates/): binary templates for game formats (010 Editor).
- 📁 [`scripts/`](../scripts/): project maintenance scripts.
  - 🐍 [`build.py`](../scripts/build.py): application build with PyInstaller.
  - 📁 [`hooks/`](../scripts/hooks/): PyInstaller hooks.
  - ⚙ [`installer.iss`](../scripts/installer.iss): Inno Setup installer configuration.
- 📁 [`assets/`](../assets/): project graphics.
- 📁 [`.github/workflows/`](../.github/workflows/): CI/CD configurations.
- ⚙ [`pyproject.toml`](../pyproject.toml): package metadata, dependencies and Python tool configuration.
- 📖 [`README.md`](../README.md), 📖 [`README-RU.md`](../README-RU.md): project description in English and Russian.

### Additional Materials

- 📖 [Development Tools](../tools/README.md): use of development tools.
- 📖 [010 Editor Binary Templates](../templates/README.md): list, installation and use of binary templates.
