# Game Assets

This document describes how STALCRAFT game assets are organised, where they are stored and how they are addressed logically. It explains the asset directory structure and the relationship between physical locations and logical paths.

Asset categories are listed in [Assets Catalog](Assets%20Catalog.md).
Formats and their relationships are described in [Game Formats](Game%20Formats.md).

## Runtime

Runtime contains game client files, game assets and data generated while the game is running.
Paths are relative to the game root directory. Not all directories are necessarily present in every installation.

| Directory             | Purpose                                                             |
| --------------------- | ------------------------------------------------------------------- |
| `modassets/`          | Main game assets. The asset tree is located in `modassets/assets/`. |
| `bin_ru/`             | RU client components and additional assets for this client.         |
| `bin_global/`         | GLOBAL client components and additional assets for this client.     |
| `stalzone_rust/`      | Native game client and its dependencies.                            |
| `map_cache/`          | Game location cache (Java client).                                  |
| `session-cache/`      | Game location cache (Rust client).                                  |
| `session-recordings/` | Game session recordings (Rust client).                              |
| `cache/`              | Game UI image cache.                                                |
| `config/`             | Client configuration.                                               |
| `logs/`               | Client logs.                                                        |
| `crash-reports/`      | Client crash reports.                                               |
| `screenshots/`        | Game screenshots.                                                   |

## VFS

The Virtual File System (VFS) combines assets from multiple sources into a single logical tree. A resource's logical path is independent of its physical location.

| Source            | Location                          |
| ----------------- | --------------------------------- |
| Mod Assets        | `modassets/assets/`               |
| Patch Assets      | `bin_<realm>/patchassets/assets/` |
| Bundle Containers | `.xeon` files in `bundle/`        |

Mod Assets contains the main game asset tree. Patch Assets contains additional assets for the corresponding regional client.

Sources may contain both unique assets and assets with the same relative paths. Overrides are resolved per asset, not for the tree as a whole.

`.xeon` files are encrypted asset containers. Their internal structure follows the general asset tree structure, so the assets they contain use the same logical addressing as regular files. Containers store configurations, game object registries, material definitions and other game data.

Container formats and their contents are described in more detail in [Game Formats](Game%20Formats.md).

## Asset Structure

Root subdirectories of the base `assets/` tree form namespaces.
The same namespace may exist in multiple asset sources.

`ResourceLocation` is used to address assets logically in the `<namespace>:<path>` format, where `namespace` identifies the namespace and `path` is the relative path within it.
This identifier corresponds to the `<namespace>/<path>` path relative to `assets/`.

Within namespaces, assets are often grouped by data type or purpose. The table lists known names for such subdirectories.

| Subdirectory                     | Contents                        |
| -------------------------------- | ------------------------------- |
| `models/`                        | Models, textures and animations |
| `textures/`                      | Textures and images             |
| `anim/`, `animations/`, `anims/` | Animations                      |
| `sound/`                         | Sound assets                    |
| `music/`                         | Music and voice recordings      |
| `stream/`, `streamrandom/`       | Streaming audio assets          |
| `banks/`                         | FMOD sound banks                |
| `lang/`                          | Localization files              |
| `subtitles/`                     | Subtitles                       |
| `particles/`                     | Particle effects                |
| `fonts/`                         | Fonts                           |
| `video/`                         | Video content                   |

This list is not exhaustive. Subdirectory names and nesting are not governed by universal VFS rules. Assets may be located in the namespace root, in other directories or at any nesting depth.

## Localization

Asset organisation takes into account the client's regional environment, jurisdiction and localization language.

| Category     | Description                              | Examples                         |
| ------------ | ---------------------------------------- | -------------------------------- |
| Realm        | Client's regional environment            | `ru`, `global`                   |
| Jurisdiction | Country group determined by country code | `cis`, `korea`, `china`, `japan` |
| Language     | Current localization language            | `ru`, `en`, `es`, `fr`, `ko`     |

In addition to the base `assets/` tree, localized and jurisdiction-specific asset variants are available.

```text
assets/
├── <namespace>/
│   └── ...
├── _localized/
│   └── <language>/
│       └── <namespace>/
│           └── ...
└── _jurisdiction/
    └── <jurisdiction>/
        └── <namespace>/
            └── ...
```

The `_localized` and `_jurisdiction` directories contain asset trees for specific languages and jurisdictions, respectively. Each tree mirrors the structure of the base asset tree and may contain alternative or unique assets. The physical source and localization prefixes are not part of `ResourceLocation`.

The following order is used when resolving asset paths:

1. `_jurisdiction/<jurisdiction>/` (variant for the current jurisdiction).
2. `_localized/<language>/` (variant for the current language).
3. `_localized/ru/` (fallback localization language).
4. Base `assets/` tree.
