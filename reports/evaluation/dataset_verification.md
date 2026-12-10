# Evaluation dataset verification (T-P8-01)

Date: 2026-12-10

## Result

| Check | Result |
|---|---|
| `python eval/convert_benchmark.py` | 50 + 10 records written; 132 quotes checked, 0 failures |
| `python eval/validate_dataset.py` | `dataset: PASS; 50 questions; category counts exact` |
| Category counts | simple_factual 15, complex_conditional 10, cross_document 10, exclusions_limitations 5, unanswerable 5, irrelevant 5 |
| Dev split | 10 questions, no overlap with the 50 (by question text and by benchmark id) |
| Unit tests (`tests/unit`) | pass |
| Human-verified records | 2 (q015, q024), reviewer `ayesha-71131` |
| Records awaiting manual review | **none** |

## How verification was done

- **Page text.** Page text comes from the ingestion parser (`services.ingestion.parser.parse_pdf`), using OCR for the scanned Home, Motor and Personal Accident PDFs. This is the same text the RAG index sees. It is cached in `.cache/eval_pages/` (gitignored), keyed by the PDF's SHA-256 and the OCR render scale.
- **Quotes.** Every answerable record has verbatim `{doc, page, quote}` evidence. The converter and the validator both check that each quote appears on its cited page. Matching ignores whitespace and typographic quote marks and nothing else. Quotes from OCR pages keep the OCR spelling, for example `Rs.7oo`, `Rs.5o0`, `theff` and `ot`.
- **Abstention items.** The out-of-corpus questions (spacecraft, Bitcoin, surveyor) carry `absent_terms`. The validator confirms these terms appear nowhere in the corpus.
- **Answers (58 records).** Claude (AI) reviewed each answer against its quotes. These records have `human_verified: false`, and `verified_by` says "not human-verified".
- **Answers (q015, q024).** A person reviewed both records. They have `human_verified: true`, `human_reviewer: ayesha-71131` and `human_review_decision` set. The validator rejects any record that claims human verification without naming a reviewer.

## Human review (completed)

| ID | Question | Outcome |
|---|---|---|
| q015 | What must the insured do if they change to a more hazardous occupation? | ayesha-71131 confirmed the answer against Personal Accident page 2, Condition 6. The full clause is now in the indexed text (see below). Both quotes pass the page check. |
| q024 | What is the minimum delay period for claiming compensation under Delayed Departure? | ayesha-71131 ruled that the expected answer is **at least 8 hours**. The clause's "more than 8 hours" payment wording is kept as a note in the answer. |

### OCR fix for q015 (indexed text)

`services/ingestion/parser.py`: `OCR_RENDER_SCALE` was raised from 2.0 to 3.0. At 2.0, RapidOCR dropped lines on Personal Accident page 2, including the obligations in Condition 6. At 3.0 the clause ("the Insured shall give immediate notice to the Company and pay such extra premium ... under no obligation to do") is in the parser output, so the ingestion pipeline indexes it.

**Re-ingestion needed.** The live index must be re-ingested before it contains the corrected text.

The new scale changed OCR output on some other scanned pages. I re-extracted the affected quotes verbatim from the new text, and all 132 pass. One known gap remains: q014's qualifier "more than fourteen days after the accident" is still missing from OCR at 3.0. That answer's main rules (14-day notice, one-year claim limit) are in the parser text.

## Changes from the Markdown benchmark

- **Corrected answers:**
  - **Q031** (q031): now gives the benefit windows: one year from the accident (Domestic p.4) and twelve calendar months from the injury (PA p.1).
  - **Q037** (q037): removed "government action to suppress terrorism", which is not on Home page 4. Added the clause's definition of terrorism.
  - **Q039** (dev006): the exclusion reads "belonging to **and** under the control of".
  - **Q019, Q027, Q028, Q030, Q038, Q040:** added qualifications from the source and removed "draft/review" hedging.
- **Corrected pages:**
  - Q008: International p.2 → p.3.
  - Q009: International p.5 → p.6.
  - Q030: International p.18 → p.19.
- **Inconsistencies kept in the answers:**
  - Domestic baggage proof-of-ownership threshold: PKR 10,000 (p.8) vs PKR 2,000 (p.14), in Q019.
  - Stray word "need" after "85 years" (International p.1), in Q027.
- **OCR notes (the answer is still supported):**
  - Motor amounts are OCR'd as `Rs.7oo` and `Rs.5o0`; the rendered page reads Rs. 700 and Rs. 500.

## Assignment sample queries

All 10 sample queries are in the 50-question set. The category totals are unchanged. Benchmark items that were replaced moved to the dev split.

| Sample query | Record | Category | Change |
|---|---|---|---|
| Motor risks covered | q002 | simple_factual | new; replaces Q002 |
| Motor flooding | q017 | complex_conditional | new; replaces Q017 |
| Motor claim documents | q021 | complex_conditional | new; replaces Q021 |
| International medical emergencies | q022 | complex_conditional | Q022 reworded |
| Domestic vs international difference | q026 | cross_document | new; replaces Q026 |
| When a claim can be rejected | q034 | cross_document | new; replaces Q034 |
| Home major exclusions | q039 | exclusions_limitations | new; replaces Q039 |
| Home theft conditions | q040 | exclusions_limitations | Q040 reworded |
| Spacecraft | q043 | unanswerable | new; replaces Q043 |
| Bitcoin price | q046 | irrelevant | new; replaces Q046 |

Dev split (dev001–dev010): Q002, Q017, Q021, Q026, Q034, Q039 (corrected), Q043, Q046, one new unanswerable question (assigned surveyor) and one new irrelevant question (capital of Australia).
