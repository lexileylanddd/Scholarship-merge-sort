"""
Scholarship Shortlist: a Merge Sort visualizer (CISC 121 project).

The app takes a list of scholarship applicants (name, GPA, volunteer hours,
essay score), works out a final score for each one, and ranks them from the
highest score to the lowest with a merge sort written by hand. Every split,
comparison and placement is recorded as a "step" so the user can walk through
the sort one step at a time (or press Play) and watch applicants move into
their final positions.

Data structures used:
  * An applicant is a dict: {"id", "name", "gpa", "hours", "essay", "score"}.
  * The list being sorted is a Python list of those dicts.
  * Each recorded step is a dict holding a snapshot of the order (a list of
    applicant ids), the positions to highlight, and a plain-English message.

No built-in sorting is used (no sorted(), list.sort(), heapq, etc.). sorted()
appears only in tests/test_app.py, to check the hand-written sort is correct.
"""

import csv
import os
import random

import gradio as gr

# ---------------------------------------------------------------------------
# 1. Scoring rule
# ---------------------------------------------------------------------------

GPA_MAX = 4.3          # Queen's University GPA scale
ESSAY_MAX = 100.0      # essays are marked out of 100
HOURS_CAP = 100.0      # volunteer hours above 100 earn no extra credit
MAX_HOURS_ALLOWED = 5000  # anything above this is almost certainly a typo
MAX_APPLICANTS = 30    # more than this makes the animation hard to follow

WEIGHT_GPA = 50.0       # GPA is worth 50 of the 100 points
WEIGHT_ESSAY = 30.0     # the essay is worth 30
WEIGHT_VOLUNTEER = 20.0  # volunteering is worth 20


def final_score(gpa, hours, essay):
    """Return the applicant's final score out of 100, rounded to 2 decimals.

    final = 50 * (GPA / 4.3) + 30 * (essay / 100) + 20 * (min(hours, 100) / 100)

    Rounding means two scores that look equal on screen really are equal, so
    the tie rule the user reads (earlier applicant first) is what happens.
    """
    capped_hours = hours if hours < HOURS_CAP else HOURS_CAP
    score = (WEIGHT_GPA * gpa / GPA_MAX
             + WEIGHT_ESSAY * essay / ESSAY_MAX
             + WEIGHT_VOLUNTEER * capped_hours / HOURS_CAP)
    return round(score, 2)


# ---------------------------------------------------------------------------
# 2. Input validation
# ---------------------------------------------------------------------------

def _cell_text(value):
    """Turn a table cell (which may be None, a number or a string) into clean text."""
    if value is None:
        return ""
    text = str(value).strip()
    # pandas turns empty cells into "nan"; treat that as blank as well
    if text.lower() == "nan":
        return ""
    return text


def _parse_number(text, field, row_label, low, high, errors):
    """Convert text to a float in [low, high], or add a friendly error message."""
    if text == "":
        errors.append(f"{row_label}: {field} is missing.")
        return None
    try:
        number = float(text)
    except ValueError:
        errors.append(f"{row_label}: {field} must be a number (you entered '{text}').")
        return None
    if number != number:  # NaN is the only value not equal to itself
        errors.append(f"{row_label}: {field} must be a number.")
        return None
    if number < low or number > high:
        errors.append(f"{row_label}: {field} must be between {low:g} and {high:g} "
                      f"(you entered {number:g}).")
        return None
    return number


def parse_applicants(rows):
    """Validate the table rows and build the applicant list.

    Returns (applicants, errors). Completely empty rows are skipped. If errors
    is not empty, the applicants list should not be used.
    """
    applicants = []
    errors = []
    if rows is None:
        rows = []

    for row_number, row in enumerate(rows, start=1):
        # Pad short rows so we can always read four cells
        cells = [_cell_text(cell) for cell in list(row)]
        while len(cells) < 4:
            cells.append("")
        name, gpa_text, hours_text, essay_text = cells[0], cells[1], cells[2], cells[3]

        # Skip rows the user left completely blank
        if name == "" and gpa_text == "" and hours_text == "" and essay_text == "":
            continue

        row_label = f"Row {row_number}" + (f" ({name})" if name else "")
        if name == "":
            errors.append(f"{row_label}: name is missing.")

        gpa = _parse_number(gpa_text, "GPA", row_label, 0, GPA_MAX, errors)
        hours = _parse_number(hours_text, "Volunteer hours", row_label, 0,
                              MAX_HOURS_ALLOWED, errors)
        essay = _parse_number(essay_text, "Essay score", row_label, 0, ESSAY_MAX, errors)

        if name != "" and gpa is not None and hours is not None and essay is not None:
            applicants.append({
                "id": len(applicants),   # position in the original (application) order
                "name": name,
                "gpa": gpa,
                "hours": hours,
                "essay": essay,
                "score": final_score(gpa, hours, essay),
            })

    if not errors and len(applicants) == 0:
        errors.append("The table is empty. Add at least one applicant, or click "
                      "'Generate random applicants' or 'Load sample data'.")
    if not errors and len(applicants) > MAX_APPLICANTS:
        errors.append(f"Please use at most {MAX_APPLICANTS} applicants so the animation "
                      f"stays readable (you have {len(applicants)}).")
    return applicants, errors


