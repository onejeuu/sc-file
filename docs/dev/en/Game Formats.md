# Game Formats

## Models and Animations

`MCSA` (`.mcsa`), `MCSB` (`.mcsb`), `MCVD` (`.mcvd`) and `MCAL` (`.mcal`) form a family of model and animation formats. Model scenes are stored in `MCSA` and `MCSB`. `MCSB` and `MCVD` use the `MCSA` structure, and `MCSB` contains an RSA signature to protect against tampering. Files with the `.mcsa` extension are found in historical game builds and are no longer used in current resources, but the `MCSA` structure itself is still used in other formats.

`MCVD` is used to store collision (Trace) models and separate animation sets. `MCAL` contains animation libraries that can be applied to multiple models with compatible skeletons. `MCAL` has its own file structure but shares the animation clip representation used by `MCSA`.

The `EFKMODEL` (`.efkmodel`) format is used to store animated models for the Effekseer effects system. Geometry is stored per frame. The current decoder extracts geometry from the first frame only. The format is not part of the `MC*` family.

Models contain material names but not full material definitions. Material properties are stored in separate resources within encrypted `XEON` containers.

A skeleton may exist independently of geometry.
Animations may be stored as part of a model or in separate files.
How this data is combined depends on how animation relates to model geometry and skeleton.

**Binary Templates:** [MCSA.bt](../../../templates/MCSA.bt), [MCAL.bt](../../../templates/MCAL.bt), [EFKMODEL.bt](../../../templates/EFKMODEL.bt) \
**Export:** `OBJ` (`.obj`) / `GLB` (`.glb`) / `FBX` (`.fbx`)

`Animate` is divided into sections based on differences in how animations are applied:

- `Arms`: geometry of weapons, items and arms is attached to the animation scene. Bones are matched by name, and bones from the models are added to the animation skeleton if needed.
- `Face`: animation is applied to the head model by matching names of `Morph Channels` and associated `Blend Shapes`.
- `Body`: animation is applied to the model skeleton by bone indices. Bone count and order are assumed to match.

**Export:** `GLB` (`.glb`)

## Textures and Images

The `OL` (`.ol`) format contains texel data in formats intended for GPU use. Textures may contain multiple mipmap levels or represent a cubemap. \
**Binary Template:** [OL.bt](../../../templates/OL.bt) \
**Export:** `DDS` (`.dds`)

The `MIC` (`.mic`) format contains images in `PNG` format. These files are used mainly for UI elements, atlases and other images. \
**Export:** `PNG` (`.png`)

Textures and images are treated separately due to differences in their purpose and data representation.

The `TEXARR` (`.texarr`) format represents a TextureArray. It is a container for block textures in `DDS` format. Container contents are extracted as individual files. \
**Binary Template:** [TEXARR.bt](../../../templates/TEXARR.bt) \
**Export:** `ZIP` (`.zip`)

The `TA` (`.ta`) format is an encrypted (`AES`) form of `TEXARR` used to store high-resolution textures.

## Locations

Map Tiles and Map Cache are independent data sources and use the same region grid, which matches the Minecraft region grid. One region covers 32 × 32 chunks (512 × 512 blocks). Region coordinates are specified in filenames: `r.<x>.<z>.ol` for Map Tiles and `reg.<x>.<z>.mdat` for Map Cache.

### Map Tiles

Ready-made fragments of flat maps (tiles) are stored in `OL` (`.ol`) files in the `pda` namespace.

Map directory organization is described in [Game Assets](Game%20Assets.md).

On the map plane, the `x` axis runs from left to right and the `z` axis from top to bottom. Tiles of the same map must have the same aspect ratio, since each tile corresponds to an area of equal size on the region grid. Individual tile resolutions may differ.

**Export:** `JPEG` (`.jpeg`) / `PNG` (`.png`). Map tiles are resized to a common resolution and assembled into a single image by coordinates.

### Map Cache

Local cache of game world spatial data is stored in regional files in `MDAT` (`.mdat`) format. \
**Binary Templates:** [MDAT.bt](../../../templates/MDAT.bt), [MDAT.CHUNK.bt](../../../templates/MDAT.CHUNK.bt), [MDAT.OBJECTS.bt](../../../templates/MDAT.OBJECTS.bt) \
**Export:** `MCA` (`.mca`). Chunks from multiple caches are merged by coordinates into Minecraft regions.

