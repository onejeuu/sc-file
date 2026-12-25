🌀 Animation
==================================================

| :ref:`animate <cli-animate>` applies animation data to ``.mcsb`` models.
| The result is a ``.glb`` file with applied animation clips.



----------------------------------------
Find related assets
----------------------------------------

| Animation and model are usually located in different directories.
| Paths below are relative to ``stalcraft/modassets/assets``.

.. list-table::
  :header-rows: 1

  * - Operation
    - Animation files
    - Target models
    - Mappings
  * - Arms
    - ``highpoly/animations``
    - | ``weapons/models``
      | ``highpoly/character_hands.mcsb``
    - `Arms Mappings`_
  * - Face
    - | ``highpoly/lipsync``
      | ``stalkerplayer/head_animations``
    - | ``stalkerplayer/heads``
      | ``stalkerplayer/arkit``
    - `Face Mappings`_
  * - Body
    - | ``highpoly/character``
      | ``customnpcs``
      | ``customitems``
    - Mapped ``.mcsb`` files
    - `Body Mappings`_


.. seealso::

  `Assets Catalog`_ lists game resource locations by category.



----------------------------------------
Arms
----------------------------------------

``arms`` applies first-person weapon, item, and hands animations from ``.mcvd`` clips to ``.mcsb`` models.

Model and animation bones are matched by name.

Weapon animations use a weapon model and either the shared hands model ``highpoly/character_hands.mcsb`` or a custom hands model.

Custom hands models (``*_hands.mcsb``) are located alongside armor models under ``stalker/models/armor/``.

Some animations use hands only.

.. code-block:: console
   :caption: For example

   scfile animate arms "wpn_fp_akm.mcvd" "akm.mcsb" "hands.mcsb"
   scfile animate arms "wpn_fp_akm.mcvd" "akm.mcsb"
   scfile animate arms "wpn_fp_walkcycles.mcvd" "hands.mcsb"



----------------------------------------
Face
----------------------------------------

``face`` applies facial ``.mcvd`` clips to a head ``.mcsb`` model.

Models are matched by morph channel names.

.. code-block:: console
   :caption: For example

   scfile animate face "shaman.mcvd" "unique_shaman.mcsb"


.. seealso::

  Blender source files for 3D avatar facial mocap: `forum.exbo.net <3D Avatar Facial Mocap_>`_



----------------------------------------
Body
----------------------------------------

``body`` applies skeletal ``.mcal`` clips to body ``.mcsb`` model.

Models are matched by bone index.

``--raw`` keeps technical and duplicate clips.

.. note::

   ``MCAL`` (``.mcal``) support remains experimental.
   The format and practical workflows are not yet fully understood.
   Report any problem or idea for improvement in `Issues`_.

.. code-block:: console
   :caption: For example

   scfile animate body "pack.mcal" "origin.mcsb"
   scfile animate body "pack.mcal" "origin.mcsb" --raw
