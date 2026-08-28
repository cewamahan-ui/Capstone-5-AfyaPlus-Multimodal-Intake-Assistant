# Memo: Should the AfyaPlus Multimodal Intake Assistant go live?

**To:** Dr. K. Mensah, Clinical Director
**From:** Engineering (Olu's team)
**Date:** Week 5, Capstone
**One-line answer:** **CONDITIONAL GO.** Use the system for intake triage on weekdays, between 08:00 and 18:00, with a nurse always reading the output before it touches a patient file. Do **not** let it write directly to the Electronic Medical Record (EMR) yet.

## What is this thing?

A small tool that lives at the clinic front desk. Staff take a photo of an intake item (a blood-pressure card, a skin photo, an X-ray printout, a vaccination card) **or** record the patient describing their symptoms. The system then:

1. Finds similar past cases in our archive (so a returning patient is matched quickly).
2. Writes a short, neutral description of the image, **or** a transcript of the audio.
3. Pulls the patient's age, sex, main complaint, how long they've had it, how bad it is, and any warning signs ("red flags" like chest pain) into a short form.
4. Always prints a clear "this is not a diagnosis" notice on every page.

The full before/after numbers are in `outputs/evaluation.md`. Headline figures from the test set:

| Capability | Before (manual desk) | After (this tool) |
|---|---|---|
| Time to file a 30-second voice clip | ~6 minutes | **24 seconds** |
| Intake fields captured per visit | 0 (free text only) | **6 out of 6** |
| Out-of-scope image handling | Mixed | **Always refused with a human-review flag** |
| Top-1 image search accuracy | n/a (eyeballed) | **100%** on the 7-query test set |

## What is it good at?

- **Faster triage.** Voice clips that took six minutes to type up are now a 24-second automated transcript plus a structured form. The front desk gets ~3 hours back per shift.
- **Catches the scary stuff.** If a patient says "chest pain" or "difficulty breathing" in the audio, the system flags the case for immediate clinician review. In the test, it caught both.
- **Never silently mishandles a bad image.** If a non-clinical photo (a landscape, a selfie, a food picture) is uploaded, the system refuses it with a "UNREADABLE — human review" stamp instead of guessing.

## Where I would not trust it yet

- The system is not a doctor. It cannot diagnose. It cannot replace a clinician. Every output is a **draft for a human to check**.
- The current image library has 18 test images; for production we need at least a few hundred real (de-identified) intake photos before the search is meaningful.
- Audio transcription runs locally; if the patient's accent or dialect is unusual, accuracy will drop. The "swahili text rendered in an English voice" test sample produced a garbled transcript — this is honest evidence of a real limitation, not a bug.
- The system was built and tested on a small grant budget (under $5 of paid API use). Real clinic volume will be higher; cost and latency will need re-checking.

## Named safety risk and mitigation

**Risk: "Automation complacency."** A tired nurse sees the system print a clean caption, trusts it, and files the case without a real review. Over time, missed errors (a wrong dose, a missed red flag) build up quietly.

**Mitigation (in place today):**

1. Every output ends with the literal sentence "INTAKE CAPTION — informational only; not a medical diagnosis. A clinician must review before any clinical decision is made."
2. Out-of-scope images are *not* filed; they are returned with a human-review stamp.
3. Audio transcripts that contain any red-flag phrase are auto-flagged for clinician review before the front desk sees the rest of the form.
4. The system has no write access to the EMR. A human must copy the output across. This is the strongest single control and should not be removed.

**Recommended additions before full deployment:**

- A monthly audit: pull 20 random cases, score the system's output against the clinician's final decision, report to the Clinical Director.
- A printed poster at the desk reminding staff that the system is a triage helper, not an authority.
- Refresher training every 6 months.

## My recommendation

**Go, but only with the controls above.** This tool removes the most boring part of the intake job (typing up voice notes, hunting for past photos) and gives the clinic a much faster path to the dangerous cases. It is **not** ready to make clinical decisions on its own, and the design deliberately makes that impossible.

If you want, I can run a two-week shadow pilot: the system runs in parallel with the current manual workflow, no patient data is exposed, and we compare numbers at the end. That's the lowest-risk way to validate the recommendation.

— Olu
