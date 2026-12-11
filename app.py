"""Gradio GUI for the CISC 121 TA Grading Queue Organizer (Merge Sort).

Run locally with ``python app.py`` or deploy on Render (binds to ``PORT``).
"""

from __future__ import annotations

import html
import math
import os
from pathlib import Path
from typing import Any

import gradio as gr

from merge_sort import (
    generate_random_submission,
    load_submissions_from_file,
    merge_sort_with_steps,
    validate_submission,
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CSS_PATH = BASE_DIR / "assets" / "style.css"

PRESETS: dict[str, str] = {
    "Mixed Arrival (8, CSV)": str(DATA_DIR / "sample_submissions.csv"),
    "Exact Ties (6, JSON)": str(DATA_DIR / "ties_submissions.json"),
    "Reverse Order (7, CSV)": str(DATA_DIR / "reverse_submissions.csv"),
    "Single Item (1)": "__SINGLE__",
    "Empty Queue (0)": "__EMPTY__",
}
DEFAULT_PRESET = "Mixed Arrival (8, CSV)"
SPEEDS = {"Slow (1.1s)": 1.1, "Normal (0.6s)": 0.6, "Fast (0.25s)": 0.25}


def load_preset(preset_name: str) -> list[dict[str, Any]]:
    """Return submissions for the selected preset dataset."""
    target = PRESETS.get(preset_name, PRESETS[DEFAULT_PRESET])
    if target == "__EMPTY__":
        return []
    if target == "__SINGLE__":
        return [
            validate_submission(
                "20410001", "2026-10-14 12:00:00", "solo.py", 0, "single-1"
            )
        ]
    return load_submissions_from_file(target)


def _status_html(message: str, is_error: bool = False) -> str:
    cls = "msg-err" if is_error else "msg-ok"
    icon = "⚠️" if is_error else "✅"
    return f'<div class="{cls}">{icon} {html.escape(message)}</div>'


def _legend_html() -> str:
    items = (
        ("#6366f1", "Left Half"),
        ("#8b5cf6", "Right Half"),
        ("#f59e0b", "Comparing"),
        ("#10b981", "Placed / Sorted"),
        ("#cbd5e1", "Outside Slice"),
    )
    tags = "".join(
        f'<span class="sim-tag">'
        f'<span class="sim-dot" style="background:{color}"></span>'
        f"{label}</span>"
        for color, label in items
    )
    return f'<div class="sim-legend"><strong>Key:</strong>{tags}</div>'


def _card_style(
    pos: int,
    uid: str,
    frame: dict[str, Any],
) -> tuple[str, str]:
    """Return ``(css_class, bar_color)`` for a submission card at ``pos``."""
    placed = frame["placed_index"]
    if placed is not None and pos == placed:
        return "q-card q-put", "#059669"
    if uid in frame["comparing_uids"]:
        return "q-card q-cmp", "#d97706"
    if pos in frame["sorted_indices"]:
        return "q-card q-done", "#10b981"

    left_r = frame["left_range"]
    right_r = frame["right_range"]
    active = frame["active_range"]
    if left_r and left_r[0] <= pos <= left_r[1]:
        return "q-card q-left", "#4f46e5"
    if right_r and right_r[0] <= pos <= right_r[1]:
        return "q-card q-right", "#7c3aed"
    if active and not (active[0] <= pos <= active[1]):
        return "q-card q-dim", "#94a3b8"
    return "q-card", "#2563eb"


def _merge_workspace_html(frame: dict[str, Any]) -> str:
    """Render Left/Right stacks and Merged output buffer during merge steps."""
    left_buf = frame["left_buffer"]
    right_buf = frame["right_buffer"]
    if not left_buf and not right_buf:
        return ""

    def _pills(buf: list[dict[str, Any]], ptr: int, name: str) -> str:
        parts: list[str] = []
        for k, item in enumerate(buf):
            cls, prefix = "mw-chip", ""
            if k < ptr:
                cls, prefix = "mw-chip mw-used", "✓ "
            elif k == ptr:
                cls, prefix = "mw-chip mw-ptr", f"{name}→ "
            t_str = html.escape(item["submitted_at"][11:])
            sid = html.escape(item["student_id"][-4:])
            parts.append(f'<span class="{cls}">{prefix}{t_str} ({sid})</span>')
        return "".join(parts)

    merged_chips = "".join(
        f'<span class="mw-chip mw-out">'
        f'{html.escape(it["submitted_at"][11:])} '
        f'({html.escape(it["student_id"][-4:])})</span>'
        for it in frame["merged_buffer"]
    ) or '<span style="color:#94a3b8">Waiting...</span>'

    lp, rp = frame["left_ptr"], frame["right_ptr"]
    return (
        '<div class="mw-grid">'
        f"<div><strong>Left Stack (i={lp})</strong><br/>"
        f'{_pills(left_buf, lp, "i")}</div>'
        f"<div><strong>Right Stack (j={rp})</strong><br/>"
        f'{_pills(right_buf, rp, "j")}</div>'
        f"<div><strong>Merged Buffer</strong><br/>{merged_chips}</div>"
        "</div>"
    )


def render_step_html(
    run_result: dict[str, Any],
    step_idx: int,
    newest_uid: str = "",
) -> str:
    """Build the HTML visual simulation board for a single Merge Sort frame."""
    steps = run_result["steps"]
    idx = max(0, min(step_idx, len(steps) - 1))
    frame = steps[idx]
    arr = frame["array"]

    header = (
        f'<div class="sim-head"><div>'
        f'<span class="sim-pill">{html.escape(frame["phase"])}</span> '
        f'<strong>{html.escape(frame["title"])}</strong></div>'
        f"<span><strong>Step {idx + 1} / {len(steps)}</strong></span></div>"
        f'<div class="sim-note">{html.escape(frame["explanation"])}</div>'
    )

    cmp_box = ""
    cmp_info = frame["compare_detail"]
    if cmp_info:
        tie = " (Tie - Left kept for stability)" if cmp_info["is_tie"] else ""
        cmp_box = (
            '<div class="sim-cmp">'
            f'Left {html.escape(cmp_info["left_student"])} @ '
            f'{html.escape(cmp_info["left_time"])} '
            f'{html.escape(cmp_info["operator"])} '
            f'Right {html.escape(cmp_info["right_student"])} @ '
            f'{html.escape(cmp_info["right_time"])} '
            f'-> Pick {html.escape(cmp_info["winner"])}'
            f"{html.escape(tie)}</div>"
        )

    if not arr:
        cards_html = (
            '<div class="sim-note">Queue is empty (0 submissions).</div>'
        )
    else:
        times = [r["timestamp"] for r in arr]
        min_t, max_t = min(times), max(times)
        placed, moved_from = frame["placed_index"], frame["moved_from"]
        cards = ['<div class="sim-grid">']
        for pos, rec in enumerate(arr):
            cls, bar_col = _card_style(pos, rec["uid"], frame)
            pct = (
                int(20 + 80 * (rec["timestamp"] - min_t) / (max_t - min_t))
                if max_t > min_t
                else 60
            )
            tag = " 🆕" if newest_uid and rec["uid"] == newest_uid else ""
            move_tag = ""
            if placed == pos and moved_from is not None:
                lbl = (
                    f"Moved #{moved_from} -> #{pos}"
                    if moved_from != pos
                    else f"Kept #{pos}"
                )
                move_tag = f'<span class="q-badge">{lbl}</span>'

            cards.append(
                f'<div class="{cls}">'
                f"<div><strong>#{pos}</strong> "
                f'<span style="color:#64748b">orig #{rec["original_index"]}'
                f"{tag}</span></div>"
                f'<div class="q-time">'
                f'{html.escape(rec["submitted_at"][11:])}</div>'
                f'<div style="color:#64748b;font-size:11px">'
                f'{html.escape(rec["submitted_at"][:10])}</div>'
                f'<div class="q-bar"><div class="q-fill" '
                f'style="width:{pct}%;background:{bar_col}"></div></div>'
                f'<div><strong>{html.escape(rec["student_id"])}</strong></div>'
                f'<div style="color:#475569;overflow:hidden;'
                f'text-overflow:ellipsis">'
                f'{html.escape(rec["file_name"])}</div>{move_tag}</div>'
            )
        cards.append("</div>")
        cards_html = "".join(cards)

    stats_html = (
        '<div class="sim-stats">'
        f'<span class="sim-stat">Queue Size: {len(arr)}</span>'
        f'<span class="sim-stat">Comparisons: {frame["comparisons"]}</span>'
        f'<span class="sim-stat">Placements: {frame["moves"]}</span>'
        f'<span class="sim-stat">Depth: {frame["depth"]}</span>'
        f'<span class="sim-stat">Stable Ties: {frame["ties_preserved"]}</span>'
        "</div>"
    )
    return (
        f'<div class="sim-box">{_legend_html()}{header}{cmp_box}'
        f"{cards_html}{_merge_workspace_html(frame)}{stats_html}</div>"
    )


def build_queue_rows(run_result: dict[str, Any]) -> list[list[Any]]:
    """Format the final ordered queue for the Gradio Dataframe."""
    rows: list[list[Any]] = []
    for rank, rec in enumerate(run_result["sorted_queue"], start=1):
        pos = rank - 1
        orig = rec["original_index"]
        shift = f"#{orig} -> #{pos}" if orig != pos else f"Kept #{pos}"
        rows.append(
            [
                rank,
                rec["student_id"],
                rec["submitted_at"],
                rec["file_name"],
                shift,
            ]
        )
    return rows


def build_summary_md(run_result: dict[str, Any]) -> str:
    """Summarize the ordered TA grading queue in plain English."""
    ordered = run_result["sorted_queue"]
    stats = run_result["stats"]
    n = stats["count"]
    if n == 0:
        return "**Result:** Queue is empty. Add a submission or load a preset."

    first, last = ordered[0], ordered[-1]
    order = (
        "Latest First"
        if run_result["descending"]
        else "Earliest First (FIFO)"
    )
    n_log_n = 0.0 if n <= 1 else round(n * math.log2(n), 1)
    return (
        f"### Ordered Queue Summary ({order})\n"
        f"- **Grade first (#1):** `{first['student_id']}` "
        f"(`{first['file_name']}`, submitted `{first['submitted_at']}`, "
        f"originally `#{first['original_index']}`).\n"
        f"- **Last in queue (#{n}):** `{last['student_id']}` "
        f"(`{last['file_name']}`, submitted `{last['submitted_at']}`).\n"
        f"- **Merge Sort stats:** `{stats['comparisons']}` comparisons, "
        f"`{stats['moves']}` placements, `{stats['ties_preserved']}` "
        f"stable tie(s) (n * log2(n) ~ {n_log_n})."
    )


def create_app() -> gr.Blocks:
    """Construct and wire the Gradio Blocks application."""
    init_queue = load_preset(DEFAULT_PRESET)
    init_run = merge_sort_with_steps(init_queue, descending=False)

    def _is_desc(order_choice: str) -> bool:
        return order_choice == "Latest First"

    def _pack(
        queue: list[dict[str, Any]],
        run: dict[str, Any],
        step: int,
        playing: bool,
        newest: str,
        msg: str,
        is_err: bool,
        speed: str,
    ):
        max_step = max(0, len(run["steps"]) - 1)
        clamped = max(0, min(step, max_step))
        return (
            queue,
            run,
            clamped,
            playing,
            newest,
            render_step_html(run, clamped, newest),
            gr.update(value=clamped, minimum=0, maximum=max_step),
            gr.update(value="⏸ Pause" if playing else "▶ Play"),
            gr.update(value=SPEEDS.get(speed, 0.6), active=playing),
            build_summary_md(run),
            build_queue_rows(run),
            _status_html(msg, is_err),
            _status_html(msg, is_err) if is_err else "",
        )

    def _step_pack(
        step: int,
        playing: bool,
        run: dict[str, Any],
        newest: str,
        speed: str,
    ):
        max_step = max(0, len(run["steps"]) - 1)
        clamped = max(0, min(int(step), max_step))
        return (
            clamped,
            playing,
            render_step_html(run, clamped, newest),
            gr.update(value=clamped),
            gr.update(value="⏸ Pause" if playing else "▶ Play"),
            gr.update(value=SPEEDS.get(speed, 0.6), active=playing),
        )

    def on_add_random(queue, order, auto_play, speed):
        desc = _is_desc(order)
        prev_sorted = merge_sort_with_steps(queue, descending=desc)[
            "sorted_queue"
        ]
        rec = generate_random_submission(prev_sorted)
        updated = prev_sorted + [rec]
        run = merge_sort_with_steps(updated, descending=desc)
        play = bool(auto_play and len(run["steps"]) > 1)
        msg = (
            f"Added {rec['student_id']} ({rec['file_name']} @ "
            f"{rec['submitted_at']}). Recorded {len(run['steps'])} steps."
        )
        return _pack(updated, run, 0, play, rec["uid"], msg, False, speed)

    def on_add_custom(
        sid, sub_time, fname, queue, cur_step, order, auto_play, speed
    ):
        desc = _is_desc(order)
        try:
            rec = validate_submission(sid, sub_time, fname, len(queue))
        except ValueError as exc:
            run = merge_sort_with_steps(queue, descending=desc)
            err = f"Invalid input: {exc}"
            return _pack(queue, run, cur_step, False, "", err, True, speed)
        updated = list(queue) + [rec]
        run = merge_sort_with_steps(updated, descending=desc)
        play = bool(auto_play and len(run["steps"]) > 1)
        msg = f"Added {rec['student_id']} @ {rec['submitted_at']}."
        return _pack(updated, run, 0, play, rec["uid"], msg, False, speed)

    def on_load_preset(preset, order, speed):
        loaded = load_preset(preset)
        run = merge_sort_with_steps(loaded, descending=_is_desc(order))
        msg = f"Loaded '{preset}' ({len(loaded)} submission(s))."
        return _pack(loaded, run, 0, False, "", msg, False, speed)

    def on_upload(file_path, queue, order, speed):
        desc = _is_desc(order)
        if not file_path:
            run = merge_sort_with_steps(queue, descending=desc)
            msg = "Choose a .csv or .json file."
            return _pack(queue, run, 0, False, "", msg, True, speed)
        try:
            loaded = load_submissions_from_file(file_path)
            if len(loaded) > 40:
                raise ValueError("Upload 40 or fewer rows for visual clarity.")
        except ValueError as exc:
            run = merge_sort_with_steps(queue, descending=desc)
            err = f"Upload error: {exc}"
            return _pack(queue, run, 0, False, "", err, True, speed)
        run = merge_sort_with_steps(loaded, descending=desc)
        msg = f"Loaded {len(loaded)} validated rows."
        return _pack(loaded, run, 0, False, "", msg, False, speed)

    def on_change_order(order, queue, speed):
        run = merge_sort_with_steps(queue, descending=_is_desc(order))
        msg = f"Queue order changed to {order}."
        return _pack(queue, run, 0, False, "", msg, False, speed)

    def on_clear(order, speed):
        run = merge_sort_with_steps([], descending=_is_desc(order))
        return _pack([], run, 0, False, "", "Cleared queue.", False, speed)

    def on_toggle_play(playing, step, run, newest, speed):
        max_step = max(0, len(run["steps"]) - 1)
        if playing or max_step == 0:
            return _step_pack(step, False, run, newest, speed)
        start = 0 if step >= max_step else step
        return _step_pack(start, True, run, newest, speed)

    def on_tick(playing, step, run, newest, speed):
        max_step = max(0, len(run["steps"]) - 1)
        if not playing:
            return _step_pack(step, False, run, newest, speed)
        nxt = step + 1
        return _step_pack(nxt, nxt < max_step, run, newest, speed)

    with gr.Blocks(title="TA Grading Queue Organizer (Merge Sort)") as demo:
        queue_st = gr.State(init_queue)
        run_st = gr.State(init_run)
        step_st = gr.State(0)
        play_st = gr.State(False)
        newest_st = gr.State("")
        timer = gr.Timer(value=0.6, active=False)

        gr.Markdown(
            "# TA Grading Queue Organizer (Merge Sort)\n"
            "Keep student submissions ordered by **submission time** using a "
            "from-scratch **stable Merge Sort**. Add submissions, step "
            "through each divide/compare/merge frame, or press **Play**."
        )

        with gr.Row():
            add_rand_btn = gr.Button(
                "➕ Add Submission (Random)", variant="primary", scale=2
            )
            preset_dd = gr.Dropdown(
                choices=list(PRESETS.keys()),
                value=DEFAULT_PRESET,
                label="Preset Dataset",
                scale=2,
            )
            order_rd = gr.Radio(
                choices=["Earliest First (FIFO)", "Latest First"],
                value="Earliest First (FIFO)",
                label="Queue Order",
                scale=2,
            )
            auto_chk = gr.Checkbox(
                value=True, label="Auto-animate on Add", scale=1
            )

        status_box = gr.HTML(
            _status_html(
                f"Loaded '{DEFAULT_PRESET}'. Click Add Submission, Play, "
                "or Next."
            )
        )
        sim_board = gr.HTML(render_step_html(init_run, 0))

        with gr.Row():
            first_btn = gr.Button("⏮ First", size="sm")
            prev_btn = gr.Button("◀ Prev", size="sm")
            play_btn = gr.Button("▶ Play", variant="primary", size="sm")
            next_btn = gr.Button("Next ▶", size="sm")
            last_btn = gr.Button("Final ⏭", size="sm")

        with gr.Row():
            slider = gr.Slider(
                0,
                max(0, len(init_run["steps"]) - 1),
                value=0,
                step=1,
                label="Simulation Step",
                scale=3,
            )
            speed_rd = gr.Radio(
                choices=list(SPEEDS.keys()),
                value="Normal (0.6s)",
                label="Speed",
                scale=2,
            )

        with gr.Tabs():
            with gr.Tab("Ordered Queue & Result"):
                summary_md = gr.Markdown(build_summary_md(init_run))
                queue_tbl = gr.Dataframe(
                    headers=[
                        "Rank",
                        "Student ID",
                        "Submitted At",
                        "File Name",
                        "Shift",
                    ],
                    value=build_queue_rows(init_run),
                    interactive=False,
                )

            with gr.Tab("Add Custom / Upload File"):
                with gr.Row():
                    sid_in = gr.Textbox(label="Student ID", value="20451234")
                    time_in = gr.Textbox(
                        label="Submitted At (YYYY-MM-DD HH:MM:SS)",
                        value="2026-10-14 10:45:00",
                    )
                    file_in = gr.Textbox(
                        label="File Name", value="a2_custom.py"
                    )
                with gr.Row():
                    add_custom_btn = gr.Button(
                        "Add Custom Submission", variant="primary"
                    )
                    clear_btn = gr.Button("Clear Queue", variant="stop")
                form_feedback = gr.HTML("")
                upload_in = gr.File(
                    label="Upload CSV/JSON (student_id, submitted_at, "
                    "file_name)",
                    file_types=[".csv", ".json"],
                    type="filepath",
                )

        full_out = [
            queue_st,
            run_st,
            step_st,
            play_st,
            newest_st,
            sim_board,
            slider,
            play_btn,
            timer,
            summary_md,
            queue_tbl,
            status_box,
            form_feedback,
        ]
        step_out = [step_st, play_st, sim_board, slider, play_btn, timer]

        add_rand_btn.click(
            on_add_random, [queue_st, order_rd, auto_chk, speed_rd], full_out
        )
        add_custom_btn.click(
            on_add_custom,
            [
                sid_in,
                time_in,
                file_in,
                queue_st,
                step_st,
                order_rd,
                auto_chk,
                speed_rd,
            ],
            full_out,
        )
        preset_dd.change(
            on_load_preset, [preset_dd, order_rd, speed_rd], full_out
        )
        order_rd.change(
            on_change_order, [order_rd, queue_st, speed_rd], full_out
        )
        clear_btn.click(on_clear, [order_rd, speed_rd], full_out)
        upload_in.change(
            on_upload, [upload_in, queue_st, order_rd, speed_rd], full_out
        )

        first_btn.click(
            lambda r, n, s: _step_pack(0, False, r, n, s),
            [run_st, newest_st, speed_rd],
            step_out,
        )
        prev_btn.click(
            lambda st, r, n, s: _step_pack(st - 1, False, r, n, s),
            [step_st, run_st, newest_st, speed_rd],
            step_out,
        )
        next_btn.click(
            lambda st, r, n, s: _step_pack(st + 1, False, r, n, s),
            [step_st, run_st, newest_st, speed_rd],
            step_out,
        )
        last_btn.click(
            lambda r, n, s: _step_pack(len(r["steps"]) - 1, False, r, n, s),
            [run_st, newest_st, speed_rd],
            step_out,
        )
        play_btn.click(
            on_toggle_play,
            [play_st, step_st, run_st, newest_st, speed_rd],
            step_out,
        )
        slider.release(
            lambda st, r, n, s: _step_pack(st, False, r, n, s),
            [slider, run_st, newest_st, speed_rd],
            step_out,
        )
        timer.tick(
            on_tick,
            [play_st, step_st, run_st, newest_st, speed_rd],
            step_out,
        )
        speed_rd.change(
            lambda sp, pl: gr.update(
                value=SPEEDS.get(sp, 0.6), active=bool(pl)
            ),
            [speed_rd, play_st],
            [timer],
        )

    return demo


demo = create_app()

if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",
        server_port=int(os.environ.get("PORT", "7860")),
        theme=gr.themes.Soft(primary_hue="blue", neutral_hue="slate"),
        css_paths=[str(CSS_PATH)],
    )
