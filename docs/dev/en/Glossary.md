# Glossary

## Game Environment

### Game Region

Game region corresponding to a specific geographical environment of the game: `RU`, `EU`, `NA`, `SEA`, `NEA`.

### Game Realm

Game version used in one or more game regions. Two realms are distinguished: `RU` and `GLOBAL`. Realm determines which set of Patch Assets is used.

### Account

Player account that may have multiple game characters associated with it.

### Character

Game character associated with an Account and a specific Game Region. Some local configuration data is stored separately for each character.

## Data and Formats

### Asset / Resource

Game resource used by the game client. For example, a model, texture, animation or configuration. A game resource may consist of multiple related files.

### Content

Intermediate data representation independent of any specific file format structure. Decoder creates Content, Encoder uses it to produce output data. The library provides the following Content types: Model, Texture, Image, Archive, Document and Region.

### Metadata

Descriptive data obtained from the source file. Metadata preserves source information and is not recalculated when Content changes. Represented by the `meta` field in code.

### Model Metadata

Source model information: format version, declared features (Feature Flags) and element counts. These may differ from actual model contents.

### Texture Metadata

Source texture information: pixel data format, declared mipmap count and path hash.

### Feature

Specific kind of model data whose presence and support can be checked independently. For example, UVs, normals, skeleton, Blend Shapes or animation.

### Capability

Ability of a Decoder or Encoder to handle a particular Feature. Feature support does not mean that the corresponding data is present in a specific model or will be included in the export.

### Feature Flags

Features declared by the source model file. They do not confirm that the corresponding data is actually present.

### declares / has / supports / includes

Methods for checking a Feature at different stages of model processing:

- `declares(feature)`: whether data presence is declared in Model Metadata.
- `has(feature)`: whether the corresponding data is present in the model.
- `supports(feature)`: whether the Decoder or Encoder supports it.
- `includes(feature)`: whether data will be included in the export based on its presence, Encoder support, processing options and dependencies between features.

### File Format

Specific format for representing data in a file. Formats are identified through `FileFormat` in the library. A format should not be confused with a file extension or the kind of data it contains.

### File Kind

Kind of file contents represented by a corresponding Content type. For example, Model, Texture or Region. Different file formats may belong to the same File Kind.

### Standalone File

File containing enough data for conversion without additional files or metadata.

### Registry

Registry of decoders, encoders, format aliases and available conversion routes. Used to select a handler by filename or extension and determine valid conversion routes.

## Data Processing

### Handler

Handler for a specific file format, responsible for binary I/O and processing state. Common base for Decoder and Encoder.

### Decoder / Decoding

A Decoder transforms source binary data into Content. This process is called Decoding.

### Encoder / Encoding

An Encoder serializes Content into output binary data in a specific format. This process is called Encoding.

### Structured I/O

Structured binary I/O. Implemented in the library through `StructIO`, `StructReader` and `StructWriter`. Provides reading and writing of values according to their types and byte order.

### Conversion

Transformation of data from one file format to another through a compatible Content representation. In the Registry, a conversion route is represented by a Decoder and Encoder pair.

### Transform

Explicit transformation of Content or its components, such as Model Scene. Returns transformed data without implicitly modifying the source instance and does not perform file I/O.

### Operation

Action on one or more data sources. The library provides data processing operations independent of CLI and GUI, while the application manages their execution in user workflows.

### Options

Processing parameters used by format handlers and library operations. Define output formats, which data is processed and other aspects of processing.

### Conflict

Output path conflict with a file that existed before the operation started.

### Collision

Output path collision that occurs when multiple sources within one operation target the same output path.

### On Conflict

Policy for resolving Conflict and Collision. Available options are Replace, Rename and Skip.

### Resources

Set of named resources that handlers may share within an operation. Allows reuse of prepared data instead of recreating it. The set itself is read-only for handlers.

### Source / Output / Result Path

Source refers to the data source. Output refers to the destination location or resource. Result Path refers to the path of the file actually written. For operations returning `ResultPath`, `None` means the write was skipped.