def parse_top_n(value, count):
    """Return (top_n, note). Top N is clamped to the range 1..count."""
    try:
        top_n = int(float(value))
    except (TypeError, ValueError):
        return min(3, count), "Top N was not a whole number, so 3 was used."
    if top_n < 1:
        return 1, "Top N must be at least 1, so 1 was used."
    if top_n > count:
        return count, f"Top N was larger than the number of applicants, so all {count} are shown."
    return top_n, ""


# ---------------------------------------------------------------------------
# 3. Merge sort that records every step
# ---------------------------------------------------------------------------

def comes_first(a, b):
    """True if applicant a should be ranked at or before applicant b.

    Higher score comes first. On a tie we return True, so the applicant from
    the LEFT half (who applied earlier) stays ahead. This is what makes the
    sort stable.
    """
    return a["score"] >= b["score"]


def describe_range(first, last):
    """'position 3' or 'positions 3–5' (1-based, inclusive) for messages."""
    if first == last:
        return f"position {first}"
    return f"positions {first}–{last}"


def merge_sort_with_steps(applicants):
    """Sort applicants by score (high to low) using merge sort.

    Returns (sorted_list, steps, comparisons). The input list is not changed.
    """
    arr = list(applicants)  # work on a copy
    steps = []
    stats = {"comparisons": 0}

    def ids(lst):
        return [a["id"] for a in lst]

    def record(kind, order, message, lo=0, hi=0, mid=None, roles=None, depth=0):
        steps.append({
            "kind": kind,                  # start / split / compare / place / copy / merged / done
            "order": order,                # applicant ids, position by position
            "lo": lo, "hi": hi, "mid": mid,  # active range [lo, hi) and split point
            "roles": roles or {},          # position -> highlight role
            "message": message,
            "depth": depth,
            "comparisons": stats["comparisons"],
        })

    n = len(arr)
    record("start", ids(arr),
           f"Here are the {n} applicant(s) in the order they applied. "
           "Merge sort will split this list in half again and again, "
           "then merge the halves back together in score order.", 0, n)

    def sort_range(lo, hi, depth):
        """Sort arr[lo:hi] in place (hi is exclusive)."""
        if hi - lo <= 1:
            return  # base case: a list of 0 or 1 applicants is already sorted

        mid = (lo + hi) // 2
        roles = {}
        for p in range(lo, mid):
            roles[p] = "left"
        for p in range(mid, hi):
            roles[p] = "right"
        record("split", ids(arr),
               f"Split {describe_range(lo + 1, hi)} into a left half ({describe_range(lo + 1, mid)}) "
               f"and a right half ({describe_range(mid + 1, hi)}). Each half gets sorted on its own first."
               + (" A half with one applicant is already sorted." if mid - lo == 1 or hi - mid == 1 else ""),
               lo, hi, mid, roles, depth)

        # Divide: sort each half (recursion)
        sort_range(lo, mid, depth + 1)
        sort_range(mid, hi, depth + 1)

        # Conquer: merge the two sorted halves
        merge(lo, mid, hi, depth)

    def snapshot(lo, hi, merged, left, i, right, j):
        """The order as the user should see it mid-merge:
        [before lo] + merged so far + left leftovers + right leftovers + [after hi]."""
        order = ids(arr[:lo]) + ids(merged) + ids(left[i:]) + ids(right[j:]) + ids(arr[hi:])
        roles = {}
        p = lo
        for _ in merged:
            roles[p] = "merged"
            p += 1
        for _ in range(i, len(left)):
            roles[p] = "left"
            p += 1
        for _ in range(j, len(right)):
            roles[p] = "right"
            p += 1
        return order, roles

    def merge(lo, mid, hi, depth):
        left = arr[lo:mid]    # copies of the two sorted halves
        right = arr[mid:hi]
        merged = []
        i = j = 0

        while i < len(left) and j < len(right):
            a, b = left[i], right[j]
            stats["comparisons"] += 1

            # Show the comparison BEFORE revealing the result (lets the user predict)
            order, roles = snapshot(lo, hi, merged, left, i, right, j)
            left_pos = lo + len(merged)
            right_pos = lo + len(merged) + (len(left) - i)
            roles[left_pos] = "cmp_left"
            roles[right_pos] = "cmp_right"
            record("compare", order,
                   f"Compare the front of each half: **{a['name']}** ({a['score']:.2f}) "
                   f"from the left vs **{b['name']}** ({b['score']:.2f}) from the right. "
                   "Who should be ranked higher?",
                   lo, hi, mid, roles, depth)

            # Take the better applicant (ties go to the left = earlier applicant)
            if comes_first(a, b):
                merged.append(a)
                i += 1
                if a["score"] == b["score"]:
                    why = (f"It's a tie at {a['score']:.2f}, so **{a['name']}** "
                           "(who applied earlier) goes first. This keeps the sort stable.")
                else:
                    why = (f"**{a['name']}** has the higher score "
                           f"({a['score']:.2f} > {b['score']:.2f}).")
                winner = a
            else:
                merged.append(b)
                j += 1
                why = (f"**{b['name']}** has the higher score "
                       f"({b['score']:.2f} > {a['score']:.2f}).")
                winner = b

            order, roles = snapshot(lo, hi, merged, left, i, right, j)
            placed_pos = lo + len(merged) - 1
            roles[placed_pos] = "placed"
            record("place", order,
                   f"{why} {winner['name']} moves to position {placed_pos + 1}.",
                   lo, hi, mid, roles, depth)

        # One half ran out; whatever is left in the other half is already in order
        leftovers = left[i:] if i < len(left) else right[j:]
        side = "left" if i < len(left) else "right"
        other = "right" if side == "left" else "left"
        for a in leftovers:
            merged.append(a)
        for k in range(len(merged)):
            arr[lo + k] = merged[k]  # write the merged result back into the list

        if len(leftovers) > 0:
            roles = {}
            for p in range(lo + len(merged) - len(leftovers), hi):
                roles[p] = "placed"
            names = ", ".join(a["name"] for a in leftovers)
            record("copy", ids(arr),
                   f"The {other} half is empty, so the rest of the {side} half "
                   f"({names}) is copied to the end. They are already in order.",
                   lo, hi, mid, roles, depth)

        roles = {}
        for p in range(lo, hi):
            roles[p] = "merged"
        record("merged", ids(arr),
               f"{describe_range(lo + 1, hi).capitalize()} are now one sorted group "
               f"(highest score first).",
               lo, hi, mid, roles, depth)

    sort_range(0, n, 0)

    roles = {}
    for p in range(n):
        roles[p] = "final"
    if n <= 1:
        done_msg = "There is only one applicant, so the list is already sorted. No comparisons needed."
    else:
        done_msg = (f"Done! The whole list is sorted from the highest to the lowest score "
                    f"using {stats['comparisons']} comparisons.")
    record("done", ids(arr), done_msg, 0, n, None, roles, 0)
    return arr, steps, stats["comparisons"]


