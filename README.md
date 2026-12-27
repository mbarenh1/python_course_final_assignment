# python_course_final_assignment
Python Course Final Project Fall 2026

This project starts from the Day 08 assignment: the Yeast & Evolution Typing Game.

## Yeast & Evolution Typing Game

A Flask website for testing how fast and how accurately you type, while you
learn about yeast or evolution. Pick a topic and a level, type the passage, and get your speed, your accuracy, the words you got wrong,
and a place on the high-score table.

### Run

```
python -m pip install -r requirements.txt
python app.py            # then open http://127.0.0.1:5000
python -m pytest         # tests
```

### How to play

1. Choose a topic and a level:

   | | Yeast | Evolution |
   | --- | --- | --- |
   | **easy**: 25 random words | colony, diploid, agar, glycerol, ... | selection, drift, allele, clade, ... |
   | **medium**: a short passage | budding, mating, spores, the genome, fermentation | natural selection, mutation, drift, common ancestry, speciation, yeast's whole-genome duplication |
   | **hard**: numbers and punctuation | lab protocols: YPD, OD600, dilutions, glycerol stocks | Darwin 1859, Hardy-Weinberg, Lenski's E. coli experiment, the timeline of life, generations in yeast evolution experiments |

   Everything can be typed on a normal keyboard, with no special symbols.
2. Start typing in the box. The clock starts with your first key. Letters turn
   green when they're right and red when they're wrong. After a wrong letter you
   can't continue until you delete it and type the right one.
3. The game finishes by itself when you reach the end of the passage. You can
   also press **Finish** to stop early. Pasting is turned off.

### What you get back

| Result | What it means |
| --- | --- |
| Net words per minute | Correct characters ÷ 5 per minute. Fixing mistakes takes time, so they lower it. |
| Raw speed | Everything you typed ÷ 5 per minute, including wrong letters you fixed |
| Accuracy | Characters that line up with the passage, out of the longer of the two texts plus every wrong letter you typed. Missing text and mistakes cost points, even mistakes you fixed. |
| Words to practise | Each word you mistyped or skipped, next to what you typed instead (up to the wrong letter) |
| High scores | The top 10 results with topic and level, saved in `scores.json` |

### Progress page

Every game you finish is saved in `games.jsonl`, one line per game, with the
date and time, the scores and each wrong key. The **Progress** page
(http://127.0.0.1:5000/progress) shows:

- how many games you've played, your best and average speed, and your average accuracy
- a graph of speed and accuracy for each game, with the average of the last 5 games
- a table of your latest 20 games

You can filter it by player, topic and level. Use the same name each time you
play so your games stay together. pandas does the calculations and matplotlib
draws the graph.

A "word" is counted as 5 characters, which is the usual rule in typing tests.

The typed text is lined up with the passage using Python's `difflib.SequenceMatcher`.
That way, one skipped letter costs only that letter, and the rest of the text
isn't marked wrong for being shifted over.

### Files

| File | What it does |
| --- | --- |
| `app.py` | Passages for both topics (`TOPICS`), scoring (`score`, `missed_words`, `rating`), high scores, game history, the progress graph, and the Flask routes |
| `templates/index.html` | The game page: the passage with live colouring, a timer and live speed |
| `templates/result.html` | The results page |
| `templates/progress.html` | The progress page |
| `templates/_scores.html` | The high-score table, used on both pages |
| `test_app.py` | 47 tests for the scoring, passages for both topics, high scores, progress and pages. They write scores and games to temporary files. |

## Changes since the Day 08 version

The first two changes were requested after playing the game, because it reported 100%
accuracy even when mistakes had been made. It only checked the final text, so
any typo that was fixed before finishing didn't count.

1. **Accuracy now counts mistakes you corrected.** Every wrong letter lowers the
   score, even if you delete it and type the right one:

   accuracy = correct characters ÷ (passage length + wrong letters typed)

   For example, one corrected typo in an 11-character passage gives 91.7%, not 100%.
2. **You can't continue until you fix your mistake.** After a wrong letter,
   nothing else can be typed until you delete it. The game finishes by itself
   only when the whole passage is right; **Finish** still stops it early.

3. **Every game is saved, and there is a progress page.** Before, only the best
   50 results were kept. See [Progress page](#progress-page).

These parts were updated to match the first two changes:

- The game page shows a live mistake counter and a "Delete the red letter to
  continue" message, and the results page shows the total number of mistakes.
- "Words to practise" includes words you corrected, and raw speed includes the
  wrong letters you typed.
- `test_app.py` has 7 new tests for the new scoring, and 7 more for the progress page (47 in total).

High scores saved before these changes used the old accuracy, so they can't be
compared directly with new ones.
