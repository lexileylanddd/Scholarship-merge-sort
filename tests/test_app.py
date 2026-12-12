"""
Tests for the Scholarship Shortlist merge sort app.

Run with:  python -m pytest -v

sorted() is used ONLY here, to check that the hand-written merge sort in
app.py gives the same answer as Python's (also stable) built-in sort.
"""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app  # noqa: E402


def make(rows):
    applicants, errors = app.parse_applicants(rows)
    assert errors == [], errors
    return applicants


def names(lst):
    return [a["name"] for a in lst]


def expected_order(applicants):
    # Reference answer: score high -> low, ties keep original order (stable)
    return sorted(applicants, key=lambda a: -a["score"])


# ---------------------------------------------------------------- scoring

def test_score_formula_perfect_applicant():
    assert app.final_score(4.3, 100, 100) == 100.0


def test_score_formula_zero_applicant():
    assert app.final_score(0, 0, 0) == 0.0


def test_volunteer_hours_are_capped_at_100():
    assert app.final_score(3.0, 100, 80) == app.final_score(3.0, 500, 80)


def test_score_formula_example():
    # 50*3.9/4.3 + 30*0.88 + 20*0.40 = 45.35 + 26.4 + 8 = 79.75
    assert app.final_score(3.9, 40, 88) == 79.75


# ---------------------------------------------------------------- sorting

def test_sample_data_matches_reference():
    apps = make(app.SAMPLE_ROWS)
    result, steps, comparisons = app.merge_sort_with_steps(apps)
    assert names(result) == names(expected_order(apps))


def test_ties_are_stable():
    # Aisha and Emma have identical numbers; Aisha applied first so must stay first
    apps = make(app.SAMPLE_ROWS)
    result, _, _ = app.merge_sort_with_steps(apps)
    order = names(result)
    assert order.index("Aisha") < order.index("Emma")


def test_all_equal_scores_keep_original_order():
    rows = [[f"P{k}", "3.0", "50", "70"] for k in range(7)]
    apps = make(rows)
    result, _, _ = app.merge_sort_with_steps(apps)
    assert names(result) == [f"P{k}" for k in range(7)]


def test_single_applicant():
    apps = make([["Solo", "3.5", "20", "80"]])
    result, steps, comparisons = app.merge_sort_with_steps(apps)
    assert names(result) == ["Solo"]
    assert comparisons == 0
    assert [s["kind"] for s in steps] == ["start", "done"]


def test_two_applicants_reversed():
    apps = make([["Low", "2.0", "0", "50"], ["High", "4.0", "100", "95"]])
    result, _, comparisons = app.merge_sort_with_steps(apps)
    assert names(result) == ["High", "Low"]
    assert comparisons == 1


def test_already_sorted_input():
    rows = [["A", "4.3", "100", "100"], ["B", "4.0", "80", "90"],
            ["C", "3.0", "50", "70"], ["D", "2.0", "10", "50"]]
    result, _, _ = app.merge_sort_with_steps(make(rows))
    assert names(result) == ["A", "B", "C", "D"]


def test_reverse_sorted_input():
    rows = [["D", "2.0", "10", "50"], ["C", "3.0", "50", "70"],
            ["B", "4.0", "80", "90"], ["A", "4.3", "100", "100"]]
    result, _, _ = app.merge_sort_with_steps(make(rows))
    assert names(result) == ["A", "B", "C", "D"]


def test_random_lists_match_reference():
    random.seed(121)
    for _ in range(300):
        size = random.randint(1, app.MAX_APPLICANTS)
        # few distinct values -> lots of ties, which is the hard case for stability
        rows = [[f"N{k}", str(random.choice([2.0, 3.0, 4.0])),
                 str(random.choice([0, 50, 150])), str(random.choice([60, 80]))]
                for k in range(size)]
        apps = make(rows)
        result, _, _ = app.merge_sort_with_steps(apps)
        assert names(result) == names(expected_order(apps))


def test_input_list_is_not_modified():
    apps = make(app.SAMPLE_ROWS)
    before = names(apps)
    app.merge_sort_with_steps(apps)
    assert names(apps) == before


