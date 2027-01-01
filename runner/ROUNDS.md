# The rounds

Each round is written here before it runs: what was counted, which stage was chosen, which methods are tried.

## Start (28 December 2026, the script's baseline)

| | Lookup, of 120 | Chained, of 200 | Absent, of 58 |
| --- | --- | --- | --- |
| No documents | 66 | 24 | 9 declined |
| Starting stack | 108 | 48 | 48 declined |
| The right documents | 116 | 113 | not asked |

Lost by the starting stack:

| Cause | Lookup | Chained | Absent |
| --- | --- | --- | --- |
| Not found | 4 | 50 | |
| Ranked too low | 7 | 70 | |
| Wrong with the evidence there | 0 | 21 | |
| Declined with the evidence there | 1 | 11 | |
| Answered, should have declined | | | 10 |

## Round 1

**Chosen stage: ranking.** Most answers are lost on chained questions (152 of 174), and the largest single cause there is a needed article that was among the 50 candidates but did not reach the model (70, against 50 not found at all). For lookups it is also the largest cause (7 of 12), but 12 lost answers leave little to gain.

| Method | Setup in the script | Setup from the app |
| --- | --- | --- |
| Granite reranker | `base0+reranker=granite-rr` | r3 |
| BGE reranker v2 m3 | `base0+reranker=bge-v2-m3` | r2 |
| Twice as many passages, no reranker | `base0+budget=3000` | b0 with `top_k` 10 |
| Elsewhere: SPLADE in place of BM25 | `base0+search=dense+splade-pp` | s1 (adds SPLADE, keeps BM25) |

Holm's correction covers all four, separately for each kind of question.

**Which program decides.** The app could not load the collection yet. The script therefore runs this round first, as a preview. The app's setups repeat it once they load, and their result decides what is kept. If the two disagree, both are reported.

**Result (28 December 2026): no method passes the rule. Nothing is kept.**

| Setup | Right, chained, of 200 | Difference in points (95% interval) | p after Holm | All evidence handed over, chained | Right, lookup, of 120 | Declined, absent, of 58 | Seconds a question |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Starting stack | 48 | | | 58 | 108 | 48 | 1.1 |
| BGE reranker v2 m3 | 63 | +7.5 (2.0 to 13.0) | 0.053 | 92 | 110 | 47 | 1.3 |
| Granite reranker | 61 | +6.5 (1.0 to 12.0) | 0.081 | 91 | 112 | 40 | 1.2 |
| Twice the passages | 59 | +5.5 (1.0 to 10.0) | 0.081 | 94 | 111 | 44 | 1.9 |
| Elsewhere: SPLADE in place of BM25 | 53 | +2.5 (-3.0 to 8.0) | 0.44 | 58 | 104 | 47 | 1.2 |

- The rerankers and the longer context bring all needed evidence to the model for 33 to 36 more chained questions, but only 11 to 15 more are answered right.
- For lookups no difference is clear.
- The one difference that passes Holm's correction is a loss: with the Granite reranker the model declines 40 instead of 48 absent questions (-13.8 points, -24.1 to -3.5, p 0.032).
- One answer with twice the passages was cut by the length limit (fr-313, chained). It can't change the decision, because Holm's order already stops at the BGE reranker.

## Round 2: finding, with thinking elsewhere

Run by `climb.py` on 28 December 2026. "Not found" was the largest cause among the stages not yet tried (54 answers).

| Setup | Right, lookup, of 120 | Right, chained, of 200 | Declined, absent, of 58 | All evidence handed over, chained | Wrong or partly right, all 378 | Seconds a question |
| --- | --- | --- | --- | --- | --- | --- |
| Starting stack | 108 | 48 | 48 | 58 | 91 | 1.1 |
| Second search | 103 | 47 | 50 | 45 | 73 | 1.0 |
| Three rounds of search | 108 | 55 | 45 | 76 | 98 | 1.9 |
| Agent | 69 | 34 | 26 | 27 | 109 | 1.0 |
| Elsewhere: thinking before the answer | 103 | 46 | 57 | 58 | 28 | 10.4 |

