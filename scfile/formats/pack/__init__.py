"""
PACK Format.

:Name: **Models List**
:Handler: :class:`~scfile.formats.pack.decoder.PackDecoder`
:Content: :class:`~scfile.content.base.DocumentContent`
:Suffix: ``.pack``
:Support: ``✅ FULL``

Usage Example::

    from scfile import formats

    with formats.PackDecoder("models.pack") as pack:
        data = pack.decode()
"""

from .decoder import PackDecoder


__all__ = ("PackDecoder",)
