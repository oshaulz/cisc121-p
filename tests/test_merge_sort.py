"""Automated pytest suite for the TA Grading Queue Organizer (Merge Sort).

Python's built-in ``sorted()`` is used ONLY inside this test file to validate
our from-scratch Merge Sort implementation, as permitted by the guidelines.
"""

from __future__ import annotations

import ast
import random
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from merge_sort import (  # noqa: E402
    generate_random_submission,
    load_submissions_from_csv_text,
    load_submissions_from_file,
    load_submissions_from_json_text,
    merge_sort_only,
    merge_sort_with_steps,
    parse_timestamp,
    validate_submission,
)

DATA_DIR = ROOT_DIR / "data"


def _make_sub(sid: str, ts: str, fname: str = "a2.py", idx: int = 0):
    return validate_submission(
        sid, ts, fname, original_index=idx, uid=f"u-{idx}-{sid}"
    )


def test_empty_queue():
    result = merge_sort_with_steps([])
    assert result["sorted_queue"] == []
    assert result["stats"]["count"] == 0
    assert result["stats"]["comparisons"] == 0
    assert result["steps"][0]["phase"] == "done"


def test_single_submission():
    one = [_make_sub("20410001", "2026-10-14 12:00:00", "solo.py", 0)]
    result = merge_sort_with_steps(one)
    assert [r["student_id"] for r in result["sorted_queue"]] == ["20410001"]
    assert result["stats"]["comparisons"] == 0


def test_already_sorted_queue():
    items = [
        _make_sub("20400001", "2026-10-14 09:00:00", "a.py", 0),
        _make_sub("20400002", "2026-10-14 10:00:00", "b.py", 1),
        _make_sub("20400003", "2026-10-14 11:00:00", "c.py", 2),
        _make_sub("20400004", "2026-10-14 12:00:00", "d.py", 3),
    ]
    out = merge_sort_only(items)
    assert [x["student_id"] for x in out] == [
        "20400001",
        "20400002",
        "20400003",
        "20400004",
    ]


def test_reverse_sorted_csv_dataset():
    items = load_submissions_from_file(DATA_DIR / "reverse_submissions.csv")
    result = merge_sort_with_steps(items, descending=False)
    expected = sorted(items, key=lambda r: r["timestamp"])
    actual_ids = [r["student_id"] for r in result["sorted_queue"]]
    expected_ids = [r["student_id"] for r in expected]
    assert actual_ids == expected_ids
    assert actual_ids[0] == "20490001"
    assert actual_ids[-1] == "20490007"


def test_sample_csv_matches_reference_sort():
    items = load_submissions_from_file(DATA_DIR / "sample_submissions.csv")
    asc = merge_sort_with_steps(items, descending=False)["sorted_queue"]
    exp_asc = sorted(items, key=lambda r: r["timestamp"])
    assert [r["uid"] for r in asc] == [r["uid"] for r in exp_asc]

    desc = merge_sort_with_steps(items, descending=True)["sorted_queue"]
    exp_desc = sorted(items, key=lambda r: r["timestamp"], reverse=True)
    assert [r["uid"] for r in desc] == [r["uid"] for r in exp_desc]


def test_stability_with_exact_timestamp_ties_json():
    """Equal timestamps must preserve their original arrival order."""
    items = load_submissions_from_file(DATA_DIR / "ties_submissions.json")
    result = merge_sort_with_steps(items, descending=False)
    assert [r["student_id"] for r in result["sorted_queue"]] == [
        "20404404",  # 23:55:12
        "20402202",  # 23:58:30 (arrived before 20406606)
        "20406606",  # 23:58:30
        "20401101",  # 23:59:00 (arrived first)
        "20403303",  # 23:59:00 (arrived second)
        "20405505",  # 23:59:00 (arrived third)
    ]
    assert result["stats"]["ties_preserved"] >= 1


