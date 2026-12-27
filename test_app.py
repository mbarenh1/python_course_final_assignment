"""Tests for the typing game. Scores and games go to temporary files, never the real ones."""

import json
import random

import pytest
from markupsafe import escape

import app as game
from app import make_passage, missed_words, rating, score


@pytest.fixture
def client(tmp_path):
    game.app.config.update(TESTING=True, SCORES_FILE=tmp_path / "scores.json",
                           GAMES_FILE=tmp_path / "games.jsonl")
    with game.app.test_client() as c:
        yield c


# ── Passages ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("topic, words", [("yeast", game.YEAST_WORDS), ("evolution", game.EVOLUTION_WORDS)])
def test_easy_passage_is_25_words_from_the_topic(topic, words):
    passage = make_passage(topic, "easy", random.Random(1)).split()
    assert len(passage) == 25
    assert all(w in words for w in passage)


@pytest.mark.parametrize("topic, level, pool", [
    ("yeast", "medium", game.YEAST_MEDIUM),
    ("yeast", "hard", game.YEAST_HARD),
    ("evolution", "medium", game.EVOLUTION_MEDIUM),
    ("evolution", "hard", game.EVOLUTION_HARD),
])
def test_set_passages_come_from_their_topic_and_level(topic, level, pool):
    assert make_passage(topic, level, random.Random(3)) in pool


@pytest.mark.parametrize("topic, level", [("yeast", "impossible"), ("astronomy", "easy")])
def test_unknown_topic_or_level_raises(topic, level):
    with pytest.raises(ValueError):
        make_passage(topic, level)


def test_every_passage_can_be_typed_on_a_plain_keyboard():
    for pool in game.TOPICS.values():
        for text in pool["words"] + pool["medium"] + pool["hard"]:
            assert text.isascii(), text


# ── Scoring ───────────────────────────────────────────────────────────────────

def test_perfect_typing():
    text = "hello world again"           # 17 characters
    res = score(text, text, 60)
    assert res["accuracy"] == 100.0
    assert res["gross_wpm"] == res["net_wpm"] == round(17 / 5, 1)
    assert res["missed_words"] == []


def test_speed_scales_with_time():
    text = "a" * 50                       # 10 "words"
    assert score(text, text, 60)["net_wpm"] == 10.0
    assert score(text, text, 30)["net_wpm"] == 20.0


def test_typo_lowers_accuracy_and_net_speed():
    res = score("the cat sat", "the bat sat", 60)
    assert res["accuracy"] == round(100 * 10 / 11, 1)
    assert res["net_wpm"] < res["gross_wpm"]
    assert res["missed_words"] == [("cat", "bat")]


def test_one_skipped_letter_does_not_ruin_the_rest():
    # Comparing letter by letter at the same position would mark everything
    # after the skip as wrong; the alignment should only lose one character.
    target = "typing is fun to practise"
    res = score(target, "typng is fun to practise", 60)
    assert res["correct_chars"] == len(target) - 1


def test_stopping_early_counts_the_rest_as_missed():
    res = score("one two three four", "one two", 60)
    assert res["accuracy"] == round(100 * 7 / 18, 1)
    assert [w for w, _ in res["missed_words"]] == ["three", "four"]


def test_extra_text_costs_accuracy():
    assert score("short", "short and extra words", 60)["accuracy"] < 100


def test_whitespace_and_windows_newlines_are_ignored_at_the_ends():
    assert score("a b", "  a b\r\n", 10)["accuracy"] == 100.0


def test_corrected_mistakes_lower_accuracy():
    res = score("the cat sat", "the cat sat", 60, [(4, "b"), (7, "x")])
    assert res["accuracy"] == round(100 * 11 / 13, 1)
    assert res["slips"] == 2
    assert res["gross_wpm"] > res["net_wpm"]
    assert res["missed_words"] == [("cat", "b"), ("cat", "catx")]


def test_slip_in_the_last_word_and_early_space():
    assert game.slipped_words("the cat", [(6, " ")]) == [("cat", "ca␣")]


@pytest.mark.parametrize("text", ["", "nope", "5", '[[99, "x"], [-1, "x"], ["0", "x"], [0], [true, "x"], [0, ""]]'])
def test_malformed_slips_are_ignored(text):
    assert game.parse_slips(text, "the cat") == []


def test_zero_time_is_rejected():
    with pytest.raises(ValueError):
        score("x", "x", 0)


def test_missed_words_pairs_skipped_word_with_empty():
    assert missed_words("red green blue", "red blue") == [("green", "")]


@pytest.mark.parametrize("wpm, acc, expected", [
    (90, 70, "Slow down"),
    (80, 98, "Blazing"),
    (55, 95, "Great"),
    (40, 95, "Solid"),
    (20, 95, "Good start"),
])
def test_rating(wpm, acc, expected):
    assert rating(wpm, acc).startswith(expected)


# ── High scores ───────────────────────────────────────────────────────────────