# ---------------------------------------------------------------------------
# 4. Drawing a step (HTML bars)
# ---------------------------------------------------------------------------

# role -> (background, border, label shown in the legend)
ROLE_STYLE = {
    "idle":      ("#e5e7eb", "#d1d5db", "Waiting"),
    "outside":   ("#e5e7eb", "#9ca3af", "Not in this step"),
    "left":      ("#bfdbfe", "#3b82f6", "Left half"),
    "right":     ("#fed7aa", "#f97316", "Right half"),
    "cmp_left":  ("#93c5fd", "#1d4ed8", "Being compared (left)"),
    "cmp_right": ("#fdba74", "#c2410c", "Being compared (right)"),
    "placed":    ("#86efac", "#15803d", "Just placed"),
    "merged":    ("#bbf7d0", "#22c55e", "Merged (sorted group)"),
    "final":     ("#fde68a", "#ca8a04", "Final ranking"),
}


def _escape(text):
    """Minimal HTML escaping for names typed by the user."""
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def legend_html():
    chips = []
    for role in ["left", "right", "cmp_left", "cmp_right", "placed", "merged", "final", "outside"]:
        bg, border, label = ROLE_STYLE[role]
        chips.append(
            f'<span style="display:inline-flex;align-items:center;gap:6px;margin:0 14px 6px 0;'
            f'font-size:13px;"><span style="width:14px;height:14px;border-radius:3px;'
            f'background:{bg};border:2px solid {border};display:inline-block"></span>{label}</span>')
    return '<div style="display:flex;flex-wrap:wrap">' + "".join(chips) + "</div>"