def test_comparisons_within_n_log_n():
    random.seed(7)
    for size in [2, 5, 8, 16, 30]:
        apps = make(app.random_rows(size))
        _, _, comparisons = app.merge_sort_with_steps(apps)
        # merge sort never needs more than n*ceil(log2 n) comparisons
        log = 0
        while (1 << log) < size:
            log += 1
        assert comparisons <= size * log


def test_every_step_is_a_permutation():
    apps = make(app.random_rows(12))
    _, steps, _ = app.merge_sort_with_steps(apps)
    for step in steps:
        assert sorted(step["order"]) == list(range(12))


def test_no_builtin_sort_in_app_source():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")
    code = open(path, encoding="utf-8").read()
    # look only at code, not the docstring that mentions sorted()
    body = code.split('"""', 2)[2]
    assert "sorted(" not in body
    assert ".sort(" not in body
    assert "heapq" not in body


# ---------------------------------------------------------------- validation

def test_empty_table_is_rejected():
    _, errors = app.parse_applicants([])
    assert len(errors) == 1 and "empty" in errors[0]


def test_blank_rows_are_skipped():
    apps = make([["", "", "", ""], ["Ana", "3.0", "10", "70"], [None, None, None, None]])
    assert names(apps) == ["Ana"]


def test_non_numeric_gpa():
    _, errors = app.parse_applicants([["Ana", "abc", "10", "70"]])
    assert any("GPA must be a number" in e for e in errors)


def test_out_of_range_values():
    _, errors = app.parse_applicants([["Ana", "5.0", "-3", "120"]])
    assert len(errors) == 3


def test_missing_name_and_missing_value():
    _, errors = app.parse_applicants([["", "3.0", "", "70"]])
    assert any("name is missing" in e for e in errors)
    assert any("Volunteer hours is missing" in e for e in errors)


def test_too_many_applicants():
    rows = app.random_rows(app.MAX_APPLICANTS + 1)
    _, errors = app.parse_applicants(rows)
    assert any("at most" in e for e in errors)


def test_top_n_clamping():
    assert app.parse_top_n(10, 4)[0] == 4
    assert app.parse_top_n(0, 4)[0] == 1
    assert app.parse_top_n(None, 4)[0] == 3
    assert app.parse_top_n(2, 4) == (2, "")


def test_names_are_html_escaped():
    apps = make([["<b>x</b>", "3.0", "10", "70"], ["Bo", "3.5", "10", "70"]])
    _, steps, _ = app.merge_sort_with_steps(apps)
    html = app.render_step(apps, steps[-1], 1)
    assert "<b>x</b>" not in html and "&lt;b&gt;" in html


# ---------------------------------------------------------------- UI handlers

def test_run_sort_success_outputs():
    state, _, picture, explanation, shortlist, ranking, summary, _ = app.run_sort(app.SAMPLE_ROWS, 3)
    assert len(shortlist) == 3 and len(ranking) == 8
    assert ranking[0][1] == "Hana"
    assert "Result" in summary


def test_run_sort_with_bad_input_shows_errors_instead_of_crashing():
    outputs = app.run_sort([["Ana", "four", "10", "70"]], 3)
    state, summary = outputs[0], outputs[6]
    assert state is None
    assert "Please fix" in summary and "GPA must be a number" in summary


def test_prediction_game():
    state = app.run_sort(app.SAMPLE_ROWS, 3)[0]
    first_compare = next(k for k, s in enumerate(state["steps"]) if s["kind"] == "compare")
    quiz = app.fresh_quiz()
    # Aisha (79.75) vs Ben (79.71): the left applicant wins
    quiz, feedback, score = app.predict(state, first_compare + 1, quiz, "left")
    assert "Correct" in feedback and score == "Score: 1 / 1"
    # answering the same comparison again does not change the score
    quiz, feedback, score = app.predict(state, first_compare + 1, quiz, "right")
    assert score == "Score: 1 / 1"


def test_csv_loading(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("name,gpa,volunteer_hours,essay_score\nAna,3.0,10,70\nBo,3.5,0,90\n")
    rows = app.rows_from_csv(str(path))
    assert rows == [["Ana", "3.0", "10", "70"], ["Bo", "3.5", "0", "90"]]