def test_scores_are_saved_sorted_and_ranked(client):
    game.add_score("Slow", "easy", {"net_wpm": 20, "accuracy": 90})
    top, rank = game.add_score("Fast", "hard", {"net_wpm": 60, "accuracy": 95})
    assert rank == 1
    assert [s["name"] for s in top] == ["Fast", "Slow"]
    saved = json.loads(game.app.config["SCORES_FILE"].read_text(encoding="utf-8"))
    assert len(saved) == 2


def test_blank_name_becomes_anonymous(client):
    top, _ = game.add_score("   ", "easy", {"net_wpm": 1, "accuracy": 1})
    assert top[0]["name"] == "Anonymous"


def test_broken_scores_file_is_treated_as_empty(client):
    game.app.config["SCORES_FILE"].write_text("not json", encoding="utf-8")
    assert game.load_scores() == []


# ── Pages ─────────────────────────────────────────────────────────────────────

def test_home_page_shows_a_passage(client):
    page = client.get("/?topic=evolution&level=medium").get_data(as_text=True)
    assert "Typing Game" in page
    assert any(escape(p) in page for p in game.EVOLUTION_MEDIUM)


def test_bad_topic_and_level_fall_back_to_yeast_medium(client):
    page = client.get("/?topic=nope&level=nope").get_data(as_text=True)
    assert 'class="on">yeast' in page
    assert 'class="on">medium' in page
    assert any(escape(p) in page for p in game.YEAST_MEDIUM)


def test_result_page_shows_score_and_saves_it(client):
    resp = client.post("/result", data={
        "passage": "the cat sat", "typed": "the bat sat", "seconds": "6",
        "level": "easy", "topic": "evolution", "name": "Tester",
    })
    page = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "90.9%" in page                # accuracy
    assert "bat" in page and "cat" in page  # the word to practise
    assert "Tester" in page                 # on the high-score table
    assert game.load_scores()[0]["name"] == "Tester"
    assert game.load_scores()[0]["topic"] == "evolution"


def test_result_page_counts_corrected_mistakes(client):
    page = client.post("/result", data={
        "passage": "the cat sat", "typed": "the cat sat", "seconds": "6", "slips": '[[4, "b"]]',
    }).get_data(as_text=True)
    assert "91.7%" in page
    assert "1 mistake while typing" in page
    assert "No mistakes" not in page


@pytest.mark.parametrize("data", [
    {"passage": "abc", "typed": "", "seconds": "5"},
    {"passage": "abc", "typed": "abc", "seconds": "0"},
    {"passage": "abc", "typed": "abc", "seconds": "fast"},
    {"passage": "", "typed": "abc", "seconds": "5"},
])
def test_incomplete_submissions_go_back_home(client, data):
    resp = client.post("/result", data=data)
    assert resp.status_code == 302
    assert game.load_scores() == []
    assert game.load_games().empty


# ── Progress ──────────────────────────────────────────────────────────────────

def play(client, name="Tester", level="easy", seconds="6", slips="[]"):
    return client.post("/result", data={
        "passage": "the cat sat", "typed": "the cat sat", "seconds": seconds,
        "level": level, "topic": "yeast", "name": name, "slips": slips,
    })


def test_every_game_is_saved_in_order_with_its_mistakes(client):
    for _ in range(60):  # more than the high-score file keeps
        play(client)
    play(client, name=" ", slips='[[4, "b"]]')
    games = game.load_games()
    assert len(games) == 61
    assert games.iloc[-1]["name"] == "Anonymous"
    assert games.iloc[-1]["mistakes"] == [["c", "b"]]


def test_unreadable_history_lines_are_skipped(client):
    play(client)
    with open(game.app.config["GAMES_FILE"], "a", encoding="utf-8") as f:
        f.write('not json\n5\n{"name": "half a game"}\n')
    play(client)
    assert len(game.load_games()) == 2


def test_progress_page_filters_games_and_summarises_them(client):
    play(client, name="Ann", level="easy", seconds="6")    # 22 wpm
    play(client, name="Ann", level="hard", seconds="12")   # 11 wpm
    play(client, name="Bob", level="easy", seconds="3")    # 44 wpm
    games = game.filter_games(game.load_games(), {"name": "Ann", "topic": "", "level": ""})
    assert game.summarise(games) == {
        "games": 2, "best_wpm": 22.0, "average_wpm": 16.5, "average_accuracy": 100.0}
    page = client.get("/progress?name=Ann").get_data(as_text=True)
    assert "16.5" in page
    assert "<td>Bob</td>" not in page


def test_progress_page_without_games(client):
    assert "No games here yet" in client.get("/progress").get_data(as_text=True)
    assert client.get("/progress.png").status_code == 404


@pytest.mark.parametrize("theme", ["light", "dark", "nope"])
def test_progress_chart_is_a_png(client, theme):
    play(client)
    resp = client.get(f"/progress.png?theme={theme}")
    assert resp.mimetype == "image/png"
    assert resp.data.startswith(b"\x89PNG")