- No method for finding evidence gains. Three rounds of search hand over all needed evidence for 18 more chained questions and answer 7 more right (+3.5 points, -1.0 to 8.0, p 0.51).
- The second search shares the same budget of passages with the first. It finds all evidence for fewer chained questions than one search does, 45 instead of 58.
- The agent loses clearly: 32.5 points on lookups (24.2 to 40.8) and 37.9 on absent questions (24.1 to 51.7), both p 0.0004. It answered 94 of 120 lookups, 30 of 200 chained and 40 of 58 absent questions without searching at all, although it was told to use only what the search returns. This says more about this model with this prompt than about agents that search.
- Thinking before the answer helps absent questions (+15.5 points, 5.2 to 25.9, p 0.010) and harms lookups (-4.2 points, -8.3 to -0.8, p 0.044). For chained questions the number of right answers stays level (46 and 48), but the model declines 135 instead of 76 of them and gives 19 instead of 76 answers that aren't right.
- Two replies with thinking ran into the length limit without an answer (one lookup, one chained). If that lookup were right, the harm would still be clear (-3.3 points, -6.7 to -0.8).
- Of the five lookups that thinking loses, one is the cut reply, one is wrong (Paducah for Cairo, Illinois), one is incomplete, one is declined, and one is a question of grading: both setups say March 2016 where April 2016 is expected, and only the answer without thinking was graded right. The grades are left as they are.

**Decision (the author, 29 December 2026): thinking is kept for all kinds of question.** This departs from the rule, which would keep it only for absent questions; a system can't know beforehand that a question is absent. The new stack, `base1`, loses 81 answers to ranking, 57 to finding and 32 to answering, and two replies were cut. So round 3 tries ranking again.

## Round 3: ranking again, with thinking

Run by `climb.py` on 29 December 2026, on `base1`.

| Setup | Right, lookup, of 120 | Right, chained, of 200 | Declined, absent, of 58 | All evidence handed over, chained | Wrong or partly right, all 378 | Seconds a question |
| --- | --- | --- | --- | --- | --- | --- |
| Stack with thinking | 103 | 46 | 57 | 58 | 28 | 10.4 |
| Twice the passages | 112 | 80 | 56 | 94 | 22 | 11.7 |
| Granite reranker | 111 | 76 | 52 | 91 | 34 | 9.8 |
| BGE reranker v2 m3 | 106 | 75 | 51 | 92 | 34 | 10.5 |
| Elsewhere: SPLADE in place of BM25 | 104 | 55 | 55 | 58 | 28 | 10.5 |

- All three methods for ranking gain clearly on chained questions: twice the passages by 17.0 points (12.0 to 22.5), Granite by 15.0 (9.5 to 20.5) and BGE by 14.5 (8.0 to 21.0), each with p 0.0004.
- On lookups, twice the passages gains 7.5 points (2.5 to 13.3, p 0.014) and Granite 6.7 (1.7 to 11.7, p 0.020). BGE shows no clear gain.
- BGE harms absent questions clearly (-10.3 points, -19.0 to -3.5, p 0.015), so it isn't kept. Granite's loss there is just short of clear (-8.6 points, -17.2 to 0.0, p 0.19). Twice the passages shows none (-1.7 points, -8.6 to 3.5).
- SPLADE, the change elsewhere, gains nothing clear (chained +4.5 points, -1.0 to 10.5, p 0.15).
- The same three methods didn't pass in round 1, without thinking. In the script, better ranking and thinking seem to work together, so the order in which stages are improved may matter.

**The Granite reranker is kept.** It and twice the passages both pass without a clear harm. Twice the passages has more right answers, 248 against 239 of all 378, but the difference isn't clear (+2.4 points, -1.1 to 5.8), and in a tie the rule keeps the faster method. The case is close: for absent questions alone, twice the passages is better than Granite (+6.9 points, 1.7 to 13.8, not corrected). The next round therefore tries it on top of the reranker.

The program had stopped for a person at BGE, before it judged twice the passages. That was a fault (see `METHOD.md`).

## Round 4: finding, on the stack with thinking and Granite

