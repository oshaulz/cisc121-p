# Merge Sort: TA Grading Queue Organizer

**Chosen Problem:** Teaching assistants receive student assignment uploads out of order across lab sections and deadline rushes. This app manages a TA grading queue (`student_id`, `submitted_at`, `file_name`), lets the user add new submissions, and keeps the queue ordered by submission time while animating how items move into place.

**Chosen Algorithm:** **Merge Sort**, implemented from scratch in `merge_sort.py` with no `sorted()` or `list.sort()` calls.
- **Why it fits:** Merge Sort is **stable** (`<=` comparison keeps earlier-arriving records first when timestamps tie) and always runs in **O(n log n)** time, even when adding one new upload to an already-sorted queue (where basic Quick Sort can degrade to O(n^2)).
- **Preconditions enforced:** Merge Sort works on any input order (empty, single item, sorted, reverse, or tied). Before sorting, `validate_submission()` and `parse_timestamp()` check that `student_id` is 2 to 20 safe characters, `submitted_at` is a valid date/time (`YYYY-MM-DD HH:MM:SS`), and `file_name` is a non-empty file name without slashes or `..`. Bad input triggers a clear error banner without crashing.
- **What the user sees:** Cards highlight **Indigo** (Left Half), **Purple** (Right Half), **Amber** (Comparing front items, plus a comparison callout), **Green** (Placed / Sorted with a movement badge like `Moved #4 -> #1`), and **Dimmed Slate** (Outside active slice). During merges, a 3-column workspace displays the **Left Stack (`i`)**, **Right Stack (`j`)**, and **Merged Buffer**.

## Demo video/gif/screenshot of test

### Initial Unsorted Queue (Step 1 / 57)
![Initial unsorted queue](screenshots/01_initial_queue.png)

### Mid-Merge Comparison Step (Step 35 / 57)
![Mid-merge comparison step](screenshots/02_merge_compare_step.png)

### Final Ordered Queue and Summary (Step 57 / 57)
![Final sorted queue](screenshots/03_final_sorted_queue.png)

### Invalid Input Validation Test
![Invalid input validation](screenshots/04_invalid_input_validation.png)

## Problem Breakdown & Computational Thinking

```mermaid
flowchart TD
    A["Input: Preset, Random Add, Custom Form, or CSV/JSON Upload"] --> B{"Valid student_id, submitted_at, file_name?"}
    B -- "No" --> C["Show error banner and keep current queue"]
    B -- "Yes" --> D["Run merge_sort_with_steps on a copy of the queue"]
    D --> E{"Queue length <= 1?"}
    E -- "Yes" --> F["Base case: record Done frame"]
    E -- "No" --> G["Divide slice at mid = (left + right) // 2"]
    G --> H["Recursively sort Left and Right halves"]
    H --> I["Merge: compare Left[i] vs Right[j] using <="]
    I --> J["Place winner, record Compare and Place frames"]
    J --> K{"Items remaining in Left or Right?"}
    K -- "Yes" --> I
    K -- "No" --> L["Record Merge Done until entire queue is sorted"]
    F --> M["Display step simulation, ordered table, and summary in Gradio"]
    L --> M
```

- **Decomposition:**
  - Parse and validate each submission record (`student_id`, `submitted_at`, `file_name`).
  - Recursively split `[left..right]` into `[left..mid]` and `[mid+1..right]` until each slice has 1 item.
  - Merge adjacent sorted halves by comparing front timestamps and placing the earlier item first.
  - Capture each divide, compare, placement, and leftover-copy frame for the Gradio visual board.
- **Pattern Recognition:**
  - Every split applies the same midpoint recursion until reaching the base case (`left >= right`).
  - Every merge repeats the same two-pointer loop (`i` on Left, `j` on Right): compare front timestamps, pick Left on ties (`<=`) for stability, write to the merged slot, advance that pointer, and copy any remaining tail.
- **Abstraction:**
  - **Shown:** Submission cards, timestamps, proportional time bars, Left/Right/Compare/Placed color highlights, slot-movement badges, Left/Right/Merged stacks, plain-English step notes, and comparison/placement counts.
  - **Hidden:** Raw Unix epoch floats, internal Python recursion stack frames, snapshot dictionary copying, and Gradio state wiring.
