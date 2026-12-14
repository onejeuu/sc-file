# Game Assets

Runtime contains game client files, game resources and data created while the game is running.
Paths are relative to the game root directory. Not all directories are necessarily present in every installation.

| Directory | Purpose |
| --- | --- |
| `modassets/` | Main game resources. The asset tree is located in `modassets/assets/`. |
| `bin_ru/` | RU client components and additional resources for this client. |
| `bin_global/` | GLOBAL client components and additional resources for this client. |
| `stalzone_rust/` | Native game client and its dependencies. |
| `assets/` | Executable client resources. |
| `map_cache/` | Java game location cache. |
| `session-cache/` | Rust game location cache. |
| `session-recordings/` | Rust game session recordings (`.srsession`). |
| `cache/` | Game UI image cache. |
| `config/` | Client configurations. |
| `logs/` | Client logs. |
| `crash-reports/` | Client crash reports. |
| `screenshots/` | Game screenshots. |

## VFS

The game uses a virtual file system (VFS) that separates the logical path of a resource from its physical location.
Resources from multiple sources are available through a single logical tree.

| Source | Location |
| --- | --- |
| Mod Assets | `modassets/assets/` |
| Patch Assets | `bin_<realm>/patchassets/assets/` |
| Asset Containers | `.xeon` files in `bundle/` |

Mod Assets contains the main game resource tree.
Patch Assets contains additional resources for the corresponding regional client.

Different sources may contain both unique resources and resources with identical relative paths.
Overrides apply to individual resources. If a resource is missing from one source, VFS may find it in another.

`.xeon` files are encrypted resource containers with an internal structure matching the common asset tree. Their contents are mounted in VFS and addressed in the same way as regular files. Containers store configurations, game object registries, material definitions and other sensitive game data with access restricted by encryption.

Container format and contents are described in more detail in [Game Formats](Game%20Formats.md).

## Asset Structure

Root subdirectories of the base `assets/` tree form namespaces.
A namespace may be present in multiple resource sources.

Logical resource addressing uses `ResourceLocation` in the form `<namespace>:<path>`, where `namespace` is the namespace and `path` is the relative path within it.
This identifier corresponds to `<namespace>/<path>` relative to `assets/`.

Within namespaces, resources are usually grouped by data type or purpose.
Known subdirectory names are listed below.

| Subdirectory | Contents |
| --- | --- |
| `models/` | Models, their textures and animations |
| `textures/` | Textures and images |
| `anim/`, `animations/`, `anims/` | Animations |
| `sound/` | Sound resources |
| `music/` | Music and voice-over |
| `stream/`, `streamrandom/` | Streaming audio resources |
| `banks/` | FMOD sound banks |
| `lang/` | Localization files |
| `subtitles/` | Subtitles |
| `particles/` | Particle effects |
| `fonts/` | Fonts |
| `video/` | Videos |

This list is not exhaustive. This organization is a convention, not a general VFS requirement. Resources may be located directly in the namespace root, in other subdirectories or at any nesting depth.

## Localization

Resource selection depends on the client's regional environment, jurisdiction and localization language.

| Category | Meaning | Examples |
| --- | --- | --- |
| Realm | Regional client environment | `ru`, `global` |
| Jurisdiction | Group of countries determined by country code | `cis`, `korea`, `china`, `japan` |
| Language | Current localization language | `ru`, `en`, `es`, `fr`, `ko` |

In addition to base resources, the `assets/` tree may contain localized and jurisdiction-specific variants.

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

The `_localized` and `_jurisdiction` directories contain resource trees for individual languages and jurisdictions respectively. Each tree follows the structure of the base asset tree and may contain both alternative and unique resources. Physical resource source and localization prefixes are not part of `ResourceLocation`.

Resource path variants are formed in the following order:

1. `_jurisdiction/<jurisdiction>/` (current jurisdiction variant).
2. `_localized/<language>/` (current language variant).
3. `_localized/ru/` (fallback localization language).
4. Base `assets/` tree.

## Maps

Maps of game locations are stored in the `pda` namespace as individual tiles in `.ol` format.
Each map has its own subdirectory, and tile position is determined by coordinates in the filename.

Resources for a single map are not necessarily located in one physical directory.
A map may be stored entirely in one asset tree or spread across multiple resource sources, including localized trees.

Additional trees may contain individual tiles of existing maps, replace them with localized variants or contain maps missing from the base tree.
Therefore, the contents of a single directory do not necessarily represent a complete map.
