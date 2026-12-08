"""Helpers for parsing and selecting entry rank ranges."""

from __future__ import annotations

import sys

from gfd2anki.entries import BasicEntry


def parse_rank_range(range_value: str) -> tuple[int, int]:
    """Parse a START,END rank range (inclusive)."""
    parts = range_value.split(",")
    if len(parts) != 2:
        raise ValueError(
            "Invalid --range value. Expected format START,END (e.g. 1,12). "
            f"Got: {range_value!r}"
        )

    start_text, end_text = (part.strip() for part in parts)
    if not start_text or not end_text:
        raise ValueError(
            "Invalid --range value. START and END must be integers (e.g. 1,12). "
            f"Got: {range_value!r}"
        )

    try:
        start = int(start_text)
        end = int(end_text)
    except ValueError as exc:
        raise ValueError(
            "Invalid --range value. START and END must be integers (e.g. 1,12). "
            f"Got: {range_value!r}"
        ) from exc

    if start < 1 or end < 1:
        raise ValueError(
            f"Invalid --range value. START and END must be >= 1. Got: {range_value!r}"
        )
    if start > end:
        raise ValueError(
            f"Invalid --range value. START must be <= END. Got: {range_value!r}"
        )

    return start, end


def confirm_action(message: str, *, prompt: str) -> None:
    """Ask the user for confirmation; exit loudly if not confirmed."""
    print(message, file=sys.stderr)
    try:
        answer = input(prompt)
    except EOFError:
        answer = ""

    if answer.strip().lower() not in {"y", "yes"}:
        raise SystemExit("Aborted by user.")


def select_entries_for_processing(
    entries: list[BasicEntry],
    rank_range_value: str | None,
    *,
    large_range_threshold: int,
) -> list[BasicEntry]:
    """Select entries to process, applying range validation and confirmations."""
    if rank_range_value is None:
        confirm_action(
            "WARNING: No --range was provided. "
            f"This will process all {len(entries)} entries and may take a long time.",
            prompt="Continue processing all entries? [y/N]: ",
        )
        return entries

    start_rank, end_rank = parse_rank_range(rank_range_value)
    expected_ranks = list(range(start_rank, end_rank + 1))
    entries_by_rank = {entry.frequency_rank: entry for entry in entries}

    missing_ranks = [rank for rank in expected_ranks if rank not in entries_by_rank]
    if missing_ranks:
        preview = ", ".join(str(rank) for rank in missing_ranks[:10])
        suffix = "" if len(missing_ranks) <= 10 else ", ..."
        raise ValueError(
            "Cannot process --range "
            f"{start_rank},{end_rank}: missing {len(missing_ranks)} rank(s) in input JSON "
            f"({preview}{suffix})."
        )

    selected_entries = [entries_by_rank[rank] for rank in expected_ranks]
    selected_count = len(selected_entries)

    if selected_count > large_range_threshold:
        confirm_action(
            "WARNING: The selected --range "
            f"{start_rank},{end_rank} will process {selected_count} entries and may take a long time.",
            prompt="Continue processing this range? [y/N]: ",
        )

    return selected_entries
