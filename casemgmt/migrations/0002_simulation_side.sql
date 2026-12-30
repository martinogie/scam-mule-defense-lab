-- The simulated world's side of the fraud-ops queue (Phase 7 step 5).
--
-- Kept in its own schema, apart from the bank's tables (fraud_ops), because none of it is
-- something a real bank would hold:
--   call_answers  what the customer says when the bank calls about a held payment. The queue
--                 shows it only after the reviewer records the call (casemgmt/api.py, step 6).
--   item_truth    what really happened (a scam, a mule, a planted sanctions match). Never shown in
--                 the queue; read only by the step 7 measures, to score the decisions.
--   assignments   the items set aside for a person to work (Martins' 30, STOP 2); a simulated
--                 analyst works the rest.
-- All three are written once when the queue is filled and never changed.

create schema simulation;

create table simulation.call_answers (
    item_id bigint primary key references fraud_ops.items,
    answer text not null,
    shows text not null check (shows in ('genuine', 'scam', 'unauthorised', 'mule'))
);

create table simulation.item_truth (
    item_id bigint primary key references fraud_ops.items,
    -- held payment: customers / businesses / scammers / fraudsters / mules (the plug-in that made it)
    -- mule review: mule / honest; sanctions hit: planted / namesake
    truth text not null,
    detail jsonb not null default '{}'::jsonb
);

create table simulation.assignments (
    item_id bigint primary key references fraud_ops.items,
    kind text not null references fraud_ops.item_kinds,
    reviewer text not null
);

create trigger refuse_change before update or delete on simulation.call_answers
for each row execute function fraud_ops.refuse_change();
create trigger refuse_truncate before truncate on simulation.call_answers
for each statement execute function fraud_ops.refuse_change();
create trigger refuse_change before update or delete on simulation.item_truth
for each row execute function fraud_ops.refuse_change();
create trigger refuse_truncate before truncate on simulation.item_truth
for each statement execute function fraud_ops.refuse_change();
create trigger refuse_change before update or delete on simulation.assignments
for each row execute function fraud_ops.refuse_change();
create trigger refuse_truncate before truncate on simulation.assignments
for each statement execute function fraud_ops.refuse_change();