def render_step(applicants, step, top_n=None):
    """Return an HTML picture of one step: one row per position, bar = score."""
    by_id = {a["id"]: a for a in applicants}
    # lowest and highest score, found with a simple linear scan
    lo_score = hi_score = applicants[0]["score"]
    for a in applicants:
        if a["score"] < lo_score:
            lo_score = a["score"]
        if a["score"] > hi_score:
            hi_score = a["score"]
    rows = []
    for pos, app_id in enumerate(step["order"]):
        a = by_id[app_id]
        role = step["roles"].get(pos)
        if role is None:
            inside = step["lo"] <= pos < step["hi"]
            role = "idle" if (inside or step["kind"] == "start") else "outside"
        bg, border, _ = ROLE_STYLE[role]
        faded = role == "outside"
        bold = role.startswith("cmp_") or role == "placed"
        # Stretch bars between the lowest and highest score so small gaps are visible:
        # the lowest score gets a 15% bar, the highest a 100% bar.
        if hi_score > lo_score:
            width = 15 + 85 * (a["score"] - lo_score) / (hi_score - lo_score)
        else:
            width = 100
        divider = ""
        if step["mid"] is not None and pos == step["mid"] and step["kind"] == "split":
            divider = "border-top:3px dashed #6b7280;"
        badge = ""
        if step["kind"] == "done" and top_n is not None and pos < top_n:
            badge = ('<span style="margin-left:6px;background:#ca8a04;color:white;'
                     'border-radius:8px;padding:1px 7px;font-size:11px">SHORTLIST</span>')
        rows.append(
            f'<div style="display:flex;align-items:center;gap:8px;padding:3px 0;{divider}'
            f'opacity:{0.5 if faded else 1}">'
            f'<div style="width:28px;text-align:right;font-weight:600;color:#374151;font-size:13px">{pos + 1}</div>'
            f'<div style="width:110px;font-size:13px;color:#111827;{"font-weight:700;" if bold else ""}'
            f'white-space:nowrap;overflow:hidden;text-overflow:ellipsis" title="{_escape(a["name"])}">'
            f'{_escape(a["name"])}</div>'
            f'<div style="flex:1;background:#f9fafb;border-radius:4px;height:22px;position:relative">'
            f'<div style="width:{width}%;height:100%;background:{bg};border:{3 if bold else 2}px solid {border};'
            f'border-radius:4px;box-sizing:border-box;transition:width .3s"></div></div>'
            f'<div style="width:125px;font-size:13px;color:#111827;font-variant-numeric:tabular-nums">'
            f'{a["score"]:.2f}{badge}</div></div>')
    header = (f'<div style="font-size:12px;color:#4b5563;margin-bottom:6px">'
              f'Position · Applicant · Final score (longer bar = higher score) · '
              f'Recursion depth: {step["depth"]} · Comparisons so far: {step["comparisons"]}</div>')
    return ('<div style="background:white;color:#111827;padding:12px;border-radius:10px;'
            'border:1px solid #e5e7eb">' + header + "".join(rows) + "</div>")


# ---------------------------------------------------------------------------
# 5. Data helpers (sample data, random data, CSV)
# ---------------------------------------------------------------------------

HEADERS = ["Name", "GPA (0-4.3)", "Volunteer hours", "Essay score (0-100)"]

SAMPLE_ROWS = [
    ["Aisha", "3.9", "40", "88"],
    ["Ben", "3.2", "120", "75"],
    ["Chloe", "4.1", "10", "92"],
    ["Diego", "3.6", "60", "70"],
    ["Emma", "3.9", "40", "88"],   # same numbers as Aisha: shows how ties are handled
    ["Farah", "2.8", "150", "81"],
    ["Gus", "3.4", "25", "95"],
    ["Hana", "4.0", "80", "65"],
]

