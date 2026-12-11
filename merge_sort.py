"""Core Merge Sort engine and validation for the TA Grading Queue Organizer.

Merge Sort is implemented from scratch without ``sorted()`` or ``list.sort()``.
Equal timestamps are broken stably so earlier arrivals stay first in the queue.
"""

from __future__ import annotations

import csv
import io
import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

TIMESTAMP_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
)
CANONICAL_FMT = "%Y-%m-%d %H:%M:%S"
SAMPLE_FILES = (
    "a2_merge.py",
    "cisc121_queue.py",
    "lab2_sort.py",
    "grading_app.py",
    "a2_final.py",
    "hw2_solution.py",
)


def parse_timestamp(raw_value: Any) -> tuple[str, float]:
    """Validate a timestamp string and return ``(canonical_str, epoch)``."""
    text = "" if raw_value is None else str(raw_value).strip()
    if not text:
        raise ValueError(
            "Submission time is required (format: YYYY-MM-DD HH:MM:SS)."
        )

    for fmt in TIMESTAMP_FORMATS:
        try:
            dt = datetime.strptime(text, fmt)
            return dt.strftime(CANONICAL_FMT), dt.timestamp()
        except ValueError:
            continue

    raise ValueError(
        f"Invalid time '{text}'. Use YYYY-MM-DD HH:MM:SS "
        "(e.g., 2026-10-14 14:22:10)."
    )


def validate_submission(
    student_id: Any,
    submitted_at: Any,
    file_name: Any,
    original_index: int = 0,
    uid: str = "",
) -> dict[str, Any]:
    """Validate and normalize a single submission record."""
    sid = "" if student_id is None else str(student_id).strip()
    if len(sid) < 2 or len(sid) > 20:
        raise ValueError(
            "Student ID must be 2-20 characters (e.g., 20418912)."
        )
    for ch in sid:
        if not (ch.isalnum() or ch in ("-", "_")):
            raise ValueError(
                f"Student ID '{sid}' has invalid character '{ch}'. "
                "Use letters, digits, '-' or '_'."
            )

    canonical_time, epoch = parse_timestamp(submitted_at)

    fname = "" if file_name is None else str(file_name).strip()
    if not fname or len(fname) > 80:
        raise ValueError("File name must be 1-80 characters (e.g., a2.py).")
    if "/" in fname or "\\" in fname or ".." in fname or "\x00" in fname:
        raise ValueError(
            f"Invalid file name '{fname}'. Do not include slashes or '..'."
        )
    if not any(ch.isalnum() for ch in fname):
        raise ValueError(
            f"File name '{fname}' must contain letters or digits."
        )

    return {
        "uid": uid or f"sub-{original_index + 1}-{sid}",
        "student_id": sid,
        "submitted_at": canonical_time,
        "timestamp": epoch,
        "file_name": fname,
        "original_index": original_index,
    }


def generate_random_submission(
    queue: list[dict[str, Any]],
    rng: random.Random | None = None,
) -> dict[str, Any]:
    """Generate a realistic student submission to insert into the queue."""
    gen = rng if rng is not None else random.Random()
    existing_ids = {rec["student_id"] for rec in queue}

    student_id = f"204{gen.randint(10000, 99999)}"
    for _ in range(50):
        if student_id not in existing_ids:
            break
        student_id = f"204{gen.randint(10000, 99999)}"

    if queue:
        timestamps = [rec["timestamp"] for rec in queue]
        low_ts, high_ts = min(timestamps), max(timestamps)
        if gen.random() < 0.20:
            # Occasional exact tie to demonstrate Merge Sort stability.
            dt = datetime.fromtimestamp(gen.choice(timestamps))
        else:
            span = max(3600.0, high_ts - low_ts)
            start_ts = low_ts - span * 0.25
            end_ts = high_ts + span * 0.25
            dt = datetime.fromtimestamp(int(gen.uniform(start_ts, end_ts)))
    else:
        base = datetime(2026, 10, 14, 10, 0, 0)
        dt = base + timedelta(seconds=gen.randint(0, 6 * 3600))

    fname = gen.choice(SAMPLE_FILES)
    idx = len(queue)
    uid = f"sub-{idx + 1}-{student_id}-{gen.randint(100, 999)}"
    return validate_submission(
        student_id=student_id,
        submitted_at=dt.strftime(CANONICAL_FMT),
        file_name=fname,
        original_index=idx,
        uid=uid,
    )


