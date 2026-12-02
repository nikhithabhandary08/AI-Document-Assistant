from pathlib import Path

import fitz

from backend.services.geometry_table_detector import (
    _detect_full_width_horizontal_boundaries,
    _merge_nearby_horizontal_boundaries,
    _build_table_regions,
    _detect_vertical_boundaries,
    _merge_nearby_vertical_boundaries,
    _extract_region_blocks,
    _group_region_blocks_by_column,
)

from backend.services.logical_record_reconstructor import (
    LogicalRecord,
    reconstruct_record,
    merge_records,
)


def _get_page_geometry(page):
    horizontal_boundaries = (
        _merge_nearby_horizontal_boundaries(
            _detect_full_width_horizontal_boundaries(page)
        )
    )

    vertical_boundaries = (
        _merge_nearby_vertical_boundaries(
            _detect_vertical_boundaries(page)
        )
    )

    if vertical_boundaries:
        table_bottom = max(
            boundary.y_end
            for boundary in vertical_boundaries
        )
    else:
        table_bottom = page.rect.height

    return (
        horizontal_boundaries,
        vertical_boundaries,
        table_bottom,
    )


def _extract_blocks_before_y(
    page,
    y_end: float,
):
    blocks = []

    for block in page.get_text("blocks"):
        text = block[4].strip()

        if not text:
            continue

        if block[3] <= y_end:
            blocks.append(block)

    return sorted(
        blocks,
        key=lambda block: (block[1], block[0]),
    )


def _build_record_from_blocks(
    blocks,
    vertical_boundaries,
) -> LogicalRecord | None:
    if not blocks:
        return None

    grouped = _group_region_blocks_by_column(
        blocks,
        vertical_boundaries,
    )

    if not grouped:
        return None

    return reconstruct_record(grouped)


def _extract_top_record(
    page,
    first_boundary_y: float,
    vertical_boundaries,
) -> LogicalRecord | None:
    blocks = _extract_blocks_before_y(
        page,
        first_boundary_y,
    )

    if not blocks:
        return None

    record = _build_record_from_blocks(
        blocks,
        vertical_boundaries,
    )

    if record is None:
        return None

    if not record.identifier:
        return None

    return record


def _extract_top_continuation(
    page,
    first_boundary_y: float,
    vertical_boundaries,
) -> LogicalRecord | None:
    """
    Extract content before the first table boundary when it does
    not contain a new record identifier.

    This handles a table row that continues onto the next page
    without repeating its identifier.
    """

    blocks = _extract_blocks_before_y(
        page,
        first_boundary_y,
    )

    if not blocks:
        return None

    grouped = _group_region_blocks_by_column(
        blocks,
        vertical_boundaries,
    )

    if not grouped:
        return None

    record = reconstruct_record(grouped)

    if record is None:
        return None

    # If an identifier exists, this is a new record rather than
    # continuation content.
    if record.identifier:
        return None

    if (
        not record.members
        and not record.topic
        and not record.user_story
    ):
        return None

    return record


def _extract_region_record(
    page,
    region,
    vertical_boundaries,
) -> LogicalRecord | None:
    blocks = _extract_region_blocks(
        page,
        region,
    )

    if not blocks:
        return None

    grouped = _group_region_blocks_by_column(
        blocks,
        vertical_boundaries,
    )

    if not grouped:
        return None

    record = reconstruct_record(grouped)

    if record is None:
        return None

    if not record.identifier:
        return None

    return record


def _merge_continuation(
    previous: LogicalRecord,
    continuation: LogicalRecord,
) -> LogicalRecord:
    return merge_records(
        previous,
        continuation,
    )


def extract_logical_records(
    pdf_path: str,
) -> list[LogicalRecord]:
    pdf_file = Path(pdf_path)

    if not pdf_file.exists():
        raise FileNotFoundError(
            f"PDF not found: {pdf_path}"
        )

    document = fitz.open(pdf_file)

    records: list[LogicalRecord] = []

    try:
        for page_number in range(len(document)):
            page = document[page_number]

            (
                horizontal_boundaries,
                vertical_boundaries,
                table_bottom,
            ) = _get_page_geometry(page)

            if len(horizontal_boundaries) < 2:
                continue

            regions = _build_table_regions(
                horizontal_boundaries,
                table_bottom,
            )

            if not regions:
                continue

            first_boundary_y = regions[0][0]

            # -------------------------------------------------
            # Content before the first table region
            # -------------------------------------------------

            top_record = _extract_top_record(
                page,
                first_boundary_y,
                vertical_boundaries,
            )

            if top_record is not None:
                if (
                    records
                    and records[-1].identifier
                    == top_record.identifier
                ):
                    records[-1] = merge_records(
                        records[-1],
                        top_record,
                    )
                else:
                    records.append(top_record)

            else:
                # No new identifier was found at the top.
                # Treat the content as a continuation of the
                # previous logical record.
                continuation = _extract_top_continuation(
                    page,
                    first_boundary_y,
                    vertical_boundaries,
                )

                if continuation is not None and records:
                    records[-1] = _merge_continuation(
                        records[-1],
                        continuation,
                    )

            # -------------------------------------------------
            # Normal table regions
            # -------------------------------------------------

            for region in regions:
                record = _extract_region_record(
                    page,
                    region,
                    vertical_boundaries,
                )

                if record is None:
                    continue

                if (
                    records
                    and records[-1].identifier
                    == record.identifier
                ):
                    records[-1] = merge_records(
                        records[-1],
                        record,
                    )
                else:
                    records.append(record)

    finally:
        document.close()

    return records