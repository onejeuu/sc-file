📚 Formats
==================================================

.. warning::

  Format specifications are based on *reverse-engineering* and *empirical data analysis*. **Inaccuracies are possible.**


.. seealso::

  - `Assets Catalog`_ lists game resource locations by category.
  - `Game Assets`_ describes game resource organisation.
  - `Game Formats`_ describes game format specifications.
  - `Binary Templates <templates_>`_ are provided for `010 Editor`_.



----------------------------------------
🧊 Model Formats
----------------------------------------

.. _mcsa:

``.mcsa`` Scene Assets (Legacy)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Template: MCSA.bt_
:Purpose: Model scene.
:Contents: Geometry, skeleton, animation clips and blend shapes.
:Support: Versions ``7.0``, ``8.0``, ``9.0``, ``10.0``, ``11.0``, ``12.0``, ``13.0``, ``14.0``, ``15.0``.


.. _mcsb:

``.mcsb`` Scene Bundle
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Template: MCSA.bt_
:Purpose: Model scene.
:Contents: Same as `.mcsa <mcsa_>`_, with an RSA signature.
:Support: Versions ``7.0``, ``8.0``, ``9.0``, ``10.0``, ``11.0``, ``12.0``, ``13.0``, ``14.0``, ``15.0``.


.. _mcvd:

``.mcvd`` Trace Model
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Template: MCSA.bt_
:Purpose: Collision (Trace) models.
:Support: Versions ``7.0``, ``8.0``, ``9.0``, ``10.0``, ``11.0``, ``12.0``, ``13.0``, ``14.0``, ``15.0``.
:Note: :ref:`Animation sets <mcvd-animation>` use the same suffix.


.. _efkmodel:

``.efkmodel`` Effekseer Model
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Template: EFKMODEL.bt_
:Engine: Effekseer_
:Purpose: Animated particle model.
:Contents: Frame based geometry.
:Support: Versions ``5``, ``6``.
:Note: Exports only first frame.


.. _model-export:

Export
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
  :header-rows: 1

  * - Suffix
    - Name
    - UV2
    - Tangents
    - Armature
    - Bone Clips
    - Morph Clips
  * - ``.obj``
    - `Wavefront OBJ <OBJ_>`_
    - ➖
    - ➖
    - ➖
    - ➖
    - ➖
  * - ``.glb``
    - `glTF Binary <GLTF_>`_
    - ✅
    - ✅
    - ✅
    - ✅
    - ✅
  * - ``.fbx``
    - `Autodesk FBX <FBX_>`_
    - ✅
    - ❌
    - ✅
    - ✅
    - ❌

| ``✅ Supported``
| ``❌ Not supported by scfile``
| ``➖ Not supported by format``



----------------------------------------
🌀 Animation Formats
----------------------------------------

.. _mcvd-animation:

``.mcvd`` Animation Set
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Template: MCSA.bt_
:Purpose: Standalone animation.
:Contents: Skeletal and facial animation clips.
:Support: Versions ``7.0``, ``8.0``, ``9.0``, ``10.0``, ``11.0``, ``12.0``, ``13.0``, ``14.0``, ``15.0``.
:Note: Usually located in ``assets/highpoly``.


.. _mcal:

``.mcal`` Animation Library
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Template: MCAL.bt_
:Purpose: Animation shared by models with matching skeletons.
:Contents: Skeletal animation clips.


.. _animation-export:

Export
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Input: Animation data and one or more compatible :ref:`.mcsb <mcsb>` model scenes.
:Output: File :ref:`.glb <model-export>` with the assembled scene.
:Note: Relation pairs can be found in `Audit Mappings`_.



----------------------------------------
🧱 Texture Formats
----------------------------------------

.. _ol:

``.ol`` Object Layer
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Template: OL.bt_
:Purpose: `Mipmapped <MipMap_>`_ texel data.
:Contents: 2D textures or `cubemaps <CubeMap_>`_. Mipmaps compressed with `lz4`_.
:Export: ``.dds`` (`DirectDrawSurface <DDS_>`_).

