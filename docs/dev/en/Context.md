# Project Context

The purpose of scfile is to make STALCRAFT resources stored in proprietary formats available for use and research outside the game.
This involves extracting, decoding, converting and combining data from multiple sources.

In addition to software, the project provides technical documentation on game formats, game asset structure, and how game assets are accessed and processed. This documentation can be used independently to study STALCRAFT and develop third-party tools.

Access to game data through a public API and common output formats makes it possible to use existing software tools without implementing support for STALCRAFT formats in each of them. The scope of scfile functionality depends on which tasks require knowledge of game resource structure.

The project does not deal with game modification, conversion back to game formats or general-purpose resource editing. Reproducing game data processing mechanisms makes sense only to the extent needed to represent resources outside the game. Conversion between third-party formats unrelated to STALCRAFT resource processing is the domain of specialized tools.

Project scope may change as the project develops. Expanding the scope is a separate project decision. Significant changes in project scope are often associated with major updates.

Support for historical format versions makes it possible to work with resources from archived game builds. However, support for decoding a format does not mean it is available in every application operation. Supported sources are defined separately for each operation.

## Game Data Research

Game resource research has value in its own right and does not require an immediate practical goal. Decisions about publishing research results and extending library functionality are made on a case-by-case basis.

Game format specifications are based on reverse engineering and empirical data analysis. They reflect the current understanding of data structure and purpose, which may change as new information becomes available. Field and structure names in the implementation may also reflect unconfirmed interpretations.

A format may be included in a release with partial support. Being able to read a file does not mean that the purpose of all its data is known, that all data is extracted by the decoder or that it can be represented in an export. Limitations of decoding, export and availability of related resources are considered separately.

Preference is given to solutions based on established properties of game data. Heuristics are discouraged due to limited reliability, unpredictable results and maintenance complexity. If no reliable solution exists, functionality may be omitted.

## Game Client

STALCRAFT was originally developed on top of Minecraft. Over time, the game gained its own client, in which many inherited solutions were reworked or replaced. Knowledge of Minecraft internals still helps with STALCRAFT research by making it possible to identify similarities and form hypotheses about game data structure. Similarity does not imply compatibility.

## Game Resources

Game formats may have multiple versions with the same file extension. Different formats may share binary structures. Some formats without a dedicated extension are identified by known filenames.

A game resource may consist of multiple related files.
For example, model geometry, skeleton, animations, material definitions and textures may be stored separately.
Support for individual files does not necessarily mean that the entire game resource can be reconstructed.

Developing support for game resources involves research into relationships between their components and ways to represent them together outside the game.

Resource organization is described in [Game Assets](Game%20Assets.md). The purpose and relationships of game formats are described in [Game Formats](Game%20Formats.md).

## Architecture

The `scfile` library provides data decoding, transformation and export tools for the application and third-party software. The `scfile.app` application uses the library and implements CLI and GUI workflows, including source selection, batch processing, operation execution and presentation of results.

The public library API is the main interface for programmatic integration, and backward compatibility is considered when changing it. Components of `scfile.app` may also be used by third-party software, but do not provide the same compatibility guarantees and may change as the application develops.

Not every library API feature needs its own user interface.

Each decoder and encoder specializes in one file format. Handlers for related formats may share implementations of corresponding structures.

Decoding is a library feature in its own right, not just a step in preparing data for export. `Content` serves as an intermediate representation of extracted data (IR DTO), independent of the capabilities of a particular output format. When developing decoders, the data extracted should not be limited by the capabilities of existing encoders.

Source game data is taken as given. Decoding correctness is determined by conformity to the structure and established semantics of the source format.

Data transformation takes into account differences in how data can be represented in source and target formats. Source data is preserved without unnecessary transformations where possible. When transformation is necessary, data semantics are preserved within the capabilities of the target format.

Output formats are selected based on their ability to represent the same kind of data, limitations of existing export options, demand and maintenance cost.

Development tools in `tools` are intended for resource research, diagnostics, library audits and profiling. They are not included in the distributed user application.

Library and application terminology is described in [Glossary](Glossary.md).

## Project Development

Development is guided by the project author. Suggestions and external contributions are considered in the context of the project's overall concept and current priorities.

When extending functionality, its value to the project, demand and long-term maintenance cost are considered. Additional ways to solve already supported tasks are evaluated in light of the limitations of existing tools.

Ease of working with game resources can be a reason in its own right to develop the application further.

Design favors simple solutions with clear separation of responsibilities. Specialized components are preferred, and shared logic is separated where justified by the purpose and similarity of the data being processed.

Component maintainability is particularly relevant as game formats evolve and knowledge of their structure improves. Changes within the responsibility of one component should remain local where possible.

Performance is considered when designing and implementing components, especially for batch processing of resources.