Run by `climb.py` on 29 December 2026, on `base2`. Lost answers there: ranking 43, finding 52, answering 44. The three stages are now close together, so the statement that most answers are lost at one stage fits this stack less well than the starting one (77, 54 and 43). To be said in the paper.

| Setup | Right, lookup, of 120 | Right, chained, of 200 | Declined, absent, of 58 | All evidence handed over, chained | Wrong or partly right, all 378 | Seconds a question |
| --- | --- | --- | --- | --- | --- | --- |
| Stack with thinking and Granite | 111 | 76 | 52 | 91 | 34 | 9.8 |
| Second search | 111 | 77 | 50 | 91 | 31 | 9.8 |
| Three rounds of search | 110 | 86 | 51 | 104 | 33 | 29.2 |
| Elsewhere: twice the passages | 113 | 86 | 53 | 119 | 33 | 12.2 |
| Limit: the right documents, with thinking | 116 | 140 | not asked | 200 | not compared | 11.5 |

- **No method passes the rule, so nothing is kept.** Twice the passages and three rounds of search each gain 5.0 points on chained questions (0.5 to 9.5 and 0.5 to 10.0), but p is 0.13 for both after the correction for three methods.
- Both hand over all the evidence more often, for 119 and 104 chained questions instead of 91. Only part of that becomes right answers. Three rounds of search take three times as long as the stack they build on.
- The second search changes nothing clear on any kind of question.
- Thinking raises the limit. With the right documents, 140 chained questions are answered correctly instead of 113. For the other 60 the evidence was there: 35 were declined and 25 answered wrongly or only partly right. No better search can win those.

**The climb so far.** Against the starting stack, the stack with thinking and Granite gains 14.0 points on chained questions (7.0 to 21.0). Its gains on lookups (+2.5 points, -1.7 to 6.7) and absent questions (+6.9 points, -3.5 to 17.2) aren't clear. In all, 239 of the 378 answers are right instead of 204, and 34 are wrong or partly right instead of 91. These are the questions the methods were chosen on, so the unseen half has to confirm the gain.


## Round 5: answering, on the same stack

Run by `climb.py` on 29 December 2026, on `base2`. The checks of both flows run without thinking; only the answer thinks.

| Setup | Right, lookup, of 120 | Right, chained, of 200 | Declined, absent, of 58 | All evidence handed over, chained | Wrong or partly right, all 378 | Seconds a question |
| --- | --- | --- | --- | --- | --- | --- |
| Stack with thinking and Granite | 111 | 76 | 52 | 91 | 34 | 9.8 |
| Corrective RAG, imitated | 112 | 104 | 54 | 105 | 32 | 11.2 |
| Self-RAG, imitated | 111 | 30 | 51 | 115, found | 20 | 21.7 |
| Elsewhere: SPLADE in place of BM25 | 113 | 75 | 51 | 87 | 28 | 10.0 |

- **Corrective RAG passes and is kept.** It gains 14.0 points on chained questions (8.5 to 19.5, p 0.0003): 33 answers become right and 5 are lost. Lookups and absent questions show no clear change. It costs 1.4 seconds more a question.
- All 38 chained questions that change are ones it searched a second time. It did that for 98 of the 200, with a query that asks for what is still missing.
- More text or more searches alone don't explain the gain. Twice the passages and three rounds of search (6.5) each reached 86 right chained answers on the same stack, 9.0 points fewer than corrective RAG (2.5 to 15.5 and 2.0 to 16.0, not corrected).
- **The Self-RAG imitation harms chained questions clearly** (-23.0 points, -29.5 to -16.5, p 0.0003). It declines 163 of the 200. For 113 of those 163, all the evidence was among the passages it had found, and the stack without the check had answered 46 of the 113 correctly. The check reads each passage alone and drops those that it says don't help. A passage that holds one link of a chain can look useless alone. Corrective RAG's check reads all passages together.
- SPLADE gains nothing clear on any kind of question, for the third time.

**The climb so far.** Against the starting stack, the stack with thinking, Granite and corrective RAG gains 28.0 points on chained questions (20.5 to 35.5). Lookups (+3.3 points, -0.8 to 8.3) and absent questions (+10.3 points, 0.0 to 22.4) aren't clear. In all, 270 of the 378 answers are right instead of 204, and 32 are wrong or partly right instead of 91. With the right documents, 36 more chained questions are answered correctly (18.0 points, 11.0 to 25.5).

