from dataclasses import dataclass, field


@dataclass
class LogicalRecord:
    identifier: str = ""
    members: list[str] = field(default_factory=list)
    topic: str = ""
    user_story: str = ""


def _clean_text(text: str) -> str:
    return " ".join(text.split()).strip()


def _is_member_id(text: str) -> bool:
    cleaned = _clean_text(text)

    return cleaned.startswith("NNM") and any(
        character.isdigit() for character in cleaned
    )


def _is_identifier(text: str) -> bool:
    cleaned = _clean_text(text)

    if not cleaned:
        return False

    if cleaned.isdigit():
        return True

    parts = cleaned.split()

    if len(parts) >= 2 and parts[-1].isdigit():
        return True

    return False


def _find_identifier(
    grouped_columns: dict[int, list[tuple]],
) -> str:
    for blocks in grouped_columns.values():
        for block in blocks:
            text = _clean_text(block[4])

            if text.isdigit():
                return text

    for blocks in grouped_columns.values():
        for block in blocks:
            text = _clean_text(block[4])

            if _is_identifier(text):
                return text

    return ""


def _extract_members(
    grouped_columns: dict[int, list[tuple]],
) -> list[str]:
    members = []

    for blocks in grouped_columns.values():
        for block in blocks:
            text = _clean_text(block[4])

            if _is_member_id(text):
                members.append(text)

    return members


def _extract_topic(
    grouped_columns: dict[int, list[tuple]],
) -> str:
    # The physical table geometry gives us the topic column.
    # Column 3 contains the topic in this table layout.
    topic_blocks = grouped_columns.get(3, [])

    topic_parts = []

    for block in topic_blocks:
        text = _clean_text(block[4])

        if text:
            topic_parts.append(text)

    return " ".join(topic_parts).strip()


def _extract_user_story(
    grouped_columns: dict[int, list[tuple]],
) -> str:
    # The physical table geometry gives us the user-story column.
    # Column 4 contains the user story in this table layout.
    story_blocks = grouped_columns.get(4, [])

    story_parts = []

    for block in story_blocks:
        text = _clean_text(block[4])

        if text:
            story_parts.append(text)

    return " ".join(story_parts).strip()


def reconstruct_record(
    grouped_columns: dict[int, list[tuple]],
) -> LogicalRecord:
    return LogicalRecord(
        identifier=_find_identifier(grouped_columns),
        members=_extract_members(grouped_columns),
        topic=_extract_topic(grouped_columns),
        user_story=_extract_user_story(grouped_columns),
    )


def merge_records(
    first: LogicalRecord,
    second: LogicalRecord,
) -> LogicalRecord:
    if (
        first.identifier
        and second.identifier
        and first.identifier != second.identifier
    ):
        raise ValueError(
            "Cannot merge records with different identifiers."
        )

    identifier = first.identifier or second.identifier

    members = list(first.members)

    for member in second.members:
        if member not in members:
            members.append(member)

    topic = first.topic or second.topic

    if first.topic and second.topic and first.topic != second.topic:
        topic = first.topic

    story_parts = []

    if first.user_story:
        story_parts.append(first.user_story)

    if second.user_story:
        story_parts.append(second.user_story)

    user_story = " ".join(story_parts).strip()

    return LogicalRecord(
        identifier=identifier,
        members=members,
        topic=topic,
        user_story=user_story,
    )