- **Algorithm Design (Input -> Processing -> Output):**
  - **Data structures:** Each submission is a `dict` (`uid: str`, `student_id: str`, `submitted_at: str`, `timestamp: float`, `file_name: str`, `original_index: int`); the queue is a `list[dict]`; the simulation trace is a `list[dict]` of step frames.
  - **Flow:** User selects a preset (`data/`), clicks "Add Submission (Random)", fills the custom form, or uploads a CSV/JSON file -> `validate_submission()` checks all fields -> `merge_sort_with_steps()` sorts from scratch and records frames -> Gradio renders the interactive stepper/animation, ordered queue table, and result summary.

## Steps to Run

Install dependencies from `requirements.txt` (`gradio`, `pytest`) and start the app locally:

```bash
git clone <your-github-repo-url>
cd <your-repo-folder>
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open `http://localhost:7860` in your browser.

Sample datasets included in `data/`:
- `data/sample_submissions.csv`: 8 mixed-arrival submissions with one timestamp tie (`11:05:43`).
- `data/ties_submissions.json`: 6 deadline-rush submissions with multiple exact ties to test stability.
- `data/reverse_submissions.csv`: 7 reverse-chronological submissions.

### Testing & Verification

Run all 25 automated tests (Python's `sorted()` is used **only** inside `tests/test_merge_sort.py` to verify output correctness):

```bash
pytest -v
```

| Test Case | Input / Scenario | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| Empty queue | `[]` | `[]`, 0 comparisons, 1 Done step | Matches expected | Pass |
| Single item | 1 valid submission | Unchanged, 0 comparisons | Matches expected | Pass |
| Already sorted | 4 chronological items | Order preserved | Matches expected | Pass |
| Reverse sorted | `data/reverse_submissions.csv` (7 rows) | Sorted earliest to latest | Matches expected | Pass |
| Mixed arrival (asc & desc) | `data/sample_submissions.csv` (8 rows) | Matches reference sort in both orders (17 comparisons) | Matches expected | Pass |
| Exact ties (stability) | `data/ties_submissions.json` (6 rows) | `20402202` before `20406606`; `20401101` -> `20403303` -> `20405505` | Arrival order preserved | Pass |
| All identical timestamps | 6 records at `23:59:59` | Exact original order kept | Matches expected | Pass |
| Random queues | Sizes 2, 3, 5, 11, 25 | Sorted queue and final step match reference | Matches expected | Pass |
| Bad timestamps | `""`, `"not-a-date"`, `"2026-13-40 99:99:99"`, `"14/10/2026 12:00"` | Raises `ValueError` + red GUI banner | Matches expected | Pass |
| Bad IDs / file names | Empty ID, 1-char ID, space in ID, `../evil.py`, `dir/a2.py` | Rejected by `validate_submission()` | Raises `ValueError` | Pass |
| Bad CSV / JSON uploads | Empty file, missing column, invalid row date, broken JSON | Raises `ValueError` with column/row detail | Matches expected | Pass |
| No built-in sort check | AST scan of `merge_sort.py` and `app.py` | 0 calls to `sorted()` or `.sort()` | 0 calls found | Pass |

## Render Link

- **Live Render App:** [https://cisc121-p.onrender.com](https://cisc121-p.onrender.com)

To deploy on Render, push this repo to GitHub and create a new **Web Service** (or use `render.yaml`) with Build Command `pip install -r requirements.txt` and Start Command `python app.py`. `app.py` binds to `0.0.0.0` and reads Render's `PORT` environment variable automatically.

## Author & AI Acknowledgment

- **Author:** `Owen Shaule` (CISC 121, Queen's University)
- **References:** Gradio documentation (`https://www.gradio.app/docs`) and the Python Standard Library (`csv`, `datetime`, `json`, `html`, `pathlib`).
- **AI Acknowledgment (Level 4):** AI assistance was used to help structure the Gradio visualization, build the pytest edge-case test suite, and draft documentation. All Merge Sort logic and validation rules were designed and verified locally without AI support.