`MDAT` contains base block data (`Terrain`), additional records associated with individual blocks (`Records`) and data on placed objects (`Objects`). The contents of this data depend on the format version. Data from `XEON` containers is required to interpret some object properties.

The `MDAT` structure has no signature or version field. Format version is specified in the `map_cache/<version>` directory name.

When the client starts with a new version of the `MDAT` format, the previous version of the cache is deleted. Therefore, having caches of different versions in `map_cache` at the same time is not a normal scenario, although users may keep old caches separately.

The STALCRAFT block system is inherited from Minecraft but has been significantly extended. Carpenter's Blocks and ProBuilder blocks are stored in `Terrain`, while associated `Records` contain face materials and block shape parameters.

Export to Minecraft produces `MCA` (`.mca`) region files in Minecraft Java Edition 1.12.2 format (Anvil 1343). An exported location may differ from the original due to incomplete or potentially inaccurate source cache data, differences between STALCRAFT and Minecraft block systems, and limitations of the current export implementation. 3D models and original geometry of non-standard blocks are not reconstructed during export.

`Block Mapping` is used to map STALCRAFT blocks to Minecraft blocks. Built-in mappings are sets of correspondences prepared by the project based on block shape, material and purpose. They are not the original game registry or the only correct way to represent a location. Custom mappings make it possible to adapt the result to other tasks and resource packs.

### World Slice

The `MCWS` (`.mcws`) format contains encrypted (`AES`) fragments of the game world used to display safe zone development scenes.

## Audio

The `BANK` (`.bank`) format is used to store FMOD Studio sound events and audio data.
Game sound banks are encrypted and loaded by the client through the FMOD library.

## NBT

The `NBT` (Named Binary Tag) format is inherited from Minecraft and is used to store auxiliary game data, including local item information (`itemnames.dat`), client configuration (`prefs`) and character state (`common`, `sd*`). These files do not share a common extension.

Configuration data mainly relates to UI settings and state. Separate character data sets contain the state of different game features and are divided by functional area.

**Export:** `JSON` (`.json`)

## Localization

`LANG` (`.lang`) localization files store mappings between localization keys and text values in Java Properties format. They are located in `modassets/assets/stalker/lang` and `modassets/assets/gloomycore/lang`. Localization language is determined by the filename.

In addition to their primary purpose, these files serve as a source of information for game data research: they make it possible to match technical identifiers with display names, find related resources and determine the purpose of individual objects from localization keys.

## Launcher Formats

`MAP` (`.map`) hashmap files in the `runtime` root contain mappings between file paths and their SHA1 hashes. The launcher uses them to verify game resource integrity. \
**Binary Template:** [HASHMAP.bt](../../../templates/HASHMAP.bt)

The `TORRENT` (`.torrent.bin`) format is a custom binary representation of BitTorrent metadata used by the launcher to distribute game resources. \
**Binary Template:** [TORRENT.bt](../../../templates/TORRENT.bt)

## XEON Containers

The `XEON` (`.xeon`) format is an encrypted (`AES`) container for sensitive game resources. Containers are located in `bundle/`. The presumed purpose of this protection is to limit users' ability to study and edit these resources. In particular, this concerns hidden game mechanic parameters, internal configurations and information about future content not intended for public disclosure.

Containers store configurations for game items and systems: weapons, ammunition, attachments, modifications, armor, artifacts, NPCs, traders, loot, barter, economy, crafting, hideout, seasons, operations, events, rewards and achievements. They also contain settings for game modes, modifiers, world objects, anomalies, detectors, weather, maps and PDA, UI and sound systems.

Besides configurations, containers contain materials (`.mcmtl`), texture metadata (`.mcmeta`), shader source code (`.frag`, `.fsh`, `.vert`, `.vsh`, `.geom`), colliders (`.aabb`), animation graphs and state sets (`.sac`), animation configurations (`.anm.json`), Effekseer effects (`.efkefc`), small raster (`.mic`) and vector (`.svg`) images.

## Resource Protection

Files with RSA signatures are used to protect game resources against tampering.

The `SIGN` (`.sign`) format contains texture paths, their parameters and SHA256 hashes of individual mipmaps. \
**Binary Template:** [SIGN.bt](../../../templates/SIGN.bt)

The `PACK` (`.pack`) format contains a list of allowed models. \
**Binary Template:** [PACK.bt](../../../templates/PACK.bt)
