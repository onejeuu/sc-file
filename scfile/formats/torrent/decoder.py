from typing import override

from scfile.content import DocumentContent
from scfile.core import Decoder
from scfile.enums import ByteOrder, F, FileFormat


class TorrentDecoder(Decoder[DocumentContent]):
    format = FileFormat.TORRENT
    order = ByteOrder.BIG

    content_type = DocumentContent

    exportable = False

    @override
    def _parse(self):
        io = self.io

        total_files_size = io.value(F.U64)
        comment = io.string()
        trackers = [io.string() for _ in range(io.value(F.U32))]
        reserved = io.string()

        piece_length = io.value(F.U32)
        name = io.string()
        files = [
            {
                "path": io.string(),
                "size": io.value(F.I64),
                "sha1": io.read_exact(20),
            }
            for _ in range(io.value(F.U32))
        ]

        hashes = [io.read_exact(20) for _ in range(io.value(F.U32))]

        self.data.value = {
            "total_files_size": total_files_size,
            "comment": comment,
            "trackers": trackers,
            "reserved": reserved,
            "piece_length": piece_length,
            "name": name,
            "files": files,
            "hashes": hashes,
        }
