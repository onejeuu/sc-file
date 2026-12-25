# Game Formats

[MCSA.bt]: ../../../templates/MCSA.bt
[MCAL.bt]: ../../../templates/MCAL.bt
[EFKMODEL.bt]: ../../../templates/EFKMODEL.bt
[OL.bt]: ../../../templates/OL.bt
[TEXARR.bt]: ../../../templates/TEXARR.bt
[MDAT.bt]: ../../../templates/MDAT.bt
[MDAT.CHUNK.bt]: ../../../templates/MDAT.CHUNK.bt
[MDAT.OBJECTS.bt]: ../../../templates/MDAT.OBJECTS.bt
[HASHMAP.bt]: ../../../templates/HASHMAP.bt
[TORRENT.bt]: ../../../templates/TORRENT.bt
[SIGN.bt]: ../../../templates/SIGN.bt
[PACK.bt]: ../../../templates/PACK.bt

## Models and Animations

### MC Formats

`MCSA` (`.mcsa`), `MCSB` (`.mcsb`), `MCVD` (`.mcvd`) and `MCAL` (`.mcal`) are related model and animation formats.

Model scenes are stored in `MCSA` and `MCSB`. Both `MCSB` and `MCVD` use the `MCSA` structure. `MCSB` also carries an RSA signature to prevent tampering. `.mcsa` files appear in older game builds but are no longer used in current assets. Other formats in this group still use `MCSA` structure.

`MCVD` stores collision (Trace) models and individual animation sets. `MCAL` contains animation libraries that can be shared across models with compatible skeletons. Its structure is different, but animation clips use the same representation as in `MCSA`.

Models contain geometry, skeletons and material names. Full material definitions are stored separately in `XEON` containers. Skeletons can exist without geometry, and animations can be stored either inside models or in separate files. Applying animations requires compatible skeletons and knowledge of how animation data is structured.

> **Binary templates:** [MCSA.bt], [MCAL.bt] \
> **Export:** `OBJ` (`.obj`) / `GLB` (`.glb`) / `FBX` (`.fbx`)

### EFKMODEL (`.efkmodel`)

Effekseer uses this format for animated models. Geometry is stored separately for each frame. The current decoder only extracts geometry from the first frame.

> **Binary template:** [EFKMODEL.bt]

## Applying Animations

Three mechanisms for applying animations have been identified:

- First-Person Retargeting (`Arms`): Weapon, item and hand geometry is attached to animation skeleton. Bones are matched by name, and animation skeleton is extended with bones from attached models when necessary.
- Blend Shape Retargeting (`Face`): Facial animation is transferred by matching `Morph Channels` with model `Blend Shapes`.
- Skeletal Animation Retargeting (`Body`): Animation is transferred to model skeleton by matching bones by index. Bone count and order must match.

> **Export:** `GLB` (`.glb`)

## Textures and Images

### OL (`.ol`)

Contains texel data in GPU-ready formats. Textures may contain multiple mipmap levels or represent cubemaps.

> **Binary template:** [OL.bt] \
> **Export:** `DDS` (`.dds`)

### MIC (`.mic`)

Contains `PNG` images, mainly used for UI elements, atlases and other raster graphics.

> **Export:** `PNG` (`.png`)

The library distinguishes textures and images through separate content types: `TextureContent` and `ImageContent`. This reflects differences in their purpose and data representation.

### TEXARR (`.texarr`)

A container for block textures in `DDS` format. Its contents are extracted as separate files.

> **Binary template:** [TEXARR.bt] \
> **Export:** `ZIP` (`.zip`)

### TA (`.ta`)

An encrypted (`AES`) version of `TEXARR` used for high-resolution textures.

## Locations

Map Tiles and Map Cache are independent data sources that share a regional grid matching Minecraft region grid. Each region covers 32 × 32 chunks (512 × 512 blocks). Region coordinates are encoded in filenames: `r.<x>.<z>.ol` for Map Tiles and `reg.<x>.<z>.mdat` for Map Cache.

### Map Tiles

Prerendered flat map tiles reside in `OL` (`.ol`) files under the `pda` namespace.

Tiles belonging to the same map may be stored in different asset sources and physical directories. This follows from the VFS resource organization described in [Game Assets](Game%20Assets.md).

In map coordinates, `x` runs from left to right and `z` from top to bottom.

Tiles belonging to the same map must have the same aspect ratio. Their resolutions may differ.

> **Export:** `JPEG` (`.jpeg`) / `PNG` (`.png`). \
> Tiles are resized to a common resolution and assembled into a single image based on their coordinates.

### Map Cache

Regional `MDAT` (`.mdat`) files hold local cache of spatial data for game world.

`MDAT` stores three main categories of data. `Terrain` holds primary block data, `Records` contains additional data for special blocks, and `Objects` holds information about placed objects.

Available data depends on format version. Some object properties require additional resources from `XEON` containers for interpretation.

`MDAT` has no signature or version field. Format version is identified by directory name: `map_cache/<version>`.

When client starts with a new format version, it deletes previous cache. As a result, multiple cache versions do not normally coexist in `map_cache`, although older caches can be stored separately.

STALCRAFT's block system is inherited from Minecraft but has been significantly extended. Carpenter's Blocks and ProBuilder blocks reside in `Terrain`, while associated `Records` contain face materials and block shape parameters.

