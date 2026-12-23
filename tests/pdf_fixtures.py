"""Small, synthetic documents with known positions and distinct readings."""

from pathlib import Path

import pymupdf


def sample_pdf(path: Path, *, password: str | None = None) -> Path:
    with pymupdf.open() as doc:
        doc.set_metadata({"title": "Test instrument", "author": "Fixture"})
        for number in range(1, 6):
            page = doc.new_page(width=600, height=800)
            page.insert_text((30, 35), "Repeated running title")
            page.insert_text((30, 780), f"Page {number}   D-123 Rev. 12  03/2025")
            if number == 1:
                # Deliberately draw right column first and interleave the baselines.
                page.insert_text((320, 102), "Right column first.")
                page.insert_text((30, 104), "Left column first.")
                page.insert_text((320, 132), "Right column second.")
                page.insert_text((30, 134), "Left column second. Range 20°C.")
            if number in (4, 5):
                page.insert_text((30, 90), "Table 6: Operating limits")
                for x in (30, 330, 550):
                    page.draw_line((x, 100), (x, 190))
                for y in (100, 130, 190):
                    page.draw_line((30, y), (550, y))
                page.insert_text((35, 120), "Specification")
                page.insert_text((335, 120), "Rating")
                if number == 4:
                    page.insert_text((35, 153), "Output")
                    page.insert_text((335, 153), "12 V")
                else:
                    page.draw_line((175, 130), (175, 190))
                    page.draw_line((175, 160), (550, 160))
                    page.insert_text((35, 151), "Temperature")
                    page.insert_text((180, 151), "Product A")
                    page.insert_text((180, 181), "Product B")
                    page.insert_text((335, 151), "40°C")
                    page.insert_text((335, 181), "65°C")
        if password:
            doc.save(
                path,
                encryption=pymupdf.PDF_ENCRYPT_AES_256,
                user_pw=password,
                owner_pw=password,
            )
        else:
            doc.save(path)
    return path
