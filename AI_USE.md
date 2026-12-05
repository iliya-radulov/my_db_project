# AI use in the alloy-lab project (log, started 4 Dec 2026)

This file records which AI models and tools were used, for what, and how their output was checked. It is written after the fact from the project records; not every session was logged. It is a statement of practice, not a claim of completeness.

## Principles
1. The author decides what to build, writes the success criteria before looking at a result, runs the computations on his own machines and approves and merges every change.
2. A model's output counts only after it is checked against something that is not a model's opinion: a script, a hash, a committed output, a ledger entry, a primary source.
3. Where a result depends on a model's judgement and not on a script, the text says so.
4. Second opinion: when the author is unsure, the same question is put to a second model, on a second machine if needed, until the answers agree or the disagreement is understood. A model's answer that cannot be confirmed this way, or by a check under principle 2, is not used.
5. A negative result is a result. When a pipeline does not work as expected and every check was done correctly, the honest negative outcome is recorded, not rescued.

## Roles and models (state of 4 Dec 2026)
| Role | Models and tools | How it was checked |
|---|---|---|
| Discussion and planning | Claude, Gemini, Grok, DeepSeek; Perplexity mainly at the very beginning (Stage 1, possibly Stage 2; not recorded) | Decisions are recorded as decisions (D-numbers, freeze records); advice alone is never an input to a result |
| Drafting code and text | Mainly Claude and Claude Code; DeepSeek in the early stages; Gemini (AI Studio) for the first prototype of the 3D viewer (planned as an illustration for a paper; it grew into a complex solution that needed an API key, and was rebuilt with Claude Code) | Tests, diff review, run records |
| Running computations | Scripts on the author's own machines (code written mainly with Claude and Claude Code); desktop is the environment of record | Hashes, committed outputs, replicate on a second machine |
| Review of code and text | Pull requests reviewed with Claude (diff read through the GitHub API); tests run and PR merged by the author | Test counts with the environment named; deliberate breakages for new tools |
| Grading of benchmark answers (Stage 3 advisor) | The 39 answerable questions graded by hand by the author; Grok used for a quick first evaluation; later runs not graded by hand; the grader behind the stored counts is not recorded, so those counts are not used | Only computed retrieval metrics are quoted |
| Second advisor (separate course project, not part of the story) | Answering model: Claude Haiku; three local open-weight models were compared with it on 5 Dec 2026. Automatic evaluation (RAGAS): Gemini 3.5 Flash Lite, a different model family from all four generators (Haiku first judged its own answers). The 14 benchmark questions were also used to tune retrieval, so scores are read as relative, not held-out. 14 answers graded by hand by the author, blind to the automatic scores | Single runs; state of 5 Dec 2026; the real database advisor is planned for January |
| Document search and sorting | Gemini, since December 2026: sorting about 600 project documents (many are day logs that differ little) and answering "where is this information" | The author opens the document it points to and confirms the information is there |
| Literature search | Mainly Google (Gemini); Perplexity early in the project | Primary sources read by the author or supplied to Claude as full text (for example the three Fe-Nd papers of 3 Dec) |

## Entries known from the records
| Date | Tool or model | Role | What it produced | How it was checked |
|---|---|---|---|---|
| 4 to 14 Jul 2026 | DeepSeek; Claude | Stage 1 sprint: database, interface, parsers (DeepSeek); lookup design, deduplication, review (Claude) | Stage 1 code | Daily use; the mixing-enthalpy table audited against Takeuchi and Inoue (2005) on 3 Oct, 16 of 117 entries found wrong |
| Oct to Nov 2026 | AI assistant (discussion) | Two explanations for the six Nd-Fe-B merge failures | Two plausible mechanisms | Refuted by direct diagnostic scripts; led to Standing Rule 10 (do not publish an untested mechanism) |
| 2 to 3 Dec 2026 | Claude Code | Steps C4 to C′: display, migration 014, inventories, hull audit, classification, funnel card | Draft pull requests (up to #102) | Diff read by the author's reviewer, tests run on the desktop, Mac replicate, run records in the project |
| 3 Dec 2026 | Claude | Read three Fe-Nd papers supplied by the author; wrote the status note | `FeNd_Compound_Status_Check_20261203.md` | Quotes and numbers against the PDFs; limits stated (Chen 2016 is both a source and an ensemble lineage) |
| 3 Dec 2026 | Claude, read-only Claude Code session | Inventory of the CALPHAD 3D Explorer | `Explorer_Inventory_20261203.md` | Repo files read; nothing run in the app; wording on screen still to be checked |

## How results were checked, and what the checks found
This section is not about blame. It lists cases where a check (a second model, a script, the repository itself) changed or confirmed what an assistant had said, because that is how the process is meant to work.
- **Two plausible explanations for the Nd-Fe-B failures** (autumn 2026): both sounded reasonable; direct diagnostic scripts refuted both before anything was published.
- **Explorer description** (3 Dec 2026): a chat assistant described the Explorer's data as qualified by the funnel gates. The author's check of the repository showed the Explorer is not connected to the funnel; the text was corrected.
- **Wording from memory** (3 Dec 2026): an amber-slab sentence was quoted from memory and is not in the source. The claim was withdrawn; the wording is to be read on screen.
- **Which machine** (3 Dec 2026): a read-only Claude Code session answered a question about "this machine" from its own cloud container, not the author's computers. The author noticed; the question was rerun properly.
- **Judge from the same model family** (1 to 2 Dec 2026): the second advisor's answers were first scored by the model that wrote them; a different model family was added as judge.
- **A negative result kept** (Nov to Dec 2026): several pipeline checks ended negative (for example the failed calibration, the La-Fe-Si refit, the Ni-Mn-Sn pilot). After the checks and a second opinion, the negative outcome was recorded as the result.

## What is not logged
Sessions before 2 Dec 2026 are only partly recorded; the model versions used are not listed for the early stages. Entries above are reconstructed from decision records, run records and pull-request histories.
