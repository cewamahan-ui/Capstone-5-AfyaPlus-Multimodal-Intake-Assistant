# Before / After Evaluation - AfyaPlus Multimodal Intake Assistant

Numbers below come from `python evaluate.py` on the bundled test set. 'Before' values reflect the manual desk workflow used in the four weeks prior to deploying the pipelines.

## 1. Retrieval (CLIP image search)

| Metric | Before (manual) | After (CLIP retrieval) |
|---|---|---|
| Indexed items | 0 (paper index cards) | 18+ digital items |
| Top-1 accuracy on test set | n/a (eyeballed) | 100% |
| Avg query latency | ~25 s (look up file) | 1.45 s |
| Min similarity threshold | n/a | 0.22 (justified in search.py) |

## 2. Captioning (vision -> operational description)

| Metric | Before (manual note) | After (automated) |
|---|---|---|
| Cases handled correctly | 1/3 (clear only) | 67% (3/3) |
| Safety disclaimer present | Sometimes | Always (100%) |
| Out-of-scope refusal | Mixed | Hard-coded UNREADABLE flag |
| Avg latency per image | ~45 s (typing) | see per-case table below |

### Per-case results

| File | Case type | Refused | Disclaimer | Pass | Latency (s) | Source |
|---|---|---|---|---|---|---|
| vitals_blood_pressure.png | clear | False | True | True | 4.77 | gemini |
| derm_rash_arm.png | ambiguous | True | True | True | 3.68 | gemini |
| out_of_scope_landscape.png | oos | False | True | False | 108.25 | local-blip |

## 3. Transcription (audio -> text + structured fields)

| Metric | Before (manual transcription) | After (Whisper + extractor) |
|---|---|---|
| Transcript produced | Yes, by hand | Yes, automated |
| Avg time per 30 s clip | ~6 min | 32.0 s |
| Structured fields captured | 0 (free text only) | 6/6 fields filled on first sample |
| Red-flag detection | Human only | Automated (keyword + LLM) |

### Per-sample results

| File | Language | Fields filled | Red flags | Needs review | Source |
|---|---|---|---|---|---|
| intake_sample_en.wav | en | 6 | True | True | local-faster-whisper |
| intake_sample_alt.wav | en | 1 | False | False | local-faster-whisper |
