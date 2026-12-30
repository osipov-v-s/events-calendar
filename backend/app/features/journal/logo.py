"""Embed one PNG on the cover using Excel 97–2003 OfficeArt records.

xlwt 1.3 only supports the earlier OBJ/IMDATA bitmap format. Modern Excel
can reject that format. BIFF8 stores the PNG once in the workbook drawing
group and references it from the cover worksheet.
"""

import base64
from struct import pack
from uuid import uuid4

import xlwt
from xlwt.BIFFRecords import BiffRecord


def art(kind, flags, data):
    return pack("<HHI", flags, kind, len(data)) + data


def record(kind, data):
    # Delegate BIFF CONTINUE splitting (8224-byte records) to xlwt.
    rec = BiffRecord()
    rec._REC_ID = kind
    rec._rec_data = data
    return rec.get()


class JournalBook(xlwt.Workbook):
    drawing_group = b""

    def _Workbook__sst_rec(self):
        # Insert before SST so xlwt accounts for the additional bytes in BOUNDSHEET.
        return self.drawing_group + super()._Workbook__sst_rec()

    def logo(self, sheet, data_url, left, right):
        prefix = "data:image/png;base64,"
        if not data_url.startswith(prefix):
            raise ValueError("Загрузите логотип повторно.")
        png = base64.b64decode(data_url[len(prefix) :], validate=True)
        if png[:8] != b"\x89PNG\r\n\x1a\n" or png[16:24] != pack(">II", 280, 200) or len(png) > 300000:
            raise ValueError("Загрузите логотип повторно.")

        uid = uuid4().bytes
        blip = art(0xF01E, 0x6E00, uid + b"\xff" + png)
        entry = pack("<BB16sHIII4B", 6, 6, uid, 0xFF, len(blip), 1, 0, 0, 0, 0, 0)
        store = art(0xF001, 0x1F, art(0xF007, 0x62, entry + blip))
        group = art(0xF006, 0, pack("<6I", 1026, 2, 2, 1, 1, 2))
        defaults = art(0xF00B, 0x33, bytes.fromhex("bf0008000800810141000008c00140000008"))
        colors = art(0xF11E, 0x40, pack("<4I", 0x0800000D, 0x0800000C, 0x08000017, 0x100000F7))
        self.drawing_group = record(0xEB, art(0xF000, 15, group + store + defaults + colors))

        root = art(0xF004, 15, art(0xF009, 1, bytes(16)) + art(0xF00A, 2, pack("<II", 1024, 5)))
        picture = art(0xF00A, 0x4B2, pack("<II", 1025, 0xA00))
        label = "Логотип\0".encode("utf-16le")
        props = [
            (0x007F, 0x01FB0000),
            (0x4104, 1),
            (0x013F, 0x60000),
            (0x01BF, 0x100000),
            (0x01FF, 0x80000),
            (0x033F, 0x180010),
            (0xC380, len(label)),
            (0x03BF, 0x20000),
        ]
        opts = art(0xF00B, 0x83, b"".join(pack("<HI", *p) for p in props) + label)
        # Anchor within the middle 20% of the cover. Account for Excel rounding the custom row heights on paper.
        anchor = art(0xF010, 0, pack("<9H", 2, left, 0, 2, 128, right, 0, 8, 235))
        shape = art(0xF004, 15, picture + opts + anchor + art(0xF011, 0, b""))
        drawing = art(0xF008, 16, pack("<II", 2, 1025)) + art(0xF003, 15, root + shape)
        obj = pack("<5H", 0x15, 18, 8, 1, 0x6011) + bytes(12)
        obj += pack("<6H", 7, 2, 0xFFFF, 8, 2, 0) + bytes(4)
        sheet._Worksheet__bmp_rec = record(0xEC, art(0xF002, 15, drawing)) + record(0x5D, obj)
