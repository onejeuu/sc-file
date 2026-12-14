import struct
import zlib
from io import BytesIO
from typing import override

from scfile.content import RegionContent
from scfile.core import Encoder
from scfile.enums import ByteOrder, FileFormat
from scfile.io.base import StructWriter

from . import mappings, payload


TIMESTAMPS: bytes = struct.pack(">I", 0) * 1024
COMPRESSION_LEVEL: int = 3


class McaEncoder(Encoder[RegionContent]):
    format = FileFormat.MCA
    order = ByteOrder.BIG
    prefix = "r."

    content_type = RegionContent

    @override
    def _requirements(self):
        return {
            mappings.RESOURCE_KEY: lambda: mappings.build(self.options.mca_mappings),
        }

    @override
    def _serialize(self):
        mapping, byte_mapping = self.resources[mappings.RESOURCE_KEY]

        output = self.io
        if "a" in getattr(output.stream, "mode", ""):
            # Append mode ignores seeks when writing, so patch the header in memory.
            output = StructWriter(BytesIO(), order=self.order)

        # Create region header
        header_start = output.tell()
        location_table = bytearray(4096)
        output.write(bytes(location_table))
        output.write(TIMESTAMPS)

        marker = b"\x02"
        marker_size = len(marker)

        current_sector = 2
        section_cache: dict[bytes, tuple[bytes, bytes, bytes]] = {}

        for chunk in self.data.chunks:
            # Resolve world coordinates
            local_x, local_z = chunk.index % 32, chunk.index // 32
            chunk_x, chunk_z = self.data.x * 32 + local_x, self.data.z * 32 + local_z

            # Encode chunk
            compressed = zlib.compress(
                payload.chunk(
                    chunk_x,
                    chunk_z,
                    chunk,
                    biomes=self.options.mdat_biomes,
                    materials=self.options.mdat_materials,
                    mapping=mapping,
                    byte_mapping=byte_mapping,
                    section_cache=section_cache,
                ),
                level=COMPRESSION_LEVEL,
            )
            record = struct.pack(">I", marker_size + len(compressed)) + marker + compressed

            # Pad sector
            record_size = len(record)
            sector_count = (record_size + 4096 - 1) // 4096
            output.write(record)

            padding = (sector_count * 4096) - record_size
            output.write(b"\x00" * padding)

            # Update chunk location
            entry = (local_x + local_z * 32) * 4
            location = (current_sector << 8) | sector_count
            location_table[entry : entry + 4] = location.to_bytes(4, "big")

            current_sector += sector_count

        end = output.tell()
        output.seek(header_start)
        output.write(bytes(location_table))
        output.seek(end)

        if output is not self.io:
            self.io.write(output.to_bytes())
