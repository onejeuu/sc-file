sc-file
==================================================

.. toctree::
  :maxdepth: 1

  usage/index
  faq
  formats
  compile

  api/index
  changelog


**scfile** is a program and library for converting proprietary STALCRAFT assets formats to standard ones.

  This is an **unofficial** project and is **not affiliated** with EXBO.



----------------------------------------
✨ Supported Formats
----------------------------------------

.. list-table::
  :header-rows: 1

  * - Type
    - Game formats
    - →
    - Standard formats
  * - 🧊 **Model**
    - ``.mcsb``, ``.efkmodel``
    - →
    - ``.obj`` / ``.glb`` / ``.fbx``
  * - 🌀 **Animation**
    - | ``.mcvd`` + ``.mcsb``,
      | ``.mcal`` + ``.mcsb``
    - →
    - ``.glb``
  * - 🧱 **Texture**
    - ``.ol``
    - →
    - ``.dds``
  * - 🖼️ **Image**
    - ``.mic``
    - →
    - ``.png``
  * - ⛰️ **Map region**
    - ``.mdat``
    - →
    - ``.mca``
  * - 🗺️ **Map tiles**
    - ``pda/*.ol``
    - →
    - ``.jpeg`` / ``.png``
  * - 🗃️ **TextureArray**
    - ``.texarr``
    - →
    - ``.zip``
  * - 📄 **NBT**
    - | ``itemnames.dat`` ``common``
      | ``prefs`` ``sd*``
    - →
    - ``.json``

:doc:`Details about formats → <formats>`


.. important::

  | **Reverse conversion** (``standard`` to ``game``) **is not available.**
  | :doc:`See FAQ for details → <faq>`



----------------------------------------
🚀 Usage
----------------------------------------

Download executable
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Choose a build on the `Releases page <Releases_>`_:

- **Windows:** ``Setup`` (recommended) or ``Portable``
- **Linux:** ``Portable``

  Portable builds unpack themselves to temp directory on every launch.

**Usage:**

- **Graphical interface:** launch ``scfile.exe``.
- **Drag and drop:** drag files or folders onto ``scfile.exe`` in File Explorer.
- **Command line:** run ``scfile.exe --help`` for commands and options.

.. code-block:: console
  :caption: For example

  scfile.exe model.mcsb -F glb --skeleton

| This exports the model and its armature to GLB.
| :doc:`Usage guide <usage/index>` for other options.


Install the Python package
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: console

  pip install sc-file
  pip install sc-file[gui]  # extra graphical interface

The base package includes only library and CLI.


Compile from source
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

See the :doc:`build guide <compile>` for development, contributions, and custom builds.



----------------------------------------
📖 Library
----------------------------------------

Install or update the package:

.. code-block:: console

  pip install sc-file -U


**Usage example:**

.. code-block:: python

  from scfile import convert, formats, Options

  # Detect the source format and convert it
  convert.auto("model.mcsb", options=Options(skeleton=True))

  # Use an explicit conversion and output path
  convert.mcsb_to_obj("model.mcsb", "output/model.obj")

  # Decode a known format and inspect its data
  with formats.McsbDecoder("model.mcsb") as mcsb:
      model = mcsb.decode()

  print([mesh.name for mesh in model.scene.meshes])
  print([bone.name for bone in model.scene.skeleton.bones])


:doc:`Complete library documentation → <api/index>`



----------------------------------------
🔗 Links
----------------------------------------

- ``📖`` **Project documentation:** `Project Navigation <Dev Docs_>`_
- ``❓`` **Questions?** Check :doc:`FAQ <faq>` or `contact me <TG_>`_
- ``🐛`` **Found a bug?** `Open an issue <Issues_>`_
- ``💻`` **Download executable:** `Latest release <Releases_>`_
- ``🔧`` **Compile from source:** :doc:`Build guide <compile>`
- ``❤️`` **Support development:** CloudTips_ · NOWPayments_


----------------------------------------
🤝 Acknowledgments
----------------------------------------

| ``kommunist2021`` · ``Art3mLapa`` · ``oarer`` · ``n1kodim`` · ``TeamDima`` · ``BoJIwEbNuK7``
| ``IExploitableMan`` · ``tuneyadecc`` · ``Hazart``

Thanks to everyone who reported issues, shared findings, or contributed ideas.
