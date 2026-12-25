# Project Context

scfile is intended for exploring STALCRAFT assets and using them outside the game. The library provides access to game data, while support for common output formats makes it possible to work with that data in third-party applications.

Technical documentation covers game formats, asset organisation and how the game processes its data. It has value beyond the library itself and can be used for independent game research and development of custom tools.

## Project Scope

The project focuses on game specific assets and tasks related to their use outside the game. Data processing that does not require knowledge of the game's internals is generally outside the project's scope.

The project does NOT aim to modify the game, convert assets back into game formats, provide universal resource editing or support arbitrary conversions between unrelated formats.

## Game Data Research

Researching game assets does not require an immediate practical purpose. Studying a format does not imply a commitment to publish the findings or implement library support. Decisions on these matters are made independently.

Game format specifications are based on reverse engineering and empirical analysis of actual game data. They reflect the current state of knowledge and may be refined as research progresses. Some interpretations remain unconfirmed, and names used in the implementation do not necessarily reflect established meanings or purposes.

Preference is given to solutions based on established properties of game data. The use of heuristics is strongly discouraged due to their limited reliability and maintenance complexity.

Format support may be incomplete. The level of understanding of a format, decoding completeness and export capabilities are considered separately. Reconstructing an asset may also depend on the availability of related data.

## Game Client

STALCRAFT originally started as a Minecraft server but gradually evolved into a standalone game over years of independent development. Inherited systems were progressively redesigned or replaced.

Its Minecraft origins can still be seen in world organisation, client architecture and game data structures. Understanding these aspects can be useful when researching the game.

## Game Assets

File extensions do not always identify formats unambiguously. Some files are identified by their names rather than extensions. Different formats may also share binary structures.

A game asset may consist of multiple files linked by their purpose and how the game processes them. Supporting individual formats may not be sufficient to make full use of such assets outside the game.

Support for legacy formats makes it possible to work with assets from archived game builds.

Resource organisation is described in [Game Assets](Game%20Assets.md). \
Format purpose and relationships are described in [Game Formats](Game%20Formats.md).

## Architecture

The project consists of a library (`scfile`) and an application (`scfile.app`). The library provides core functionality for working with game assets. The application builds on it to offer ready-to-use workflows through CLI and GUI.

The library's public API is intended for third-party integration and is developed with backward compatibility in mind. The application's internal interfaces may also be used by third-party software, but evolve independently of the public API and do not provide the same compatibility guarantees.

Application capabilities are determined by the purpose of its operations and do not necessarily cover all library functionality.

Each handler (`Decoder`/`Encoder`) specialises in one file format. Shared binary structures may be implemented once and reused by multiple handlers.

Decoding is an independent library capability. `Content` represents extracted data regardless of how it will be used. Decoding completeness must not be limited by the capabilities of existing encoders.

Decoding correctness is determined by conformance to the structure and established semantics of the source format. Transformations required by the target format belong to the export stage, not the decoder.

Game data and the systems that process it are closely related. Reconstructing an asset as it appears in-game therefore requires accounting for the client's actual processing logic. When an operation aims to produce an alternative representation of an asset, reproducing the client's logic is not required.

Project terminology is described in [Glossary](Glossary.md).

## Project Development

The project's direction is determined by its author. Suggestions and external contributions are considered in the context of the overall concept and current priorities.

The project scope may change over time. Expanding it requires a deliberate project decision.

New functionality is evaluated based on its practical value, demand and maintenance cost. Support for additional output formats also depends on their capabilities and the limitations of existing export methods.

Development favours simple, specialised components with clearly defined responsibilities. Changes required by newly discovered game format details or updated specifications should remain local whenever possible.

Performance is considered throughout design and implementation, particularly when processing large numbers of assets.
