"""
PROPERTIES Format.

:Name: **Java Properties**
:Handler: :class:`~scfile.formats.properties.decoder.PropertiesDecoder`
:Content: :class:`~scfile.content.base.DocumentContent`
:Suffix: ``.properties``
:Support: ``✅ FULL``

Usage Example::

    from scfile import formats

    with formats.PropertiesDecoder("config.properties") as config:
        data = config.decode()
"""

from .decoder import PropertiesDecoder


__all__ = ("PropertiesDecoder",)
