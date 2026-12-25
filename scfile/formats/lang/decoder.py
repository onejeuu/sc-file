from scfile.enums import FileFormat

from ..properties import PropertiesDecoder


class LangDecoder(PropertiesDecoder):
    format = FileFormat.LANG