def test_all_identical_timestamps_stability():
    items = [
        _make_sub(f"2040000{i}", "2026-10-14 23:59:59", f"sub_{i}.py", i)
        for i in range(6)
    ]
    result = merge_sort_with_steps(items)
    assert [r["student_id"] for r in result["sorted_queue"]] == [
        f"2040000{i}" for i in range(6)
    ]
    assert result["stats"]["ties_preserved"] > 0


def test_randomized_property_checks():
    rng = random.Random(121)
    for size in (2, 3, 5, 11, 25):
        queue: list[dict] = []
        for _ in range(size):
            queue.append(generate_random_submission(queue, rng=rng))
        result = merge_sort_with_steps(queue, descending=False)
        ordered_ref = sorted(queue, key=lambda r: r["timestamp"])
        expected = [r["uid"] for r in ordered_ref]
        assert [r["uid"] for r in result["sorted_queue"]] == expected
        final_step = result["steps"][-1]
        assert final_step["phase"] == "done"
        assert [r["uid"] for r in final_step["array"]] == expected


def test_does_not_mutate_input_list():
    items = load_submissions_from_file(DATA_DIR / "sample_submissions.csv")
    original_ids = [r["student_id"] for r in items]
    merge_sort_with_steps(items)
    assert [r["student_id"] for r in items] == original_ids


def test_timestamp_formats_accepted():
    canon1, ts1 = parse_timestamp("2026-10-14 14:22:10")
    canon2, ts2 = parse_timestamp("2026-10-14T14:22:10")
    canon3, _ = parse_timestamp("2026-10-14 14:22")
    assert canon1 == "2026-10-14 14:22:10"
    assert canon2 == "2026-10-14 14:22:10"
    assert ts1 == ts2
    assert canon3 == "2026-10-14 14:22:00"


@pytest.mark.parametrize(
    "bad_time",
    ["", "   ", "not-a-date", "2026-13-40 99:99:99", "14/10/2026 12:00"],
)
def test_invalid_timestamps_raise(bad_time):
    with pytest.raises(ValueError):
        parse_timestamp(bad_time)


@pytest.mark.parametrize(
    "sid,ts,fname",
    [
        ("", "2026-10-14 12:00:00", "a2.py"),
        ("1", "2026-10-14 12:00:00", "a2.py"),
        ("204 1234", "2026-10-14 12:00:00", "a2.py"),
        ("20412345", "bad-timestamp", "a2.py"),
        ("20412345", "2026-10-14 12:00:00", ""),
        ("20412345", "2026-10-14 12:00:00", "../evil.py"),
        ("20412345", "2026-10-14 12:00:00", "dir/a2.py"),
    ],
)
def test_validate_submission_rejects_bad_inputs(sid, ts, fname):
    with pytest.raises(ValueError):
        validate_submission(sid, ts, fname)


def test_csv_import_validation_errors():
    with pytest.raises(ValueError, match="empty"):
        load_submissions_from_csv_text("   ")
    with pytest.raises(ValueError, match="missing required column"):
        load_submissions_from_csv_text("student_id,file_name\n20411111,a2.py")
    with pytest.raises(ValueError, match="Row 2"):
        load_submissions_from_csv_text(
            "student_id,submitted_at,file_name\n20411111,BAD_DATE,a2.py"
        )


def test_json_import_validation_errors():
    with pytest.raises(ValueError, match="Invalid JSON"):
        load_submissions_from_json_text("{bad json")
    with pytest.raises(ValueError, match="non-empty list"):
        load_submissions_from_json_text('{"student_id": "20411111"}')
    with pytest.raises(ValueError, match="non-empty list"):
        load_submissions_from_json_text("[]")


def test_no_builtin_sorting_used_in_production_modules():
    """Verify merge_sort.py and app.py never call sorted() or .sort()."""
    for module_name in ("merge_sort.py", "app.py"):
        source = (ROOT_DIR / module_name).read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    assert node.func.id != "sorted", (
                        f"sorted() in {module_name}"
                    )
                if isinstance(node.func, ast.Attribute):
                    assert node.func.attr != "sort", (
                        f".sort() in {module_name}"
                    )
