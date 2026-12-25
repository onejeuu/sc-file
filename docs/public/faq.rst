❓ FAQ
==================================================

----------------------------------------
📌 General
----------------------------------------

Q: Is it safe to use this program?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Yes. Using this program to export assets is safe.

*Be careful when sharing this project on official communities,
as such tools may be undesirable and subject to moderation there.*


Q: Can I modify or replace game files?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Not recommended.

The `License Agreement <EXBO License_>`_ expressly prohibits modifying
game files except `allowed cases <EXBO Mods_>`_.
Violating this restriction may lead to ban.
There is no known safe threshold for a particular modification.
Avoid any changes that could provide in game advantages.


Q: Can files be encoded back into game formats?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

No. Reverse encoding is not available.

An open source encoder would let users alter client assets too easy.
It would lower the barrier to changes intended to gain an advantage.
It could also provoke stricter asset protection,
making legitimate extraction and research harder.
Public functionality therefore ends at unidirectional export.



----------------------------------------
🔄 Conversion
----------------------------------------

Q: Are game asset files encrypted?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Mostly not.

| Supported game formats are ordinary binary data in proprietary formats.
| Only some sensitive resources are encrypted and require a key.
| :doc:`Details about formats → <formats>`


Q: What does conversion actually do?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

| Usually, conversion transforms data between compatible formats.
| Some operations combine multiple source files.

.. code-block:: text
   :caption: Default pipeline

   Source game format → Decoder → Intermediate Content → Encoder → Output standard format



----------------------------------------
📦 Resources
----------------------------------------

Q: Where can I find <ResourceName>?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The `Assets Catalog`_ lists known resource locations grouped by subject area.

For more information:

- `Game Assets`_ describes resource organization and the virtual file system (VFS).
- `Game Formats`_ describes file formats and relationships between resources.

Some resources, including materials, shaders, colliders and vector graphics, are stored in encrypted ``XEON`` (``.xeon``) containers and are therefore unavailable.


Q: Why are encrypted resources not supported?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Some game resources are encrypted, including ``XEON`` (``.xeon``) bundles. Accessing their contents requires decryption keys, which are not distributed.

Distributing decryption keys or a way to obtain them would tie the program to the game's protection system.
Key changes would require program updates, while changes to how keys are stored or protected would require renewed investigation.
Publicly sharing a key retrieval mechanism could also encourage stronger protection measures.

Encrypted resource decoding is not currently planned.


Q: Can I export a complete 3D map?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Complete 3D map requires assembling map geometry and placing the corresponding game objects, with their models and materials.
Some of these resources are stored in encrypted ``XEON`` (``.xeon``) containers.

Convenient workflow would involve selecting map areas, gathering the required resources, previewing them and assembling the resulting scene.
This would require a dedicated tool with its own interface and workflow.

Complete 3D map export is not planned.


Q: What programs support ``.dds`` files?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Recommended viewers are XnView_ for general use and WTV_ as a lightweight alternative.


Q: How to convert ``.dds`` textures to ``.png``?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

You can use ImageMagick_ or FFmpeg_.

.. code-block:: bash
  :caption: ImageMagick

  magick convert input.dds output.png

.. code-block:: bash
  :caption: FFmpeg

  ffmpeg -i input.dds output.png


Q: Why do models have weird or black textures?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

In Blender, make sure node alpha mode is set to ``Channel Packed`` (`Screenshot <Alpha Mode_>`_).



----------------------------------------
🛠 Troubleshooting
----------------------------------------

Q: Game update broke <FileName> decoding!
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Game updates may introduce changes to resource formats that are not yet supported.

Check for a `newer release <Releases_>`_. If the problem persists, open an `issue <Issues_>`_ and attach the affected file so it can be investigated and support can be added.


Q: Why antivirus blocks ``scfile.exe``?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Microsoft SmartScreen may warn about a new or unsigned executable because it has not yet established a reputation.

VirusTotal combines results from multiple antivirus engines. An isolated generic heuristic detection can be a false positive.
This is a known issue with some executables built using PyInstaller, as noted in the `PyInstaller issue tracker <PyInstaller Issue_>`_.


Q: How do I report a bug?
^^^^^^^^^^^^^^^^^^^^^^^^^

`Open an issue <Issues_>`_ and include:

- What you did.
- What you expected and what happened.
- The related file, if applicable.

For questions and usage advice, use `Telegram <TG_>`_.



----------------------------------------
❤️ Support
----------------------------------------

If this tool has been useful, you can support its development by donation: CloudTips_ · NOWPayments_.
