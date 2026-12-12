# Scholarship Shortlist: Merge Sort Visualizer

This is a Gradio app that ranks scholarship applicants by a final score using merge sort (written by hand, no built-in sorting). It shows the top N applicants as a shortlist and lets you step through every split, comparison and merge so you can see how the ranking was built.

- Live app (Render): https://scholarship-merge-sort-l9ib.onrender.com/
- GitHub repo: https://github.com/lexileylanddd/Scholarship-merge-sort

## Chosen Problem

I chose problem idea 3, the Scholarship Shortlist. Each applicant has a name, GPA, volunteer hours and an essay score. The app turns those into one final score, ranks everyone from highest to lowest, and shows the top N.

My final score is out of 100:

```
final = 50 × (GPA ÷ 4.3) + 30 × (essay ÷ 100) + 20 × (min(volunteer hours, 100) ÷ 100)
```

| Part | Weight | Reason |
|---|---|---|
| GPA (Queen's 4.3 scale) | 50 | Grades are the main thing most scholarships look at. |
| Essay (0–100) | 30 | Shows motivation and how well the applicant communicates. |
| Volunteer hours (capped at 100) | 20 | Rewards volunteering, but the cap means someone with 1000 hours can't outweigh their grades. |

Scores are rounded to 2 decimal places. That way, if two scores look the same on screen, they really are the same, and the tie rule applies to them.

Tie rule: if two applicants have the same final score, whoever applied first (is higher up in the input table) is ranked first.

## Chosen Algorithm: Merge Sort

Why merge sort fits this problem:

- Merge sort is stable, meaning equal items stay in their original order. This handles my tie rule automatically, so I don't need an extra tie-breaker. Quick sort isn't stable, so it would need one. The sample data has a tie on purpose (Aisha and Emma, both 79.75) to show this.
- Merge sort is always O(n log n), no matter how the input is arranged. Quick sort can slow down to O(n²) in bad cases, like a list that is already sorted (depending on the pivot choice).
- It is easy to show visually. Each step is "split in half, sort each half, merge them back", and a merge is just a series of "which front applicant is better?" questions.

Preconditions and how the app checks them:

| Precondition | How the app checks it |
|---|---|
| Every applicant has a name and three numbers | `parse_applicants()` rejects missing or non-numeric cells and says which row and field is wrong |
| GPA is 0–4.3, essay is 0–100, hours is 0–5000 | Range checks with an error message (the 5000 limit is there to catch typos) |
| Between 1 and 30 applicants | An empty table gives an error, and so does more than 30 (the animation gets hard to read past that) |
| Top N is between 1 and the number of applicants | `parse_top_n()` adjusts it and tells the user what it changed |
| The data does not need to be in any order | Merge sort works on any starting order, so nothing needs checking here |

Data types and structures:

- Each applicant is a dict: `{"id", "name", "gpa", "hours", "essay", "score"}`. `gpa`, `hours`, `essay` and `score` are floats, and `id` is an int (the applicant's position in the original table).
- The list being sorted is a Python list of these dicts.
- Each animation step is a dict that stores the current order (a list of ids), which positions to highlight, and a message explaining the step.

No built-in sorting: `app.py` doesn't use `sorted()`, `list.sort()`, `heapq` or `in` membership checks. `sorted()` is only used in `tests/test_app.py` to check my results, and one test (`test_no_builtin_sort_in_app_source`) scans `app.py` to make sure `sorted()`, `.sort()` and `heapq` aren't used.

What the user sees during the simulation:

| Colour | Meaning |
|---|---|
| Light blue | In the left half of the current split or merge |
| Light orange | In the right half |
| Dark blue / dark orange outline, bold name | The two applicants being compared right now (the front of each half) |
| Bright green | The applicant that was just placed in the merged result |
| Pale green | Part of a group that has already been merged and sorted |
| Gold, with a SHORTLIST badge | Final ranking (the top N get the badge) |
| Faded grey | Not part of the current step |

On a split step, a dashed line shows where the list is cut. The length of each bar shows the score, stretched so the lowest score has the shortest bar and the highest has the longest, which makes small differences easier to see. A text panel explains each step in plain English, for example: "Aisha has the higher score (79.75 > 79.71). Aisha moves to position 1." It also shows the recursion depth and how many comparisons have been made so far.

I also added a small "Predict the comparison" game. On each Compare step, the user can guess whether the left or right applicant will go first before pressing Next, and the app keeps track of their score.

## Demo

![Demo GIF: stepping through merge sort on the sample data](screenshots/demo.gif)

| Input | Split step | Compare step (with prediction) |
|---|---|---|
| ![](screenshots/01_input.png) | ![](screenshots/02_split.png) | ![](screenshots/03_compare.png) |

| Place step | Finished, with shortlist badges | Input validation |
|---|---|---|
| ![](screenshots/04_place.png) | ![](screenshots/05_done.png) | ![](screenshots/07_error.png) |

Full page after a run: [`screenshots/06_full_result.png`](screenshots/06_full_result.png)

## Problem Breakdown & Computational Thinking

### Flowchart

```mermaid
flowchart TD
    A([User enters / loads applicants<br/>table, sample, random, or CSV]) --> B[Click 'Rank applicants']
    B --> C{Input valid?<br/>names, numbers, ranges,<br/>1–30 rows}
    C -- No --> D[Show list of problems<br/>with row + field] --> A
    C -- Yes --> E[Compute final score<br/>for each applicant]
    E --> F[merge_sort range 0..n]
    F --> G{Range has<br/>≤ 1 applicant?}
    G -- Yes --> H[Already sorted: return]
    G -- No --> I[Split at middle<br/>record SPLIT step]
    I --> J[merge_sort left half]
    I --> K[merge_sort right half]
    J --> L
    K --> L[Merge: compare fronts<br/>record COMPARE step]
    L --> M{left.score ≥ right.score?}
    M -- Yes / tie --> N[Take left applicant<br/>record PLACE step]
    M -- No --> O[Take right applicant<br/>record PLACE step]
    N --> P{Both halves<br/>still have items?}
    O --> P
    P -- Yes --> L
    P -- No --> Q[Copy leftovers<br/>record MERGED step]
    Q --> R[Show ranking, top-N shortlist,<br/>summary + step-by-step viewer]
    R --> S([User steps with Previous / Next / Play,<br/>or plays the prediction game])
```

### The four pillars

Decomposition: I split the task into smaller parts, each with its own function.
- Read and check the table: `parse_applicants()`, `parse_top_n()`
- Work out each applicant's score: `final_score()`
- Sort: `merge_sort_with_steps()`, which is split into the splitting part (`sort_range`) and the merging part (`merge`)
- Draw a step: `render_step()`. Explain a step: `explain_step()`
- Move between steps, autoplay, and the prediction game: `show_step()`, `move()`, `autoplay_tick()`, `predict()`

Pattern recognition:
- The same split, sort both halves, merge pattern repeats at every level of the recursion until the pieces have only 1 applicant.
- Each merge repeats one small pattern: look at the front of both halves, compare their scores, move the higher one to the result. This continues until one half is empty, and then the rest of the other half is copied over.
- There are about log₂ n levels and each level does at most n comparisons, so the total is O(n log n).

Abstraction (what is shown and what is hidden):
- Shown: names, scores as bars, which half each applicant is in, the two being compared, where the winner goes, the comparison count, the recursion depth, and a sentence explaining each step.
- Hidden: the temporary `left` and `right` lists, the index variables (`i`, `j`, `k`), and the call stack. Instead, the display shows the current arrangement (merged so far, then what's left of the left half, then what's left of the right half), so you can watch applicants move into place. Calls on 1-item lists aren't shown as their own steps; the split message just says that a half with one applicant is already sorted.
- GPA, hours and essay are shown in the results tables but not in the animation, since only the final score affects the order.

Algorithm design (input → process → output):
- Input (GUI): an editable table (name, GPA, volunteer hours, essay score), buttons to load sample data or generate random applicants, a CSV upload, and a Top N box.
- Process: check the input, compute the scores, then run merge sort while recording each step. With the 8 sample applicants this gives 55 steps.
- Output (GUI): a summary (comparisons, cutoff score, a note about ties), the step-by-step bar view with Previous / Next / Play / Pause and a slider, the shortlist table and the full ranking table.

## Steps to Run

### Locally

```bash
git clone https://github.com/lexileylanddd/Scholarship-merge-sort.git
cd Scholarship-merge-sort
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open http://localhost:7860 in your browser.

To run the tests:

```bash
pip install -r requirements-dev.txt
python -m pytest -v
```

### Using the app

1. Use the sample data, edit the table, click "Generate random applicants", or upload a CSV (you can try `data/sample_applicants.csv`).
2. Choose Top N.
3. Click "Rank applicants". The summary and result tables will appear.
4. Use Next / Previous, drag the step slider, or press Play to watch the sort. On Compare steps you can try the prediction game.

### Files

| File | Purpose |
|---|---|
| `app.py` | The whole app: scoring, input checking, merge sort with step recording, drawing, and the Gradio UI |
| `requirements.txt` | Runtime dependency (Gradio) |
| `requirements-dev.txt` | Test dependency (pytest) |
| `render.yaml` | Render settings (build and start commands) |
| `tests/test_app.py` | 28 automated tests |
| `data/sample_applicants.csv` | Example CSV for the upload feature |
| `screenshots/` | Demo GIF and screenshots |

## Render Link

https://scholarship-merge-sort-l9ib.onrender.com/

To deploy on Render: New → Web Service → connect the GitHub repo → Runtime: Python 3 → Build command: `pip install -r requirements.txt` → Start command: `python app.py` → Instance type: Free. (You can also use New → Blueprint, which reads `render.yaml`.) The app uses Render's `PORT` environment variable and listens on `0.0.0.0`, so nothing else needs to be set. On the free plan the app goes to sleep when it isn't being used, so the first load can take 30–60 seconds.

## Testing

The automated tests are in `tests/test_app.py` (28 tests, all passing). Some tests compare my results to Python's `sorted()`, which is also stable. I only use it there as the correct answer to check against. I also tested the app by hand in the browser (see the screenshots).

| # | Test case | Input | Expected | Actual | Result |
|---|---|---|---|---|---|
| 1 | Typical case (sample data) | 8 applicants | Hana 82.01, Aisha 79.75, Emma 79.75, Ben 79.71, Chloe 77.27, Farah 76.86, Diego 74.86, Gus 73.03 | Same order, 16 comparisons | Pass |
| 2 | Tie / stability | Aisha and Emma identical (79.75), Aisha applied first | Aisha before Emma | Aisha #2, Emma #3 | Pass |
| 3 | All scores equal | 7 identical applicants P0–P6 | Original order unchanged | P0…P6 | Pass |
| 4 | Single applicant | 1 row | Returned as is, 0 comparisons, "already sorted" message | Same | Pass |
| 5 | Two applicants, reversed | Low, High | High, Low with 1 comparison | Same | Pass |
| 6 | Already sorted | A > B > C > D | A, B, C, D | Same | Pass |
| 7 | Reverse sorted | D < C < B < A | A, B, C, D | Same | Pass |
| 8 | 300 random lists (1–30 items, many ties) | Random | Matches `sorted()` exactly | All 300 match | Pass |
| 9 | Comparison count | n = 2, 5, 8, 16, 30 | ≤ n·⌈log₂ n⌉ | Within bound | Pass |
| 10 | Every animation step is valid | 12 random applicants | Each snapshot has every applicant exactly once | Same | Pass |
| 11 | Original list not changed | Sample data | Input order unchanged after sorting | Unchanged | Pass |
| 12 | Empty table | No rows | Error "The table is empty…" | Shown | Pass |
| 13 | Blank rows mixed in | Blank, Ana, blank | Blank rows ignored, Ana kept | Same | Pass |
| 14 | Non-numeric GPA | `abc` | "Row 1 (Aisha): GPA must be a number (you entered 'abc')" | Shown (screenshot 07) | Pass |
| 15 | Out of range | GPA 5.0, hours −5, essay 120 | 3 range errors | 3 errors | Pass |
| 16 | Missing name / missing value | Blank name, blank hours | Both errors reported | Same | Pass |
| 17 | Too many applicants | 31 rows | "Please use at most 30" | Shown | Pass |
| 18 | Top N too big / zero / blank | 10 of 4, 0, None | Changed to 4 / 1 / 3 with a note | Same | Pass |
| 19 | Volunteer cap | 100 h vs 500 h | Same score | Same | Pass |
| 20 | Score formula | GPA 3.9, 40 h, essay 88 | 79.75 | 79.75 | Pass |
| 21 | HTML in a name | `<b>x</b>` | Shown as plain text | Shown as plain text | Pass |
| 22 | Bad input in the UI | GPA "four" | Error message, no crash | Error shown | Pass |
| 23 | Prediction game | Guess "left" on Aisha vs Ben | Correct, score 1/1; guessing again on the same step doesn't change the score | Same | Pass |
| 24 | CSV upload | Header + 2 rows | Header skipped, 2 rows loaded | Same | Pass |
| 25 | No built-in sort in `app.py` | Source scan | No `sorted(`, `.sort(`, `heapq` | None found | Pass |

Manual checks in the browser: Play stops at the last step; Previous on the first step and Next on the last step don't go out of range; random generation works with 2 and with 30 applicants; uploading `data/sample_applicants.csv` loads correctly.

## Author & AI Acknowledgment

Author: Lexi Dufton Leyland, 20535351, CISC 121, Queen's University, Fall 2026

AI use (Level 3-4): 
I used Claude to assist me on this project. I began by planning myself. I chose the Scholarship Shortlist problem and wrote the scoring formula, including the weights and the 100-hour volunteer cap. I also picked merge sort because it is stable, so my tie rule (earlier applicant first) would work without an extra tie-breaker. I sketched the four computational-thinking pillars and the flowchart by hand. Then I gave Claude my plan and asked it to draft the step-recording version of merge sort (merge_sort_with_steps), the Gradio layout and a first set of pytest tests. But i didn't use the code as it came. The first draft used in checks and one sorted() call inside app.py, which the project rules don't allow. i removed them and added test_no_builtin_sort_in_app_source so that mistake can't come back. While testing the sample data, I found that two applicants who both showed 79.75 on screen weren't being treated as tied, because their unrounded scores were slightly different. I fixed this by rounding scores to two decimals. I also traced the 8-applicant example by hand to check that the 16 comparisons and the order of each merge were right. The colour legend and the "Predict the comparison" game were my ideas. The AI helped me write the HTML for them, and I changed the colours and messages until a friend who doesn't program could follow them. I wrote the README myself but used Claude to check that every rubric section was covered.

Sources:
- CISC 121 course notes on merge sort and computational thinking
- Gradio documentation: https://www.gradio.app/docs
- Render documentation, "Deploy a Python web service": https://render.com/docs
- VisuAlgo sorting visualizations (idea for the colour coding): https://visualgo.net/en/sorting
