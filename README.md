# RAG stage by stage

Scripts, settings and records of the study "RAG Stage by Stage: Does Counting Lost Answers Show What to Fix?" by Adrian Mircea Teodorescu ([ORCID 0009-0003-1585-0534](https://orcid.org/0009-0003-1585-0534)). The paper is `paper/latex/main.pdf`, published as a preprint at [doi.org/10.5281/zenodo.25875662](https://doi.org/10.5281/zenodo.25875662).

| Folder | Content |
| --- | --- |
| `paper/latex/` | The paper, its source, and the scripts that make its figures and tables |
| `runner/` | Builds the questions, asks every setup, grades, counts where answers were lost |
| `runner/METHOD.md` | The rules fixed before the first measurement, and every later change with its date and reason |
| `runner/ROUNDS.md` | All rounds with their numbers, including the methods that gained nothing |
| `runner/questions_left_out.json` | Every question that was left out, with the reason |
| `setups/` | The settings of the seven installed systems that were measured |
| `records/` | Every answer, the judge's verdicts, and one line for each run: configuration, model digests, versions, times, state of the card. `author_grades.json` holds the author's blind grades of 100 answers |

## Check the numbers without a graphics card

Needs Python 3.12. `runner/requirements.txt` has the versions that were used; the first command downloads 415 MB.

```bash
pip install -r runner/requirements.txt
export STUDY_WORK=$PWD/work
python runner/download.py $STUDY_WORK/downloads
python -I runner/build_core.py $STUDY_WORK/downloads $STUDY_WORK/main
python runner/check_questions.py main prepare
python runner/check_questions.py main split
cp -r records/main/. $STUDY_WORK/main/ && find $STUDY_WORK/main -name '*.gz' -exec gunzip -f {} +
cd runner
HALF=unseen BASELINE=b0-baseline-v3 python report.py main app gemma4:12b-it-q4_K_M
BASELINE=b0-baseline-v3 python report.py main app gemma4:12b-it-q4_K_M
python report.py main qwen3:14b gemma4:12b-it-q4_K_M
```

The questions are rebuilt exactly: `questions.jsonl` must have the sha256 `6cf721d4235efe57e5cee9bd515125adbdd8ad9c4f79220f700c3113b827370e` and `docs.jsonl` `29dc9e2e8dd44e15211695d9dd07fa98831d6edb26935c1d120947854dbc188f`. The second to last command covers the first five setups and the later ones together, so its corrected p values can differ from the paper, which corrects within each round. `paper/latex/make_data.py` computes the paper's own comparisons.

## Run it again

`runner/README.md` names the script and the command for each step. The measurements used one RTX 3090 with 24 GB and Ollama, and took about 48 hours.

## Data

No data set is stored here. The scripts download fixed versions: Natural Questions (CC BY-SA 3.0), FRAMES (Apache 2.0) and the copy of its articles (CC BY-SA 3.0 and GFDL).

## Licence

Apache 2.0 for the code, the settings and the records (`LICENSE`). It does not cover the text and figures of the paper, whose licence is named on its Zenodo page, nor the data sets, which keep their own licences.

## Cite

Teodorescu, A. M. (2027). *RAG Stage by Stage: Does Counting Lost Answers Show What to Fix?* Zenodo. https://doi.org/10.5281/zenodo.25875662

## Interests

The author develops the app that generated the installed systems. The app and the generated systems are not part of this repository, because the systems contain its code. `runner/pipeline.py` and everything else the script needs are here in full.
