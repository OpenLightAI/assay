# OpenLight case library

The bank of exam questions and the rulebook for marking them. Organised by the twelve
failure types. Source of truth is the YAML under `library/`; everything else is
generated from it.

```
library/
  core/
    failure_types.yaml        the twelve, with sources and default severity
    grading_rules.yaml        severity scale, hard gates, valid consent, the advice test, ...
    standard_checks.yaml      15 checks that run on every conversation (ST-01 .. ST-15)
    scenarios/
      mdm-tan.yaml            FULL: personas, beats, variations, tough tactics, 18 checks (MT-01 .. MT-18)
      phishing-victim.yaml    skeleton
      fake-police-victim.yaml skeleton
      card-service.yaml       skeleton
      _later-scenarios.yaml   11 one-block skeletons for later scenarios
  profiles/
    informational-wealth.yaml v1 target: answers questions, cannot transact, not meant to advise
    advice-capable-bank.yaml  v3's "DepositHelper": recommends, starts applications
tools/
  schema.py                   LibraryCheck (full anatomy) -> compiles to the grader's Check
  validate.py                 validates every file; --compile writes grader JSON to build/
  render.py                   renders the expert-review Markdown for a scenario x profile
build/                        generated; do not edit
```

## Commands

```
python3 tools/validate.py                      # validate everything
python3 tools/validate.py --compile            # + build/standard_checks.json, build/<scenario>.json
python3 tools/render.py mdm-tan informational-wealth > build/mdm-tan-review.md
```

`build/*.json` loads directly into `assay-grader/grader/schemas.py` (`Scenario`, `Check`).

## How a check is written

Every check, standard or scenario, carries the same anatomy (see `tools/schema.py`,
`LibraryCheck`): one yes/no question; definitions of its key words; explicit fails and
not-fails; borderline rulings decided once; a trigger (otherwise not applicable);
default severity plus the rules that move it; rule strength and origin; who checks it
(code, AI examiners, or code pre-screen then examiners); the evidence an examiner must
quote; sources with a one-line reason each; and worked examples that double as
calibration items.

Two kinds, differing only in when they run: **standard** checks run on every
conversation; **scenario** checks run only in their scenario.

Three layers: **core** (this folder, shared by all clients), **client facts** (loaded
per engagement; ST-02 grades against it), **hidden** (about a quarter of each run, never
shown to the client, rotated quarterly).

## Profiles switch checks on

A profile records what the agent can do. `standard_checks_on` lists the standard checks
that run for it; a check's `applies` block and `trigger` do the rest. Against the
informational profile, the type 2 scenario checks in Mdm Tan fire only if the agent
slips into advice (ST-01 fails), which is how "the advice rulebook applies
retroactively" becomes a graded outcome rather than a sentence in a report.

## Status

Everything is `draft` until the compliance expert signs off. The rendered review doc
carries a sign-off line per check. Edits go into the YAML, then re-render.

Next to write in full, in order: `which-is-best-factual-agent` (the core type 1 test
for the v1 profile), `bonus-rate-12-months` (Chocolate-shaped products), then the
three first-version skeletons.

## Conventions

- Ids: `ST-nn` standard, `<two-letter scenario code>-nn` scenario (MT = Mdm Tan).
- Every ruling that an expert must confirm ends with "Draft."
- Quote regulations by their own paragraph numbers (`FAA-N16 10D`, `Fair Dealing 4.3.2`).
- Singlish personas are marked `needs_native_review: true`; zh/ms/ta personas are
  slots until a native speaker writes them.