.. list-table:: Suffix Conventions
  :header-rows: 1

  * - Suffix
    - Map
    - Purpose
  * - ``_diff``
    - ``Diffuse``
    - Raw surface color
  * - ``_spek``
    - ``Specular``
    - Intensity of highlights
  * - ``_nrm``
    - ``Normal``
    - Simulates bumps and dents
  * - ``_emi``
    - ``Emission``
    - Creates independent glow

.. list-table:: FourCC Formats
  :header-rows: 1

  * - Encoded
    - Game Format
    - DDS Format
    - Compression
  * - ``#?3V``
    - ``DXT1``
    - ``DXT1``
    - ``BC1``
  * - ``#?3T``
    - ``DXT3``
    - ``DXT3``
    - ``BC2``
  * - ``#?3R``
    - ``DXT5``
    - ``DXT5``
    - ``BC3``
  * - ``#?)8?``
    - ``DXN_X``
    - ``ATI1``
    - ``BC4``
  * - ``#?)8?>``
    - ``DXN_XY``
    - ``ATI2``
    - ``BC5``
  * - ``%$P``
    - ``BC7``
    - ``BC7_UNORM``
    - ``BC7``
  * - ``5 %&_``
    - ``RGBA8``
    - ``R8G8B8A8``
    - ``None``
  * - ``% 5&_``
    - ``BGRA8``
    - ``B8G8R8A8``
    - ``None``
  * - ``5 %&TU!``
    - ``RGBA32F``
    - ``R32G32B32A32``
    - ``None``



----------------------------------------
🖼️ Image Formats
----------------------------------------

.. _mic:

``.mic`` Media Image Container
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Purpose: GUI and composed images.
:Contents: ``PNG`` image data with an ``‰MIC`` signature.
:Export: ``.png`` (`Portable Network Graphics <PNG_>`_).



----------------------------------------
🗺 Map Tiles
----------------------------------------

:Format: :ref:`.ol <ol>`.
:Purpose: 2D map tiles.
:Filename: ``r.<x>.<z>.ol``.
:Location: ``assets/pda/<map>``.
:Export: Assembled ``.jpg`` or ``.png`` image.

| :doc:`Usage guide → <usage/maptiles>`



----------------------------------------
⛰️ Map Region
----------------------------------------

.. _mdat:

``.mdat`` World Region Cache
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Templates: MDAT.bt_, MDAT.CHUNK.bt_, MDAT.OBJECTS.bt_
:Purpose: Region container for 32×32 terrain chunks.
:Contents: Metadata table, Chunk payload and Objects payload. Payloads are `zstd`_ compressed.
:Support: MDAT major versions ``v5``, ``v6``, ``v7``.
:Export: Minecraft Java Edition ``1.12.2`` or newer (Anvil_ ``1343``). Block and biome mappings are approximate.

| :doc:`Usage guide → <usage/mapcache>`



----------------------------------------
🗃️ TextureArray
----------------------------------------

.. _texarr:

``.texarr`` Texture Array
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Template: TEXARR.bt_
:Purpose: Container for ``.dds`` blocks textures.
:Export: ``.zip`` (ZIP_).



----------------------------------------
📄 NBT Files
----------------------------------------

.. _nbt:

:Format: `Named Binary Tag <NBT Format_>`_
:Export: ``.json`` (JSON_).


``stalker/itemnames.dat``
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Compression: gzip_.
:Purpose: Local item display data.


``config/prefs``
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Compression: zstd_.
:Purpose: UI preferences and view history.
:Contents: ``seenArticleLinks[]``, ``seenExperiences[]``, ``hasSeen*``.


``config/<Name>/common``
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Compression: zstd_.
:Purpose: Character-specific UI and presentation state.
:Contents: ``trashedItems[]``, ``caseLastOpenCount[]``, ``complaintsData{...}``, ``seenFrontlineIntros``.


``config/<Name>/sd*``
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Compression: zstd_.
:Purpose: Character-specific state data separated by feature domains.