### Output Layout

Way of organizing output files relative to the source directory structure. Available options are `rooted`, `relative` and `dump`.

## Application Execution

### Task

Unit of operation execution at the application level. Manages source processing, library operation calls, event delivery and cancellation, including during batch processing.

### Cancellation

Cooperative cancellation of execution. A cancellation request is checked at designated points during processing. Does not imply forced termination of an operation in progress.

### Task Event

Event during Task execution that reports processing state, progress or result.

### Task Summary

Summary of Task execution results based on processing events and cancellation state.

### Task Outcome

Final Task execution state determined from Task Summary.

## Application Operations

### Convert

Application operation for converting files to selected output formats.

### Animate

Application operation for applying separate animation data to models and exporting the result.

### Map Tiles

Application operation for assembling map tiles into a single image (Assemble).

### Map Cache

Application operation for merging cache files by region coordinates (Merge) and exporting to Minecraft.

### Assemble

Assembly of a single map image from Map Tiles based on individual tile coordinates. Used in the Map Tiles operation.

### Merge

Merging data from multiple Map Cache sources by region coordinates. Used in the Map Cache operation.

### Combine

Combining model data and separate animations. Used in the Animate operation.

## Models and Animations

### Model Scene

Model data representation combining Meshes, Skeleton, Skins and Animation. Does not necessarily contain all listed kinds of data. In Model Content, the scene is stored separately from Model Metadata.

### Mesh

Separate part of model geometry consisting of vertices and polygons. May contain material data, UVs, normals, tangents, vertex colors, bone links and Blend Shapes.

### Trace Model

Geometry model used to determine physical collisions. In STALCRAFT, these models are stored in MCVD format.

### Skeleton

Set of model bones with hierarchical relationships between them. Defines the structure used for geometry binding and skeletal animation.

### Bone

Skeleton element with its own identifier, name, position, rotation and a link to its parent bone if present.

### Bind Pose

Position and orientation of skeleton bones relative to which geometry binding is defined.

### Bone Links

Links between Mesh vertices and skeleton bones. Each link contains a bone index and its influence weight on the vertex. Indices may be local to the Mesh or refer directly to Skeleton.

### Skin

Data binding geometry to a skeleton. In Model Scene, each Skin contains a set of Inverse Bind Matrices defined from Bind Pose and used by the corresponding Meshes. Skin and Bone Links represent different parts of geometry binding.

### Animation

Collection of animation clips and shared information on how their data is represented, including Morph Channels and ways of storing bone translations and rotations. Bone translations may be represented as offsets from the initial position (Delta) or as bone positions directly (Absolute).

### Animation Clip

Separate named sequence of animation frames. May contain bone translations and rotations, morph weights or both kinds of data.

### Blend Shape

Target Mesh deformation defined by vertex offsets relative to base geometry. May be associated with a Morph Channel.

### Morph Channel

Named channel linking morph animation weights to corresponding model Blend Shapes.

### Bone Animation / Skeletal Animation

Skeleton animation based on changes in bone translations and rotations. The Feature system uses the name Bone Animation.

### Morph Animation

Animation of geometry deformations based on changes in Morph Channel weights.

### First-person Animation

First-person animation of arms, weapons and items. Describes animation purpose, not a separate way of representing animation data.

### Facial Animation

Face animation. The supported workflow for applying separate facial animations matches Morph Channels of the source animation and target model.

## Textures, Images and Containers

### Texture

Graphics resource intended for use as a texture. In the library, it is represented by pixel data in a specific format and may contain multiple mipmap levels or Cubemap faces. Game `.ol` textures are decoded into Texture Content.

### Image

Standalone image. In the library, Image Content contains image data and its parameters: width, height and bit depth. Game `.mic` files contain PNG images with an additional format signature.

### Mipmap

Texture level with a specific resolution. A sequence of mipmap levels contains versions of the same texture at progressively lower resolutions.

