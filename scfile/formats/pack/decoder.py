from typing import override

from scfile.content import DocumentContent
from scfile.core import Decoder
from scfile.enums import ByteOrder, F, FileFormat


class PackDecoder(Decoder[DocumentContent]):
    format = FileFormat.PACK
    order = ByteOrder.BIG

    content_type = DocumentContent

    exportable = False

    @override
    def _parse(self):
        self.data.value = {
            "hash": self.io.prefixed(F.U32),
            "models": self.io.read().decode("utf-8", errors=self.io.errors).splitlines(),
        }