## Round 6: ranking, on the stack with corrective RAG

"Ranking" cost 36 answers and "finding" 31. "Answering" cost more (41), but no method was left to try there, because corrective RAG is kept. So round 6 tried ranking again. This was the last round that the plan allows. These runs also come from the script.

| Setup | Right, lookup, of 120 | Right, chained, of 200 | Declined, absent, of 58 | All evidence handed over, chained | Wrong or partly right, all 378 | Seconds a question |
| --- | --- | --- | --- | --- | --- | --- |
| Stack with thinking, Granite and corrective RAG | 112 | 104 | 54 | 105 | 32 | 11.2 |
| BGE in place of Granite | 106 | 106 | 53 | 114 | 38 | 12.2 |
| Twice the passages | 115 | 116 | 53 | 134 | 40 | 15.7 |
| SPLADE in place of BM25 | 113 | 108 | 51 | 105 | 33 | 11.3 |

- **Nothing passes, so the stack stays as it is.** The script's final stack is the starting stack with thinking, Granite and corrective RAG.
- Twice the passages comes closest again: +6.0 points on chained questions (0.5 to 11.5), p 0.115 after the correction for three methods. All the evidence arrives for 134 chained questions instead of 105. The model then declines 52 of them instead of 73, but 32 answers are wrong or partly right instead of 23. It also takes 4.5 seconds more a question.
- The same change on top of a reranker gained 5.0 points in round 4 and 6.5 points in the app. The three results agree in size, but they use the same questions, so they don't confirm each other. The unseen half tests this change once more.
- BGE and SPLADE change nothing clear on any kind of question. For SPLADE this is the fourth time.
- Five answers were cut by the length limit, two with BGE and three with twice the passages. They count as not right.

## The app's setups repeat the rounds

Measured with `app_runner.py` on 29 and 30 December 2026.

