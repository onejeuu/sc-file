"""
TORRENT Format.

:Name: **Torrent Binary**
:Handler: :class:`~scfile.formats.torrent.decoder.TorrentDecoder`
:Content: :class:`~scfile.content.base.DocumentContent`
:Suffix: ``.torrent.bin``
:Support: ``✅ FULL``

Usage Example::

    from scfile import formats

    with formats.TorrentDecoder("metadata.torrent.bin") as torrent:
        data = torrent.decode()
"""

from .decoder import TorrentDecoder


__all__ = ("TorrentDecoder",)
