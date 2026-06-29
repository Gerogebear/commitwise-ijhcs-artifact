# Sanitization Notes

This folder contains processed, figure-level source data only.

- Study 1 held-out participant rows were relabeled as `H01-H04`.
- Study 2 participant rows were relabeled as `U01-U10`.
- Study 2 session rows were relabeled as `R01-R10`.
- The public repository does not retain a mapping from public labels back to study-internal identifiers.
- Raw smartwatch signals, raw keyboard streams, local commit traces, local evidence packets, and raw LLM input/output packets are excluded.
- Blank cells in the CSV files indicate fields that are not applicable for a given figure panel.