Export produces regional `MCA` (`.mca`) files in Minecraft Java Edition 1.12.2 format (Anvil 1343). Output may differ from original due to incomplete or inaccurate cache data, differences between block systems and limitations of export implementation. 3D models and original geometry of non-standard blocks are not reconstructed.

`Block Mapping` maps STALCRAFT blocks to Minecraft blocks. Built-in mappings are prepared by project based on block shape, material and purpose. They do not represent game's original registry or the only correct way to represent a location. Custom mappings allow adapting output to other tasks and resource packs.

> **Binary templates:** [MDAT.bt], [MDAT.CHUNK.bt], [MDAT.OBJECTS.bt] \
> **Export:** `MCA` (`.mca`) \
> Chunks from multiple caches are merged by coordinates into Minecraft regions.

### World Slice (`.mcws`)

Contains encrypted (`AES`) fragments of game world used to display scenes showing progression of safe zones.

## NBT

`NBT` (Named Binary Tag) comes from Minecraft and is used for auxiliary game data. `itemnames.dat` contains local item information, `prefs` stores client configuration, while `common` and `sd*` hold character state.

These files do not share a common extension. Compression depends on the file.

| File                    | Compression | Purpose                                      |
| ----------------------- | :---------: | -------------------------------------------- |
| `stalker/itemnames.dat` |   `gzip`    | Local item display data                      |
| `config/prefs`          |   `zstd`    | UI preferences and view history              |
| `config/<Name>/common`  |   `zstd`    | Character-specific UI and presentation state |
| `config/<Name>/sd0`     |   `zstd`    | Incoming friend requests                     |
| `config/<Name>/sd1`     |   `zstd`    | Recent player interactions                   |
| `config/<Name>/sd2`     |   `zstd`    | Notification history                         |
| `config/<Name>/sd3`     |   `zstd`    | Donate shop offer view history               |
| `config/<Name>/sd4`     |   `zstd`    | Profile customization catalog view state     |
| `config/<Name>/sd5`     |   `zstd`    | Notes about players                          |
| `config/<Name>/sd6`     |   `zstd`    | Survey form state                            |

> **Export:** `JSON` (`.json`)

## Text Formats

Game text and configuration assets use several common formats.

### Java Properties

`.lang` and `.properties` files use Java Properties. `.lang` files reside in `modassets/assets/stalker/lang/` and `modassets/assets/gloomycore/lang/`. Language is determined by filename. Localization keys link technical identifiers to displayed names and help locate related assets.

### Markdown (`.md`)

Used for game encyclopedia articles and codex materials. Related images and audio may reside alongside these files.

### SubRip (`.srt`)

Contains subtitles for NPCs, audio logs, other recordings and video materials.

### SMM (`.smm`)

Contains mob configurations in JSON format.

### Config Files

| Filename        | Format | Purpose                                   |
| --------------- | :----: | ----------------------------------------- |
| `display`       |   ➖   | Selected display ID                       |
| `keybindings`   | `JSON` | Keyboard control mappings                 |
| `options.json`  | `JSON` | Game settings (graphics, audio, gameplay) |
| `quests.json`   | `JSON` | Quest visibility toggles                  |
| `waypoints.cfg` | `JSON` | Custom map markers                        |

## Audio

### BANK (`.bank`)

FMOD Studio uses this format to store sound events and audio data. Game audio banks are encrypted and loaded by client through FMOD library.

### WAV (`.wav`)

Used for other game sounds.

## XEON Containers

`XEON` (`.xeon`) is an encrypted (`AES`) container for game assets. Containers reside in `bundle/`. Relative paths to them are listed in `containers.l` (`AES`).

Containers hold configurations (`.json`), materials (`.mcmtl`), texture metadata (`.mcmeta`), shader source files (`.frag`, `.fsh`, `.vert`, `.vsh`, `.geom`), colliders (`.aabb`), animation graphs and state sets (`.sac`), animation configurations (`.anm.json`), Effekseer effects (`.efkefc`), raster images (`.mic`) and vector images (`.svg`).

Configurations describe game items and systems, including weapons, ammunition, attachments, modifications, armour, artifacts, NPCs, traders, loot, barter, economy, crafting, hideouts, seasons, operations, events, rewards and achievements. They also cover game modes and modifiers, world objects, anomalies, detectors, weather, maps, PDA, UI and audio systems.

## Asset Protection

RSA signatures protect game assets against tampering.

### SIGN (`.sign`)

Contains texture paths, parameters and SHA256 hashes of mipmap levels.

> **Binary template:** [SIGN.bt]

### PACK (`.pack`)

Contains a list of allowed models.

> **Binary template:** [PACK.bt]

## Client Metadata

### Metadata (`metadata`)

Contains a mapping between obfuscated and original symbol names in the Java client's native library.

## Launcher Formats

### MAP (`.map`)

Files under `runtime` root map file paths to their SHA1 hashes. Launcher uses these mappings to verify game asset integrity.

> **Binary template:** [HASHMAP.bt]

### TORRENT (`.torrent.bin`)

A custom binary representation of BitTorrent metadata used by launcher to distribute game assets.

> **Binary template:** [TORRENT.bt]
