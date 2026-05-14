from collections import Counter

from personaforge.schemas.imports import ImportPreview, SenderStat, WxCliRecord


def build_import_preview(records: list[WxCliRecord]) -> ImportPreview:
    sender_stats: dict[str, SenderStat] = {}
    message_type_counts: Counter[str] = Counter()

    for record in records:
        display_name = record.sender_name or record.sender_id
        stat = sender_stats.setdefault(
            record.sender_id,
            SenderStat(sender_id=record.sender_id, display_name=display_name),
        )
        stat.message_count += 1
        if display_name != stat.display_name and display_name not in stat.aliases:
            stat.aliases.append(display_name)
        message_type_counts[record.message_type] += 1

    return ImportPreview(
        total_messages=len(records),
        sender_stats=sender_stats,
        message_type_stats=dict(message_type_counts),
    )