FIRST_NAMES = ["Aisha", "Ben", "Chloe", "Diego", "Emma", "Farah", "Gus", "Hana", "Ivan",
               "Jade", "Kofi", "Lena", "Mateo", "Nora", "Omar", "Priya", "Quinn", "Ravi",
               "Sofia", "Tariq", "Uma", "Victor", "Wen", "Ximena", "Yusuf", "Zoe"]


def random_rows(count):
    """Make `count` random applicants with realistic values."""
    count = int(count)
    rows = []
    for _ in range(count):
        name = random.choice(FIRST_NAMES) + " " + chr(ord("A") + random.randint(0, 25)) + "."
        gpa = round(random.uniform(2.0, 4.3), 1)
        hours = random.randint(0, 160)
        essay = random.randint(50, 100)
        rows.append([name, str(gpa), str(hours), str(essay)])
    return rows


def rows_from_csv(path):
    """Read a CSV with columns name, gpa, volunteer_hours, essay_score."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        all_rows = [r for r in reader]
    if len(all_rows) == 0:
        return []
    first = [c.strip().lower() for c in all_rows[0]]
    # Skip a header row if the second cell isn't a number
    try:
        float(first[1])
        return all_rows
    except (ValueError, IndexError):
        return all_rows[1:]


def rows_to_table(rows):
    """Normalize whatever the Dataframe gives us into a list of lists."""
    if rows is None:
        return []
    if hasattr(rows, "values") and hasattr(rows, "columns"):  # pandas DataFrame
        return rows.values.tolist()
    return [list(r) for r in rows]


# ---------------------------------------------------------------------------
# 6. Gradio event handlers
# ---------------------------------------------------------------------------

def explain_step(step, index, total):
    kind_label = {
        "start": "Start", "split": "Divide", "compare": "Compare", "place": "Place",
        "copy": "Copy leftovers", "merged": "Merged", "done": "Finished",
    }[step["kind"]]
    return f"### Step {index + 1} of {total} · {kind_label}\n\n{step['message']}"


def run_sort(table, top_n_value):
    """Validate input, run merge sort, and prepare everything the UI shows."""
    rows = rows_to_table(table)
    applicants, errors = parse_applicants(rows)
    if errors:
        msg = "### Please fix these problems\n\n" + "\n".join("- " + e for e in errors)
        # Show the errors right under the input table and clear any old results
        return (None, gr.update(minimum=0, maximum=1, value=0), "",
                "Fix the problems listed above, then click **Rank applicants** again.",
                None, None, msg, fresh_quiz())

    top_n, note = parse_top_n(top_n_value, len(applicants))
    sorted_apps, steps, comparisons = merge_sort_with_steps(applicants)
    state = {"applicants": applicants, "steps": steps, "sorted": sorted_apps,
             "top_n": top_n, "comparisons": comparisons}

    ranking = [[pos + 1, a["name"], a["gpa"], a["hours"], a["essay"], a["score"]]
               for pos, a in enumerate(sorted_apps)]
    shortlist = ranking[:top_n]

    tie_note = ""
    for k in range(1, len(sorted_apps)):
        if sorted_apps[k]["score"] == sorted_apps[k - 1]["score"]:
            tie_note = ("\n\n**Ties:** some applicants have the same score. Merge sort is "
                        "*stable*, so tied applicants stay in the order they applied.")
            break
    cutoff = sorted_apps[top_n - 1]["score"]
    summary = (f"### Result\n\nRanked **{len(applicants)}** applicants with merge sort "
               f"in **{comparisons}** comparisons and **{len(steps)}** steps. The top **{top_n}** "
               f"make the shortlist; the cutoff score is **{cutoff:.2f}**. "
               f"**{sorted_apps[0]['name']}** ranks first with {sorted_apps[0]['score']:.2f}."
               + (f"\n\n_{note}_" if note else "") + tie_note
               + "\n\nUse **Next** or **Play** below to watch how merge sort got here.")

    return (state,
            gr.update(minimum=1, maximum=len(steps), value=1),
            render_step(applicants, steps[0], top_n),
            explain_step(steps[0], 0, len(steps)),
            shortlist, ranking, summary, fresh_quiz())


def show_step(state, step_number):
    """Draw the step chosen with the slider (step_number counts from 1)."""
    if not state:
        return "", "Run the sort first."
    steps = state["steps"]
    index = int(step_number) - 1
    if index < 0:
        index = 0
    if index > len(steps) - 1:
        index = len(steps) - 1
    return (render_step(state["applicants"], steps[index], state["top_n"]),
            explain_step(steps[index], index, len(steps)))


def move(state, step_number, delta):
    if not state:
        return 0
    new = int(step_number) + delta
    if new < 1:
        new = 1
    if new > len(state["steps"]):
        new = len(state["steps"])
    return new


def autoplay_tick(state, step_number):
    """Called by the timer while playing: advance one step, stop at the end."""
    if not state:
        return 0, gr.update(active=False)
    if int(step_number) >= len(state["steps"]):
        return step_number, gr.update(active=False)
    return int(step_number) + 1, gr.update()


# ---- "Predict the comparison" mini game ----

def fresh_quiz():
    return {"correct": 0, "total": 0, "answered": {}}


def quiz_text(quiz):
    if quiz["total"] == 0:
        return "Score: 0 / 0"
    return f"Score: {quiz['correct']} / {quiz['total']}"


def predict(state, step_number, quiz, choice):
    """The user guesses which side wins the comparison shown on screen."""
    if quiz is None:
        quiz = fresh_quiz()
    if not state:
        return quiz, "Run the sort first, then step to a **Compare** step.", quiz_text(quiz)
    index = int(step_number) - 1
    steps = state["steps"]
    if index < 0 or index >= len(steps) or steps[index]["kind"] != "compare":
        return quiz, ("This isn't a **Compare** step. Press **Next** until the step title "
                      "says *Compare*, then make your guess."), quiz_text(quiz)
    if quiz["answered"].get(index) is not None:
        return quiz, "You already answered this comparison. Press **Next** to see the result.", quiz_text(quiz)

    # Find the two applicants highlighted on this compare step and work out
    # which one merge sort will take first (same rule the sort uses).
    step = steps[index]
    by_id = {a["id"]: a for a in state["applicants"]}
    left_pos = right_pos = None
    for pos, role in step["roles"].items():
        if role == "cmp_left":
            left_pos = pos
        if role == "cmp_right":
            right_pos = pos
    a = by_id[step["order"][left_pos]]
    b = by_id[step["order"][right_pos]]
    correct_side = "left" if comes_first(a, b) else "right"

    quiz["answered"][index] = choice
    quiz["total"] += 1
    if choice == correct_side:
        quiz["correct"] += 1
        feedback = "Correct!"
    else:
        feedback = "Not quite."
    winner = a if correct_side == "left" else b
    feedback += f" **{winner['name']}** goes first. Press **Next** to see it move."
    return quiz, feedback, quiz_text(quiz)


def load_sample():
    return SAMPLE_ROWS


def load_random(count):
    return random_rows(count)


def load_csv(file):
    if file is None:
        return gr.update()
    path = file if isinstance(file, str) else file.name
    try:
        return rows_from_csv(path)
    except Exception as exc:  # bad encoding, not a CSV, etc.
        raise gr.Error(f"Could not read that CSV file: {exc}")


# ---------------------------------------------------------------------------
# 7. The interface
# ---------------------------------------------------------------------------

INTRO = f"""
# Scholarship Shortlist · Merge Sort Visualizer

