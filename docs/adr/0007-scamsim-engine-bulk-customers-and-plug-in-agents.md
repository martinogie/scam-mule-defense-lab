# ADR 0007: scamsim engine: bulk customers, individual rare agents, plug-ins

- **Status:** accepted (29 Nov 2026).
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

- **Days, split into intra-day steps.** The engine runs one day at a time, and splits each day into
  steps (hourly by default; `steps_per_day` in the config, e.g. 96 for 15-minute steps). Each day
  has a bulk pass, then the steps:
  - **Bulk pass, once a day:** ordinary customers' plug-ins produce the whole day's events at once
    (`step`), each with its own time of day. They don't react within the day, and don't need to.
  - **Intra-day steps:** the rare agents (scammers, mules, later launderers) act at every step
    (`step_at`). At each step every plug-in is shown the same thing: all events from the previous
    step, from every plug-in (bulk events included, by their times; step 0 sees the last step of
    the day before). What a plug-in does in a step becomes visible to the others at the next step.
  - So money that lands in a mule's account at 10:15 is seen at the 11:00 step and can be forwarded
    that afternoon, which the approved mule assumption needs (median 6 hours, range 1-48 hours)
    and which Phase 5's time to detect and dollars forwarded before a freeze depend on. The
    smallest possible reaction time is "by the start of the next step" (up to one hour by default);
    a finer step shortens it.
- **One plug-in interface, two styles.** A bulk plug-in fills in `step` and returns a whole day's
  events as arrays; a rare-agent plug-in (`IndividualAgents`) holds a list of agent objects and
  asks each one at every step. The engine treats both the same. A new agent type is a new plug-in class registered by name,
  plus one line in the config; nothing in the engine changes. A test proves this with a stand-in
  "laundering" plug-in: adding it leaves every existing event unchanged. (That holds while the new
  agents don't send money to existing ones; once launderers pay mules, the mules react to that
  money, as they should.)
- **Events as columns** (scamsim/events.py). A day's events are a few equal-length arrays (time,
  type, account, counterparty, amount in cents, rail), not millions of Python objects. Times are
  seconds since the run started; money is whole cents.
- **Checked every day and step.** The engine checks each plug-in's events (inside the day, and
  inside the step for intra-day events; positive payment amounts, valid rails, accounts that exist) and stops with the plug-in's name if anything
  is wrong, so a bug can't quietly corrupt 24 months of output.
- **Repeatable random numbers** (scamsim/randomness.py). Each plug-in gets its own random stream
  for each day and for each intra-day step, derived from (seed, plug-in name, day[, step]) with NumPy's SeedSequence and the PCG64
  generator named explicitly. Adding a plug-in therefore never changes what the others draw, and a
  test pins one drawn number so an accidental change is caught.
- **Each plug-in numbers its own accounts.** Every plug-in has its own prefix and counter:
  customers C-000001, businesses B-..., scammers S-..., mules M-..., later launderers L-....
  Inside the program the number is one whole number (prefix code x 10^12 + counter), so it still
  fits fast arrays, and `account_label` shows it as "C-000001".
- **The order of the plug-in list never matters.** Besides per-plug-in numbering and random
  streams: setup has two phases (`setup` opens a plug-in's own accounts; `link`, after everyone's
  setup, may look at other plug-ins' accounts, e.g. scammers choosing victims); plug-ins affect
  each other only through events, which every plug-in sees at the same moment (the next step), so
  none can get ahead by running first; and the engine works through plug-ins, and breaks ties
  between events at the same second, in alphabetical order of name. Tests run the same plug-ins
  in two orders, including a stand-in scammer and a mule that forwards money 3 hours after it
  lands, and get identical account numbers, events and event ids.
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
- A run is defined by its seed, its size and the SET of plug-ins; their order in the config is
  irrelevant. Plug-ins must follow the two-phase setup rule and affect each other only through
  events; a plug-in that needs another's effect sees it at the next intra-day step.
- Rare-agent plug-ins should look up their agents' new events once per step for all their agents
  together (`StepContext.payments_into`), not agent by agent, to keep 24 steps a day cheap.
- Engine timing at full size with toy plug-ins (30 Nov 2026): a bulk plug-in making 60,000 events a
  day took about 0.04 seconds per simulated day with 24 steps; adding 1,005 rare agents acting at
  every step took about 0.05 seconds (about 40 seconds of engine time for 730 days). The engine
  itself adds little; the real cost will come from the agents' behaviour and from writing output,
  which the timing test before the full run measures.
- NumPy becomes a direct dependency (it was already installed through scikit-learn); pyarrow is
  added in step 7, when output is first written.

## Conclusion

I simulate ordinary customers in bulk (one calculation over all 200,000 at once) and model only the rare agents (scammers, mules, and later the AML Lab's launderers) one by one with their own memory. Bulk is what makes a 24-month, 210,000-customer run practical on my PC, and the rare agents are where the interesting behaviour lives, so they get the detail. The trade-off is that ordinary customers follow simpler, shared rules rather than individual personalities. That's acceptable because the hard part of the problem is the scams hidden among them, not each genuine customer's quirks. Each plug-in has its own account numbering, so adding new agent types never renumbers accounts or changes other agents' random draws, and the order of the plug-ins never matters. Before the full run I time one simulated month and estimate the total. I would revisit this if ordinary behaviour turned out too uniform to pass the calibration tests or my journey review.
