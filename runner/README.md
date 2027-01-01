# Runner

Builds the question sets, asks every setup the same questions, grades the answers and counts where wrong answers were lost.

| Step | Script |
| --- | --- |
| Download the public files at fixed versions | `download.py` |
| Build the collection and the candidate questions | `build_core.py` |
| Leave out unsound questions, with the reason for each | `questions_left_out.json`, `check_questions.py`, `show_questions.py` |
| Run setups inside this program | `pipeline.py`, with the setups in `setups.py` |
| Run an installed setup over HTTP | `app_runner.py` |
| Grade without knowing which setup answered | `judge.py` |
| Tables, intervals and the count of lost answers | `report.py` |

Installed setups are measured with `app_runner.py`. `pipeline.py` covers what the app can't do: answers without any documents, answers with the right documents handed over, a second search, and other seeds. It also repeats the baseline, so that one program checks the other. A setup is only compared with a baseline from the same program.

`record.py` writes one line for each run while it happens: configuration and its hash, model digests, library versions, seed, question set, times and the state of the card. Set `REPEAT=1`, `REPEAT=2` to run a setup again with other seeds.

CRAG and Self-RAG are imitations with prompts. The originals use trained parts.

## Commands

Set `STUDY_WORK` to an empty folder and run from this one. Ollama must have `qwen3:14b` and `gemma4:12b-it-q4_K_M`. The questions are built as the main `README.md` shows. Every step goes on where it stopped.

| Step | Command |
| --- | --- |
| Starting stack and its two limits | `python pipeline.py main qwen3:14b base0 "base0+flow=closed" "base0+flow=oracle"` |
| Any other setup | the same, with names as in `../records/main/answers/`, such as `"base2+flow=crag"` |
| The rounds, by the rule, after the four setups of round 1 have answered | `HOURS=30 python climb.py main qwen3:14b gemma4:12b-it-q4_K_M` |
| Grades | `python judge.py main gemma4:12b-it-q4_K_M` |
| Tables | `python report.py main qwen3:14b gemma4:12b-it-q4_K_M` |
| The unseen half | `HALF=unseen` in front of the same commands |

`app_runner.py` needs an installed system with the same interface and is here to show how the app's systems were asked.

## Declining

A setup is right on a question without an answer in the collection when it declines. So that this can be counted, every setup, the baseline included, gets the same instruction with one fixed sentence: `Not in the sources.` In the app this is the setting `pipeline.augmentation.instructions`:

> Answer from the supplied sources. Cite sources as [1], [2]. If the sources do not contain the answer, reply exactly: Not in the sources.

Other wordings count as declining only in replies of up to 30 words. A sample of the counted and uncounted replies is read by a person.