def load_submissions_from_csv_text(csv_text: str) -> list[dict[str, Any]]:
    """Parse and validate submission rows from CSV text."""
    if not csv_text or not csv_text.strip():
        raise ValueError("CSV content is empty.")

    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        raise ValueError("CSV is missing a header row.")

    headers = [h.strip() for h in reader.fieldnames]
    for col in ("student_id", "submitted_at", "file_name"):
        if col not in headers:
            raise ValueError(
                f"CSV is missing required column '{col}'. "
                "Expected: student_id, submitted_at, file_name."
            )

    records: list[dict[str, Any]] = []
    for row_num, raw_row in enumerate(reader, start=2):
        row = {k.strip(): v for k, v in raw_row.items() if k is not None}
        if not any(str(v or "").strip() for v in row.values()):
            continue
        sid_clean = str(row.get("student_id", "")).strip()
        try:
            rec = validate_submission(
                row.get("student_id"),
                row.get("submitted_at"),
                row.get("file_name"),
                original_index=len(records),
                uid=f"csv-{len(records) + 1}-{sid_clean}",
            )
            records.append(rec)
        except ValueError as exc:
            raise ValueError(f"Row {row_num}: {exc}") from exc

    if not records:
        raise ValueError("CSV has a header but no submission rows.")
    return records


def load_submissions_from_json_text(json_text: str) -> list[dict[str, Any]]:
    """Parse and validate submission objects from JSON text."""
    if not json_text or not json_text.strip():
        raise ValueError("JSON content is empty.")
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON: {exc.msg} (line {exc.lineno})."
        ) from exc

    if not isinstance(data, list) or not data:
        raise ValueError(
            "JSON must be a non-empty list of submission objects."
        )

    records: list[dict[str, Any]] = []
    for idx, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Item #{idx} must be a JSON object.")
        sid_clean = str(item.get("student_id", "")).strip()
        try:
            rec = validate_submission(
                item.get("student_id"),
                item.get("submitted_at"),
                item.get("file_name"),
                original_index=len(records),
                uid=f"json-{len(records) + 1}-{sid_clean}",
            )
            records.append(rec)
        except ValueError as exc:
            raise ValueError(f"Item #{idx}: {exc}") from exc
    return records


def load_submissions_from_file(file_path: str | Path) -> list[dict[str, Any]]:
    """Load and validate a ``.csv`` or ``.json`` submission file."""
    path = Path(file_path)
    if not path.exists():
        raise ValueError(f"Dataset file not found: {path}")

    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return load_submissions_from_csv_text(text)
    if suffix == ".json":
        return load_submissions_from_json_text(text)
    raise ValueError(f"Unsupported format '{suffix}'. Upload .csv or .json.")