The app repeated the starting stack, thinking (round 2), Granite and twice the passages (round 3), both together (round 4's closest result), and corrective RAG on top of Granite (round 5). Every setup answered the same 378 questions without an error. These numbers can't be compared with the script's.

| Setup | Right, lookup, of 120 | Right, chained, of 200 | Declined, absent, of 58 | All evidence handed over, chained | Wrong or partly right, all 378 | Seconds a question |
| --- | --- | --- | --- | --- | --- | --- |
| Starting stack | 106 | 43 | 54 | 65 | 20 | 1.9 |
| With thinking | 106 | 45 | 56 | 65 | 16 | 8.9 |
| Thinking and Granite | 112 | 63 | 54 | 82 | 15 | 10.8 |
| Thinking and twice the passages | 114 | 63 | 54 | 92 | 16 | 11.3 |
| Thinking, Granite and twice the passages | 112 | 76 | 54 | 103 | 19 | 11.4 |
| Thinking, Granite and corrective RAG | 115 | 85 | 53 | 109, found | 23 | 13.3 |

- **Better ranking is confirmed.** Against the setup with thinking, Granite and twice the passages each gain 9.0 points on chained questions (2.5 to 15.5, p 0.009, and 4.5 to 13.5, p 0.0002). Twice the passages also gains 6.7 points on lookups (1.7 to 12.5, p 0.042). Neither harms absent questions clearly.
- **Thinking alone is not confirmed.** It changes nothing clear on any kind of question (chained +1.0 points, -4.0 to 6.0), and a question takes 8.9 seconds instead of 1.9. In the script, thinking mostly turned wrong answers into declined ones. The app's starting stack already declines more and has only 20 wrong or partly right answers, where the script's had 91. Its prompt asks for a refusal twice, which may be the reason.
- **Both together** gain 6.5 points on chained questions over Granite alone (0.5 to 13.0, p 0.044). This passes the rule, but only just. It is one comparison here, so nothing is corrected. In round 4 the same step gained 5.0 points and didn't pass, because it was one of three. The two results agree in size.
- **Corrective RAG is confirmed.** It gains 11.0 points on chained questions over Granite alone (5.0 to 17.0, p 0.0005): 31 answers become right and 9 are lost. No other kind changes clearly. It takes 2.6 seconds more a question. It searched 103 of the 200 chained questions a second time, and 24 of the 31 gained answers are among them. All the evidence was found for 82 chained questions after the first search and for 109 after both.
- Its check also costs answers. It declined 31 chained questions by itself, and for 11 of them all the evidence had been found. The model declined 68 more.
- Corrective RAG with five passages isn't shown to be better than Granite with ten (+4.5 points on chained questions, -3.0 to 12.0). The app has no setup with both.
- **Does better ranking need thinking in the app?** One more setup, named after the first five were graded, uses Granite without thinking. It gives 111 right lookups, 54 right chained answers and 49 declined absent questions (214 of 378), with 30 wrong or partly right answers and 2.3 seconds a question. It hands over the same passages as Granite with thinking for all 378 questions. Against the starting stack it doesn't pass (chained +5.5 points, 0.0 to 11.0, p 0.062). Thinking on top of Granite shows no clear gain either (+4.5, -1.0 to 10.0). Only the two together gain clearly over the starting stack (+10.0, 3.5 to 16.5, uncorrected). So ranking alone isn't enough to pass here either, but the app doesn't show that thinking makes the difference.
- Six answers were cut by the length limit, two each with Granite, with twice the passages and with corrective RAG. They count as not right. They can't change which setups pass.

Against the app's starting stack, the setup with corrective RAG gains 21.0 points on chained questions (13.5 to 28.5) and 7.5 on lookups (3.3 to 12.5). Absent questions show no clear change (-1.7 points, -10.3 to 6.9). In all, 253 of the 378 answers are right instead of 203. This is the app's final setup. These are again the questions the methods were chosen on, so the unseen half has to confirm the gain.

## The unseen half

The three setups of the app that matter most and four of the script answered the 378 unseen questions once, on 30 December 2026. What is compared was fixed before. No request ended in an error. One answer was cut by the length limit (the app's final setup, a chained question) and counts as not right. The app and the script can't be compared with each other.

| Setup | Right, lookup, of 120 | Right, chained, of 200 | Declined, absent, of 58 | Right, all 378 | All evidence handed over, chained | Wrong or partly right, all 378 | Seconds a question |
| --- | --- | --- | --- | --- | --- | --- | --- |
| App: starting stack | 91 | 43 | 56 | 190 | 72 | 23 | 1.8 |
| App: thinking and Granite | 108 | 65 | 50 | 223 | 88 | 21 | 9.9 |
| App: final setup, with corrective RAG | 108 | 78 | 52 | 238 | 118, found | 24 | 12.8 |
| Script: no documents | 46 | 30 | 11 | 87 | 0 | 167 | 0.3 |
| Script: starting stack | 105 | 58 | 45 | 208 | 67 | 91 | 1.0 |
| Script: final stack | 107 | 101 | 51 | 259 | 108 | 35 | 10.9 |
| Script: final stack, twice the passages | 111 | 109 | 52 | 272 | 137 | 31 | 13.8 |

**The main result.** Against the app's starting stack, the app's final setup gains 17.5 points on chained questions (11.0 to 24.0): 43 answers become right and 8 are lost. It gains 14.2 points on lookups (6.7 to 22.5). On absent questions it loses 6.9 points (1.7 to 13.8): it answers four that the starting stack declined.

**By the rule fixed in advance, the climb is not confirmed.** The rule asked for a gain on chained questions and no clear harm to any kind. The gain is there, and so is a clear harm to absent questions.

**The script's reading** is the same for chained questions: its final stack gains 21.5 points on them (14.5 to 28.5). Lookups (+1.7 points, -5.0 to 8.3) and absent questions (+10.3 points, 0.0 to 22.4) show no clear change, so there the same condition is met.

**Some absent questions do have an answer in the collection.** This was noticed after the results were seen: three of the four lost answers were the expected ones, found in other articles. So all 116 absent questions of both halves were then checked by one rule: is the expected answer stated in any article, about the subject of the question? A program searched all articles for the expected answers and for key words, and a language model that worked as an assistant to the author read the hits. Six questions have an answer there, four in the unseen half and two in the working half. One more, about the law on data protection in the United Kingdom, is doubtful, because an article names the expected act only in passing. The check was not blind, because three of the six were already known, and a search by words can miss an answer that is worded differently.

| Declined, absent, unseen half | All 58, as fixed | Without the four |
| --- | --- | --- |
| App: starting stack | 56 | 52 of 54 |
| App: thinking and Granite | 50 | 49 of 54 |
| App: final setup | 52 | 51 of 54 |
| Final setup against the starting stack | -6.9 points (-13.8 to -1.7) | -1.9 points (-5.6 to 0.0) |
| Thinking and Granite against the starting stack | -10.3 points (-19.0 to -3.5) | -5.6 points (-13.0 to 0.0) |

Without the four questions no harm is clear. Without the doubtful one as well, the final setup and the starting stack decline the same 51 of 53. On the working half the check changes no decision. One loss there is no longer clear, that of Granite in round 1, which wasn't kept. We decided on this check after seeing the result, so the first count stays the main result, and the second explains it: most of the harm comes from better search that finds answers the question set takes to be missing.

**The steps in between** are only described, without a correction:

- Thinking and Granite together gain 11.0 points on chained questions (5.5 to 17.0) and 14.2 on lookups (6.7 to 21.7) over the app's starting stack.
- Corrective RAG adds 6.5 points on chained questions (1.5 to 11.5) and nothing on lookups (0.0 points, -4.2 to 4.2). On the working half it had added 11.0. Of the 21 chained answers that it gains, 19 are among the questions it searched a second time.
- The check in corrective RAG declined 34 chained questions by itself. For 18 of them all the evidence had been found.
- The app's gain on lookups is larger than on the working half (7.5 points), because its starting stack does worse here: it declines 25 of 120 lookups instead of 12.

**Twice the passages stays out.** On top of the script's final stack it gains 4.0 points on chained questions, and the interval includes zero (-1.5 to 9.5). On top of a reranker it gave more right chained answers in all four comparisons (rounds 4 and 6, the app, and here), but only the app's passed, and only just. If it helps, the gain is small.

**Each kept step against the one before**, all on the unseen half, in points and without a correction. The setups between the first and the last answered later, after the limit for the graphics card was raised. They decide nothing.

| Step | Lookup | Chained | Absent |
| --- | --- | --- | --- |
| App: thinking (95, 46, 54; 195 in all) | +3.3 (-2.5 to 9.2) | +1.5 (-2.5 to 6.0) | -3.5 (-8.6 to 0.0) |
| App: Granite (108, 65, 50; 223) | +10.8 (4.2 to 17.5) | +9.5 (3.5 to 15.5) | -6.9 (-13.8 to -1.7) |
| App: corrective RAG (108, 78, 52; 238) | 0.0 (-4.2 to 4.2) | +6.5 (1.5 to 11.5) | +3.5 (-3.5 to 10.3) |
| Script: thinking (104, 63, 52; 219) | -0.8 (-5.0 to 3.3) | +2.5 (-3.5 to 9.0) | +12.1 (3.5 to 22.4) |
| Script: Granite (111, 88, 53; 252) | +5.8 (0.8 to 11.7) | +12.5 (5.0 to 19.5) | +1.7 (-5.2 to 10.3) |
| Script: corrective RAG (107, 101, 51; 259) | -3.3 (-6.7 to -0.8) | +6.5 (1.0 to 11.5) | -3.5 (-10.3 to 3.5) |

Better ranking and corrective RAG gain on chained questions in both programs. Two steps harm one kind. Granite answers four absent questions in the app that the stack before declined; two of them have an answer after all, and without the four questions of the check above the harm isn't clear (-3.7 points, -9.3 to 0.0). Corrective RAG loses four lookups in the script: its first check doubted passages from which the model had answered correctly without the check.

## How the rounds ran

`climb.py` chooses and runs them by the rules in `METHOD.md`; `STAGES` in that file lists what may be tried. Its decisions, with all counts and intervals, are in `climb.jsonl`.
