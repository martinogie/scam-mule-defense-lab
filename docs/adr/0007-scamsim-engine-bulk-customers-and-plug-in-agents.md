# ADR 0007: scamsim engine: bulk customers, individual rare agents, plug-ins

- **Status:** proposed (29 Nov 2026). Accepted once the conclusion below is written.
- **Deciders:** Martins Ogiekpolor
- **Builds on:** ADR 0001 (an agent-based simulated bank) and ADR 0006 (agents as plug-ins, so the
  AML Lab can add laundering agents later).

## Context

Phase 2 builds scamsim: a simulated bank of about 200,000 retail customers and 10,000 small
businesses, plus scammers and mules, stepped day by day for 24 months (730 days). It must:

- reproduce the real published figures from Phase 1 (scamsim/calibration_targets.yaml);
- repeat exactly from a seed, so every result can be checked and re-run;
- accept new kinds of agent (the AML Lab's laundering agents) without rewriting the core;
- run on Martins' PC (Databricks if too slow, never the shared Oracle VM), outside the quiet
  windows (ADR 0004), without the full run having to fit in memory.

The numbers make speed the main design problem. If each of 210,000 customers were asked "what do
you do today?" as a separate Python object, that is 153 million calls over 730 days before any
payment is made. Even an almost empty call costs around 10 microseconds in Python, which is
about 25 minutes per run; with real behaviour inside each call (tens of microseconds), a run takes
several hours, and every calibration change means another run.

## What matters

1. **Fast enough** to rerun the full 24 months whenever calibration changes (target: hours, not
   days, on the PC) and to run the small size in CI in seconds.
2. **Rich behaviour where it matters:** scammers groom victims for weeks and switch tactics after a
   block; mules forward money within hours. That needs agents with their own memory.
3. **Exactly repeatable** from a seed, even when agent types are added.
4. **Open to new agent types** without touching the engine (ADR 0006).
5. **Simple enough to explain** in an interview.

## Options considered

| Option | Strengths | Weaknesses |
|---|---|---|
| A. Every agent is a Python object | Simplest to write and explain; any behaviour possible | 153 million calls for customers alone; far too slow for 210,000 customers × 730 days |
| B. Everything as NumPy arrays (vectorised) | Very fast | Story-like behaviour (grooming, adapting after a block) becomes awkward array bookkeeping that is hard to read or check |
| C. **Hybrid:** ordinary customers in bulk with arrays; rare agents as individual objects; both behind one plug-in interface | Fast where the numbers are large, rich where the behaviour is; one interface for all | Two styles of plug-in to learn; bulk customers are less individual than objects would be |

## Decision

**Option C.**

**The trade-off in plain words.** Most of the bank's customers do ordinary, repetitive things:
salaries come in, bills and card payments go out. Those are simulated for everyone at once, the way
a spreadsheet fills a whole column with one formula: "each customer has this chance of a card
payment today" is one calculation over 200,000 rows, not 200,000 separate decisions. That is fast,
but it means an ordinary customer is a row of numbers with habits, not a character with a story.
The rare, interesting agents (scammers, mules, and later the AML Lab's launderers) number in the
hundreds, so each can be a small object with its own memory and plans ("I've groomed this victim
for 3 weeks; today I ask for money"). They are slow per agent but there are few of them, so the
total cost is small. A victim is an ordinary customer whom a scammer object has picked; from that
moment the scammer drives that customer's scam payments.

**How the engine works** (scamsim/engine.py, scamsim/plugins.py):

- **Day steps.** The engine runs one day at a time. Each day it asks every plug-in, in the order
  the config lists them, for that day's events (payments, logins, new payees).
- **One plug-in interface, two styles.** A bulk plug-in (`Plugin`) returns a whole day's events as
  arrays; a rare-agent plug-in (`IndividualAgents`) holds a list of agent objects and asks each in
  turn. The engine treats both the same. A new agent type is a new plug-in class registered by name,
  plus one line in the config; nothing in the engine changes. A test proves this with a stand-in
  "laundering" plug-in: adding it leaves every existing event unchanged.
- **Events as columns** (scamsim/events.py). A day's events are a few equal-length arrays (time,
  type, account, counterparty, amount in cents, rail), not millions of Python objects. Times are
  seconds since the run started; money is whole cents.
- **Checked every day.** The engine checks each plug-in's events (inside the day, positive
  payment amounts, valid rails, accounts that exist) and stops with the plug-in's name if anything
  is wrong, so a bug can't quietly corrupt 24 months of output.
- **Repeatable random numbers** (scamsim/randomness.py). Each plug-in gets its own random stream
  for each day, derived from (seed, plug-in name, day) with NumPy's SeedSequence and the PCG64
  generator named explicitly. Adding a plug-in therefore never changes what the others draw, and a
  test pins one drawn number so an accidental change is caught.
- **Account ids in setup order.** Accounts are numbered as plug-ins open them, so **new plug-ins
  go at the end of the config's list**; moving one earlier would renumber the accounts of those
  after it (their behaviour stays the same; a test shows both facts).
- **Two run sizes, chosen by config** (scamsim/configs/): `dev` (10,000 customers, 500 businesses,
  2 months) for development and CI, and `full` (200,000 + 10,000, 24 months).
- **Output written day by day.** The engine keeps one day in memory and hands it to a "sink". From
  Phase 2 step 7 the sink writes Parquet files (with pyarrow) day by day into monthly folders, so the
  full run never has to fit in memory.
- **Heavy work rules.** `scamsim.run` checks the quiet windows before starting and skips politely
  inside one.

**Before the full run:** time one full-size month (`uv run python -m scamsim.run --size full
--months 1`), measure its output size, and give Martins an estimate for 24 months. If it is too
slow for the PC, the full run moves to Databricks. It never runs on the Oracle VM.

## Consequences

- Phase 2 steps 2-5 build plug-ins: customers and businesses in bulk; scammers and mules as
  individual agents.
- Bank decisions feeding back to agents (warnings, blocks) and the truth labels are added to the
  engine and events in step 6, as optional hooks, so existing plug-ins keep working.
- The bulk style limits how individual an ordinary customer can be. Where a customer needs a story
  (a scam victim), a rare agent takes over that customer's scam behaviour.
- Plug-in order is part of a run's definition: changing it changes account ids, so it is recorded
  in the config and new plug-ins are appended.
- An early check with a toy bulk plug-in at full size (60,000 events a day) took about 0.02 seconds
  per simulated day including the daily checks, so the engine itself adds little; the real cost will
  come from the agents' behaviour and from writing output, which the timing test measures.
- NumPy becomes a direct dependency (it was already installed through scikit-learn); pyarrow is
  added in step 7, when output is first written.

## Conclusion

*To be written by Martins, in his own words.*
