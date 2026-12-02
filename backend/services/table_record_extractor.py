from dataclasses import dataclass

from backend.services.geometry_table_detector import (
    _detect_vertical_boundaries,
    _merge_nearby_vertical_boundaries,
    _detect_full_width_horizontal_boundaries,
    _merge_nearby_horizontal_boundaries,
)


@dataclass
class TableRecord:
    page_number: int
    row_number: int
    cells: list[str]

    def to_text(self) -> str:
        labels = [
            "State",
            "Districts",
            "Chief Minister",
            "Main / Official Language(s)",
            "Famous For",
        ]

        parts = []

        for label, value in zip(labels, self.cells):
            value = value.strip()

            if value:
                parts.append(f"{label}: {value}")

        return "\n".join(parts)


def _extract_words_from_cell(
    words: list[tuple],
    x0: float,
    y0: float,
    x1: float,
    y1: float,
) -> str:
    cell_words = [
        word[4]
        for word in words
        if word[0] >= x0
        and word[2] <= x1
        and word[1] >= y0
        and word[3] <= y1
    ]

    return " ".join(cell_words).strip()


def _is_valid_state_record(cells: list[str]) -> bool:
    if len(cells) != 5:
        return False

    state = cells[0].strip()

    if not state:
        return False

    if state.lower() == "state":
        return False

    if state.lower().startswith("counts and"):
        return False

    return bool(cells[1].strip() or cells[2].strip())


def extract_table_records(page, page_number: int) -> list[TableRecord]:
    vertical = _merge_nearby_vertical_boundaries(
        _detect_vertical_boundaries(page)
    )

    horizontal = _merge_nearby_horizontal_boundaries(
        _detect_full_width_horizontal_boundaries(page)
    )

    if len(vertical) < 2 or len(horizontal) < 2:
        return []

    vertical_positions = [
        boundary.x_position
        for boundary in vertical
    ]

    horizontal_positions = [
        boundary.y_position
        for boundary in horizontal
    ]

    words = page.get_text("words")

    records = []

    for row_number in range(len(horizontal_positions) - 1):
        y0 = horizontal_positions[row_number]
        y1 = horizontal_positions[row_number + 1]

        cells = []

        for column_number in range(
            len(vertical_positions) - 1
        ):
            x0 = vertical_positions[column_number]
            x1 = vertical_positions[column_number + 1]

            cells.append(
                _extract_words_from_cell(
                    words,
                    x0,
                    y0,
                    x1,
                    y1,
                )
            )

        if _is_valid_state_record(cells):
            records.append(
                TableRecord(
                    page_number=page_number,
                    row_number=row_number + 1,
                    cells=cells,
                )
            )

    return records