A scholarship committee needs to rank applicants and shortlist the **top N**. Each applicant gets a
**final score out of 100**:

> **final = 50 × (GPA ÷ 4.3) + 30 × (essay ÷ 100) + 20 × (volunteer hours, capped at 100 ÷ 100)**

The app ranks applicants from highest to lowest score with **merge sort** and lets you watch every step.
Tied applicants keep the order they applied in, because merge sort is *stable*.

**How to use it:** (1) enter applicants in the table, or load sample/random data or a CSV ·
(2) pick Top N · (3) click **Rank applicants** · (4) step through the sort with **Next** / **Play**.
"""

with gr.Blocks(title="Scholarship Shortlist · Merge Sort") as demo:
    gr.Markdown(INTRO)

    sort_state = gr.State(None)
    quiz_state = gr.State(fresh_quiz())

    with gr.Row():
        with gr.Column(scale=3):
            table = gr.Dataframe(
                value=SAMPLE_ROWS, headers=HEADERS, datatype="str", type="array",
                column_count=4, interactive=True,
                label=f"Applicants (edit cells directly; add rows with the + button; up to {MAX_APPLICANTS})",
            )
        with gr.Column(scale=1):
            top_n = gr.Number(value=3, precision=0, minimum=1, label="Top N to shortlist")
            rank_btn = gr.Button("Rank applicants", variant="primary")
            gr.Markdown("**Load data**")
            sample_btn = gr.Button("Load sample data")
            random_count = gr.Slider(2, MAX_APPLICANTS, value=8, step=1, label="How many random applicants")
            random_btn = gr.Button("Generate random applicants")
            csv_file = gr.File(label="…or upload a CSV (name, gpa, volunteer_hours, essay_score)",
                               file_types=[".csv"], type="filepath", height=110)

    summary = gr.Markdown()

    gr.Markdown("## Watch merge sort step by step")
    gr.HTML(legend_html())
    with gr.Row():
        with gr.Column(scale=3):
            picture = gr.HTML(elem_id="sort-picture")
        with gr.Column(scale=2):
            with gr.Row():
                prev_btn = gr.Button("Previous", min_width=60)
                next_btn = gr.Button("Next", variant="primary", min_width=60)
            with gr.Row():
                play_btn = gr.Button("Play", min_width=60)
                pause_btn = gr.Button("Pause", min_width=60)
            step_slider = gr.Slider(0, 1, value=0, step=1, label="Step (drag to jump)")
            explanation = gr.Markdown("Click **Rank applicants** to start.")
            with gr.Accordion("Predict the comparison (mini game)", open=True):
                gr.Markdown("On a **Compare** step, guess who wins *before* pressing Next.")
                with gr.Row():
                    guess_left = gr.Button("Left goes first", min_width=60)
                    guess_right = gr.Button("Right goes first", min_width=60)
                quiz_feedback = gr.Markdown()
                quiz_score = gr.Markdown("Score: 0 / 0")

    gr.Markdown("## Results")
    with gr.Row():
        shortlist_out = gr.Dataframe(
            headers=["Rank", "Name", "GPA", "Volunteer hours", "Essay", "Final score"],
            label="Shortlist (top N)", interactive=False)
        ranking_out = gr.Dataframe(
            headers=["Rank", "Name", "GPA", "Volunteer hours", "Essay", "Final score"],
            label="Full ranking", interactive=False)

    timer = gr.Timer(0.9, active=False)

    # ---- wiring ----
    sample_btn.click(load_sample, outputs=table)
    random_btn.click(load_random, inputs=random_count, outputs=table)
    csv_file.upload(load_csv, inputs=csv_file, outputs=table)

    rank_btn.click(
        run_sort, inputs=[table, top_n],
        outputs=[sort_state, step_slider, picture, explanation,
                 shortlist_out, ranking_out, summary, quiz_state],
    ).then(lambda: ("", "Score: 0 / 0"), outputs=[quiz_feedback, quiz_score])

    step_slider.change(show_step, inputs=[sort_state, step_slider], outputs=[picture, explanation]
                       ).then(lambda: "", outputs=quiz_feedback)  # old feedback no longer applies
    prev_btn.click(lambda s, n: move(s, n, -1), inputs=[sort_state, step_slider], outputs=step_slider)
    next_btn.click(lambda s, n: move(s, n, +1), inputs=[sort_state, step_slider], outputs=step_slider)
    play_btn.click(lambda: gr.update(active=True), outputs=timer)
    pause_btn.click(lambda: gr.update(active=False), outputs=timer)
    timer.tick(autoplay_tick, inputs=[sort_state, step_slider], outputs=[step_slider, timer])

    guess_left.click(lambda s, n, q: predict(s, n, q, "left"),
                     inputs=[sort_state, step_slider, quiz_state],
                     outputs=[quiz_state, quiz_feedback, quiz_score])
    guess_right.click(lambda s, n, q: predict(s, n, q, "right"),
                      inputs=[sort_state, step_slider, quiz_state],
                      outputs=[quiz_state, quiz_feedback, quiz_score])


if __name__ == "__main__":
    # Render tells the app which port to use through the PORT environment variable;
    # 0.0.0.0 makes the server reachable from outside the container.
    demo.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)))