### Cubemap

Texture consisting of six cube faces. Each face may have its own sequence of mipmap levels.

### Archive

Container of named files. Archive Content represents contents as a set of paths and corresponding binary data, without necessarily parsing the files within it.

### Texture Array

Game `.texarr` container intended to store DDS block textures. Its structure is an archive of named binary data, not a single texture. Decoded into Archive Content in the library.

### Document

Structured data represented by nested values, lists and dictionaries. For example, contents of an NBT file or configuration. Document Content can be exported to JSON.

## Map and World

### Location

Game location. May have a flat cartographic representation (Map) and a three-dimensional block representation (World). In this sense, Location does not refer to a file path or coordinates of individual data elements.

### Map

Flat cartographic representation of a game location that can be assembled from Map Tiles.

### Map Tile

Individual fragment of a flat map with coordinates that determine its position in the complete image. In the game, these tiles are stored in `.ol` files.

### World

Three-dimensional spatial representation of game space. In the context of Map Cache, its block data is organized into regions, chunks and sections.

### Map Cache (Game Data)

Local cache of game world spatial data. Represented by regional `.mdat` files containing block data, associated records and object data in the corresponding format versions.

### Region

Spatial unit of the world grouping chunks into areas with their own X and Z coordinates. In the context of MDAT and Minecraft Anvil, a region covers an area of 32 × 32 chunks.

### Chunk

Spatial unit of a region with a horizontal size of 16 × 16 blocks. Chunk block data is divided into vertical sections. A chunk may also contain associated data such as biomes, lighting, Records and Objects.

### Section

Vertical part of a chunk measuring 16 × 16 × 16 blocks. In MDAT, contains arrays of block identifiers, Metadata and Additions when present.

### Terrain

Base block world data. In the context of MDAT structure, includes block sections, biomes and lighting. Records and Objects are considered separately from Terrain.

### Record

MDAT record associated with a specific position in Terrain. Contains additional block data, which depends on record type and format version. May describe materials, colors and other parameters.

### Object Instance

Instance of a game object placed in the world. In MDAT, represented separately from Terrain and Records. Data may include object definition ID, instance ID, position, orientation and state parameters.

### MCA / Anvil

Anvil is a format for storing Minecraft Java Edition world regions. MCA refers to region files of this format. sc-file exports block data to Anvil region files corresponding to Minecraft 1.12.2, rather than creating a complete world save with all its data.

## Blocks and Mappings

### Block ID

Numeric identifier of a block type. In the MDAT block representation and supported Minecraft Anvil representation, the identifier occupies 12 bits and ranges from 0 to 4095.

### Block Metadata

Additional 4-bit block value describing its variant or state. Ranges from 0 to 15. Interpretation depends on block type.

### Block State

Combination of Block ID and Block Metadata. In the packed 16-bit representation used by the library, the lower 12 bits contain ID and the upper 4 bits contain Metadata.

### Additions

Additional upper 4 bits of Block ID, stored separately from base 8-bit identifiers in sections. Not Block Metadata.

### ProBuilder

Game system for custom block geometry and materials. In the context of MDAT, it is associated with additional block shape and material data that cannot be represented by Block ID and Metadata alone.

### Tile Material

ProBuilder block surface material represented by its own identifier separately from base block data. During export, it may be used to select the target block instead of mapping by source Block ID.

### Block Mapping

Set of mappings from source Block IDs to target Block IDs for export to Minecraft. A mapping may also specify target Metadata and restrict a block override by surface material. If Metadata is not specified, the source value is preserved.

### Mapping Layer

Separate set of mappings used to build the final Block Mapping. Layers are merged in a specified order. Each subsequent entry for the same source Block ID replaces the previous entry entirely. Layers do not perform sequential conversion of already replaced blocks.

### Block Catalog

Set of known blocks and associated descriptive data used to find, compare and select mappings. Unlike Block Mapping, the catalog describes blocks themselves rather than defining relationships between source and target identifiers.