def _snapshot(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return an independent shallow copy of a submission list."""
    return [dict(rec) for rec in records]


def merge_sort_with_steps(
    submissions: list[dict[str, Any]],
    descending: bool = False,
) -> dict[str, Any]:
    """Sort submissions by ``submitted_at`` using Merge Sort and trace steps.

    Args:
        submissions: List of submission dicts to order.
        descending: False for Earliest First (FIFO), True for Latest First.

    Returns:
        Dict with keys ``sorted_queue``, ``steps``, ``stats``, ``descending``.
    """
    working = [
        validate_submission(
            rec["student_id"],
            rec["submitted_at"],
            rec["file_name"],
            original_index=idx,
            uid=rec.get("uid", f"sub-{idx + 1}-{rec['student_id']}"),
        )
        for idx, rec in enumerate(submissions)
    ]

    n = len(working)
    steps: list[dict[str, Any]] = []
    stats = {
        "count": n,
        "comparisons": 0,
        "moves": 0,
        "ties_preserved": 0,
        "max_depth": 0,
    }

    def add_step(phase: str, title: str, note: str, **extra: Any) -> None:
        steps.append(
            {
                "step_num": len(steps),
                "phase": phase,
                "title": title,
                "explanation": note,
                "array": _snapshot(working),
                "active_range": extra.get("active_range"),
                "left_range": extra.get("left_range"),
                "right_range": extra.get("right_range"),
                "left_buffer": _snapshot(extra.get("left_buffer", [])),
                "right_buffer": _snapshot(extra.get("right_buffer", [])),
                "merged_buffer": _snapshot(extra.get("merged_buffer", [])),
                "left_ptr": extra.get("left_ptr", -1),
                "right_ptr": extra.get("right_ptr", -1),
                "comparing_uids": list(extra.get("comparing_uids", [])),
                "placed_index": extra.get("placed_index"),
                "moved_from": extra.get("moved_from"),
                "sorted_indices": list(extra.get("sorted_indices", [])),
                "depth": extra.get("depth", 0),
                "comparisons": stats["comparisons"],
                "moves": stats["moves"],
                "ties_preserved": stats["ties_preserved"],
                "compare_detail": extra.get("compare_detail"),
            }
        )

    order_label = "Latest First" if descending else "Earliest First (FIFO)"

    # Edge cases: 0 or 1 submission is already sorted.
    if n == 0:
        add_step(
            "done",
            "Empty Queue",
            "No submissions to sort. Add a submission or choose a preset.",
        )
        return {
            "sorted_queue": [],
            "steps": steps,
            "stats": stats,
            "descending": descending,
        }

    if n == 1:
        only = working[0]
        add_step(
            "done",
            "Base Case - 1 Submission",
            f"1 submission ({only['student_id']} @ {only['submitted_at']}) "
            "is already sorted (0 comparisons).",
            active_range=(0, 0),
            sorted_indices=[0],
        )
        return {
            "sorted_queue": _snapshot(working),
            "steps": steps,
            "stats": stats,
            "descending": descending,
        }

    add_step(
        "start",
        "Initial Unsorted Queue",
        f"Running Merge Sort on {n} submissions ({order_label}). "
        "Split into halves, then merge sorted halves together.",
        active_range=(0, n - 1),
    )

    def _merge(left: int, mid: int, right: int, depth: int) -> None:
        """Merge sorted slices working[left..mid] and working[mid+1..right]."""
        left_half = _snapshot(working[left : mid + 1])
        right_half = _snapshot(working[mid + 1 : right + 1])
        start_pos = {working[p]["uid"]: p for p in range(left, right + 1)}

        merged: list[dict[str, Any]] = []
        placed_indices: list[int] = []
        i, j, write_idx = 0, 0, left

        # Compare front items of left_half and right_half until one empties.
        while i < len(left_half) and j < len(right_half):
            left_item, right_item = left_half[i], right_half[j]
            stats["comparisons"] += 1
            is_tie = left_item["timestamp"] == right_item["timestamp"]

            # <= (or >= descending) guarantees stability on equal timestamps.
            if not descending:
                pick_left = left_item["timestamp"] <= right_item["timestamp"]
                op = "==" if is_tie else ("<" if pick_left else ">")
            else:
                pick_left = left_item["timestamp"] >= right_item["timestamp"]
                op = "==" if is_tie else (">" if pick_left else "<")

            if is_tie:
                stats["ties_preserved"] += 1

            side = "Left" if pick_left else "Right"
            winner = left_item if pick_left else right_item

            if is_tie:
                reason = (
                    f"Tie at {left_item['submitted_at']}! Pick Left "
                    f"({left_item['student_id']}) to preserve arrival order."
                )
            else:
                reason = (
                    f"Compare Left ({left_item['student_id']} @ "
                    f"{left_item['submitted_at'][11:]}) vs Right "
                    f"({right_item['student_id']} @ "
                    f"{right_item['submitted_at'][11:]}) -> pick {side}."
                )

            add_step(
                "compare",
                f"Compare Fronts -> Pick {side}",
                reason,
                active_range=(left, right),
                left_range=(left, mid),
                right_range=(mid + 1, right),
                left_buffer=left_half,
                right_buffer=right_half,
                merged_buffer=merged,
                left_ptr=i,
                right_ptr=j,
                comparing_uids=[left_item["uid"], right_item["uid"]],
                sorted_indices=placed_indices,
                depth=depth,
                compare_detail={
                    "left_student": left_item["student_id"],
                    "left_time": left_item["submitted_at"][11:],
                    "right_student": right_item["student_id"],
                    "right_time": right_item["submitted_at"][11:],
                    "operator": op,
                    "winner": side,
                    "is_tie": is_tie,
                },
            )

            prev = start_pos[winner["uid"]]
            working[write_idx] = dict(winner)
            merged.append(dict(winner))
            placed_indices.append(write_idx)
            stats["moves"] += 1
            if pick_left:
                i += 1
            else:
                j += 1

            shift = (
                f"#{prev} -> #{write_idx}"
                if prev != write_idx
                else f"kept #{write_idx}"
            )
            add_step(
                "place",
                f"Place {winner['student_id']} at #{write_idx}",
                f"Placed {winner['student_id']} ({winner['file_name']}) "
                f"into slot #{write_idx} ({shift}).",
                active_range=(left, right),
                left_range=(left, mid),
                right_range=(mid + 1, right),
                left_buffer=left_half,
                right_buffer=right_half,
                merged_buffer=merged,
                left_ptr=i,
                right_ptr=j,
                placed_index=write_idx,
                moved_from=prev,
                sorted_indices=placed_indices,
                depth=depth,
            )
            write_idx += 1

        # Copy any remaining items from Left or Right (already sorted).
        halves = (("Left", left_half, "i"), ("Right", right_half, "j"))
        for side, buf, ptr_name in halves:
            while (i if ptr_name == "i" else j) < len(buf):
                item = buf[i] if ptr_name == "i" else buf[j]
                prev = start_pos[item["uid"]]
                working[write_idx] = dict(item)
                merged.append(dict(item))
                placed_indices.append(write_idx)
                stats["moves"] += 1
                if ptr_name == "i":
                    i += 1
                else:
                    j += 1

                add_step(
                    "copy_remaining",
                    f"Copy Remaining {side} -> #{write_idx}",
                    f"Other half empty; copy {item['student_id']} "
                    f"({item['submitted_at'][11:]}) into slot #{write_idx}.",
                    active_range=(left, right),
                    left_range=(left, mid),
                    right_range=(mid + 1, right),
                    left_buffer=left_half,
                    right_buffer=right_half,
                    merged_buffer=merged,
                    left_ptr=i,
                    right_ptr=j,
                    placed_index=write_idx,
                    moved_from=prev,
                    sorted_indices=placed_indices,
                    depth=depth,
                )
                write_idx += 1

        add_step(
            "merge_done",
            f"Merged [{left}..{right}]",
            f"Sub-queue [{left}..{right}] is now sorted.",
            active_range=(left, right),
            sorted_indices=list(range(left, right + 1)),
            depth=depth,
        )

    def _divide_and_sort(left: int, right: int, depth: int) -> None:
        """Recursively split working[left..right], then merge sorted halves."""
        stats["max_depth"] = max(stats["max_depth"], depth)
        if left >= right:
            return

        mid = (left + right) // 2
        span = right - left + 1
        add_step(
            "split",
            f"Divide [{left}..{right}] into [{left}..{mid}] and "
            f"[{mid + 1}..{right}]",
            f"Depth {depth}: split {span} items at midpoint {mid}.",
            active_range=(left, right),
            left_range=(left, mid),
            right_range=(mid + 1, right),
            depth=depth,
        )
        _divide_and_sort(left, mid, depth + 1)
        _divide_and_sort(mid + 1, right, depth + 1)
        _merge(left, mid, right, depth)

    _divide_and_sort(0, n - 1, depth=1)

    first = working[0]
    add_step(
        "done",
        "Merge Sort Complete!",
        f"Sorted {n} submissions ({order_label}) in {stats['comparisons']} "
        f"comparisons and {stats['moves']} placements. "
        f"Next to grade: {first['student_id']} ({first['file_name']}).",
        active_range=(0, n - 1),
        sorted_indices=list(range(n)),
        depth=0,
    )

    return {
        "sorted_queue": _snapshot(working),
        "steps": steps,
        "stats": stats,
        "descending": descending,
    }


def merge_sort_only(
    submissions: list[dict[str, Any]],
    descending: bool = False,
) -> list[dict[str, Any]]:
    """Return only the sorted list of submission dicts."""
    result = merge_sort_with_steps(submissions, descending=descending)
    return result["sorted_queue"]
