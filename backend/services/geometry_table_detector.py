from dataclasses import dataclass
from pathlib import Path

import fitz


@dataclass
class VerticalBoundary:
    x_position: float
    y_start: float
    y_end: float


@dataclass
class HorizontalBoundary:
    y_position: float
    x_start: float
    x_end: float


@dataclass
class TableGeometry:
    page_number: int
    vertical_boundaries: list[VerticalBoundary]
    horizontal_boundaries: list[HorizontalBoundary]
    table_regions: list[tuple[float, float]]


def _detect_vertical_boundaries(page) -> list[VerticalBoundary]:
    boundaries = []

    for drawing in page.get_drawings():
        rect = drawing["rect"]

        width = abs(rect.x1 - rect.x0)
        height = abs(rect.y1 - rect.y0)

        # A tall, very narrow drawing represents
        # a vertical table boundary.
        if width < 2 and height > 100:
            boundaries.append(
                VerticalBoundary(
                    x_position=rect.x0,
                    y_start=rect.y0,
                    y_end=rect.y1,
                )
            )

    return boundaries


def _merge_nearby_vertical_boundaries(
    boundaries: list[VerticalBoundary],
    tolerance: float = 1.0,
) -> list[VerticalBoundary]:
    if not boundaries:
        return []

    sorted_boundaries = sorted(
        boundaries,
        key=lambda boundary: boundary.x_position,
    )

    merged = []

    current_group = [sorted_boundaries[0]]

    for boundary in sorted_boundaries[1:]:
        current_x = sum(
            item.x_position for item in current_group
        ) / len(current_group)

        if abs(boundary.x_position - current_x) <= tolerance:
            current_group.append(boundary)
        else:
            merged.append(
                VerticalBoundary(
                    x_position=sum(
                        item.x_position
                        for item in current_group
                    ) / len(current_group),
                    y_start=min(
                        item.y_start
                        for item in current_group
                    ),
                    y_end=max(
                        item.y_end
                        for item in current_group
                    ),
                )
            )

            current_group = [boundary]

    merged.append(
        VerticalBoundary(
            x_position=sum(
                item.x_position
                for item in current_group
            ) / len(current_group),
            y_start=min(
                item.y_start
                for item in current_group
            ),
            y_end=max(
                item.y_end
                for item in current_group
            ),
        )
    )

    return merged


def _detect_full_width_horizontal_boundaries(
    page,
    minimum_width_ratio: float = 0.80,
) -> list[HorizontalBoundary]:
    boundaries = []

    page_width = page.rect.width
    minimum_width = page_width * minimum_width_ratio

    for drawing in page.get_drawings():
        rect = drawing["rect"]

        width = abs(rect.x1 - rect.x0)
        height = abs(rect.y1 - rect.y0)

        # A long, very thin horizontal drawing represents
        # a major table boundary.
        if height < 2 and width >= minimum_width:
            boundaries.append(
                HorizontalBoundary(
                    y_position=rect.y0,
                    x_start=rect.x0,
                    x_end=rect.x1,
                )
            )

    return boundaries


def _merge_nearby_horizontal_boundaries(
    boundaries: list[HorizontalBoundary],
    tolerance: float = 1.0,
) -> list[HorizontalBoundary]:
    if not boundaries:
        return []

    sorted_boundaries = sorted(
        boundaries,
        key=lambda boundary: boundary.y_position,
    )

    merged = []

    current_group = [sorted_boundaries[0]]

    for boundary in sorted_boundaries[1:]:
        current_y = sum(
            item.y_position for item in current_group
        ) / len(current_group)

        if abs(boundary.y_position - current_y) <= tolerance:
            current_group.append(boundary)
        else:
            merged.append(
                HorizontalBoundary(
                    y_position=sum(
                        item.y_position
                        for item in current_group
                    ) / len(current_group),
                    x_start=min(
                        item.x_start
                        for item in current_group
                    ),
                    x_end=max(
                        item.x_end
                        for item in current_group
                    ),
                )
            )

            current_group = [boundary]

    merged.append(
        HorizontalBoundary(
            y_position=sum(
                item.y_position
                for item in current_group
            ) / len(current_group),
            x_start=min(
                item.x_start
                for item in current_group
            ),
            x_end=max(
                item.x_end
                for item in current_group
            ),
        )
    )

    return merged


def _build_table_regions(
    horizontal_boundaries: list[HorizontalBoundary],
    table_bottom: float,
) -> list[tuple[float, float]]:
    if len(horizontal_boundaries) < 2:
        return []

    sorted_boundaries = sorted(
        horizontal_boundaries,
        key=lambda boundary: boundary.y_position,
    )

    regions = []

    for index in range(1, len(sorted_boundaries)):
        start = sorted_boundaries[index - 1].y_position
        end = sorted_boundaries[index].y_position

        if end <= start:
            continue

        regions.append((start, end))

    # Add the final region only when there is a meaningful
    # amount of table content after the last boundary.
    last_boundary = sorted_boundaries[-1].y_position

    if table_bottom - last_boundary > 5:
        regions.append(
            (last_boundary, table_bottom)
        )

    return regions

def _extract_region_blocks(
    page,
    region: tuple[float, float],
) -> list[tuple]:
    y_start, y_end = region

    blocks = []

    for block in page.get_text("blocks"):
        text = block[4].strip()

        if not text:
            continue

        _, block_y_start, _, block_y_end = block[:4]

        if block_y_start >= y_start and block_y_end <= y_end:
            blocks.append(block)

    return sorted(
        blocks,
        key=lambda block: (
            block[1],
            block[0],
        ),
    )


def _assign_block_to_column(
    block: tuple,
    vertical_boundaries: list[VerticalBoundary],
) -> int | None:
    if len(vertical_boundaries) < 2:
        return None

    x0, _, x1, _ = block[:4]
    center_x = (x0 + x1) / 2

    sorted_boundaries = sorted(
        vertical_boundaries,
        key=lambda boundary: boundary.x_position,
    )

    for index in range(len(sorted_boundaries) - 1):
        left = sorted_boundaries[index].x_position
        right = sorted_boundaries[index + 1].x_position

        if left <= center_x <= right:
            return index + 1

    return None


def _group_region_blocks_by_column(
    blocks: list[tuple],
    vertical_boundaries: list[VerticalBoundary],
) -> dict[int, list[tuple]]:
    grouped: dict[int, list[tuple]] = {}

    for block in blocks:
        column_number = _assign_block_to_column(
            block,
            vertical_boundaries,
        )

        if column_number is None:
            continue

        grouped.setdefault(
            column_number,
            [],
        ).append(block)

    for column_number in grouped:
        grouped[column_number].sort(
            key=lambda block: (
                block[1],
                block[0],
            )
        )

    return grouped