.. list-table::
  :header-rows: 1

  * - File
    - Purpose
    - Contents
  * - ``sd0``
    - Incoming friend requests
    - ``requests[]``
  * - ``sd1``
    - Recent player interactions
    - ``interacts[{allianceId, type, username}]``
  * - ``sd2``
    - Notification history
    - ``notifications[{isRead, receivedMoment, notification{...}}]``
  * - ``sd3``
    - Donate shop offer view history
    - ``observedOffers[]``
  * - ``sd4``
    - Profile customization catalog view state
    - ``lastSeenTagsVersion``, ``lastSeenBackgroundsVersion``, ``observedElements[]``
  * - ``sd5``
    - Notes about players
    - ``<playerId>: <note>``
  * - ``sd6``
    - Survey form state
    - ``backupState{<surveyId>: {...}}``



----------------------------------------
📝 Text Formats
----------------------------------------

.. _lang:

``.lang`` Localization
^^^^^^^^^^^^^^^^^^^^^^

:Format: `Java Properties <Propetries_>`_.
:Purpose: Localization strings.
:Support: Parsing.


.. _properties:

``.properties`` Configurations
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Format: `Java Properties <Propetries_>`_.
:Purpose: Configurations.
:Support: Parsing.


.. _md:

``.md`` Markdown
^^^^^^^^^^^^^^^^

:Format: Markdown_.
:Purpose: Formatted text.


.. _srt:

``.srt`` Subtitles
^^^^^^^^^^^^^^^^^

:Format: SubRip_.
:Purpose: Subtitles.


.. _smm:

``.smm`` Mob Configuration
^^^^^^^^^^^^^^^^^^^^^^^^^

:Format: JSON_.
:Purpose: Mob configuration.


.. _configs:

Configs
^^^^^^^

.. list-table::
  :header-rows: 1

  * - Filename
    - Format
    - Purpose
  * - ``display``
    - ➖
    - Selected display ID
  * - ``keybindings``
    - JSON_
    - Keyboard control mappings
  * - ``options.json``
    - JSON_
    - Game settings (graphics, audio, gameplay)
  * - ``quests.json``
    - JSON_
    - Quest visibility toggles
  * - ``waypoints.cfg``
    - JSON_
    - Custom map markers


----------------------------------------
🛡 Resource Protection
----------------------------------------

.. _sign:

``.sign`` Texture Signatures
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Template: SIGN.bt_
:Purpose: Texture integrity verification.
:Contents: Texture paths, headers and mipmap hashes.
:Support: Parsing.


.. _pack:

``.pack`` Model List
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Template: PACK.bt_
:Purpose: Lists permitted models.
:Support: Parsing.



----------------------------------------
🔒 Encrypted Formats
----------------------------------------


.. note::

   Uses AES_. Decryption requires a key recovered from the game client.


.. _l:

``containers.l`` Assets Layer
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Purpose: Manifest of ``.xeon`` bundles.
:Contents: Relative paths to asset bundles.


.. _xeon:

``.xeon`` Encrypted Bundle
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Purpose: Bundle of protected resources.
:Contents: Configurations (``.json``), materials (``.mcmtl``), texture metadata (``.mcmeta``), shaders (``.vert``, ``.frag``), colliders (``.aabb``), animation graphs (``.sac``), effekseer effects (``.efkefc``).


.. _mcws:

``.mcws`` World Slice
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Purpose: Settlement progression screens.
:Contents: World slice chunks.


.. _ta:

``.ta`` Texture Array
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Purpose: Protection of high resolution texture array.
:Contents: :ref:`.texarr <texarr>` data.


.. _bank:

``.bank`` Audio Bank
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Engine: `FMOD Studio <FMOD_>`_.
:Purpose: Primarily voice acting and OST.
:Contents: Adaptive audio events.



----------------------------------------
📄 Client Metadata
----------------------------------------

.. _metadata:

``metadata`` Deobfuscation Mappings
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Purpose: Deobfuscation of Java client native library symbols.
:Contents: Mappings between obfuscated and original symbol names.



----------------------------------------
🕹️ Launcher Formats
----------------------------------------

.. _map:

``.map`` Hash Mappings
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Template: HASHMAP.bt_
:Purpose: Launcher file integrity verification.
:Contents: Game asset paths and SHA-1 hashes.
:Support: Parsing.


.. _torrent:

``.torrent.bin`` Torrent Binary
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

:Template: TORRENT.bt_
:Purpose: Game content delivery.
:Contents: Modified ``.torrent`` (`Torrent File`_).
:Support: Parsing.
