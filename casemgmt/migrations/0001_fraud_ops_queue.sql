-- The fraud-ops queue (Phase 7 step 4, ADR 0010).
--
-- Three kinds of work item: held payments (Phase 6 "hold and call"), mule-freeze reviews (Phase 5's
-- review list) and sanctions hits (Phase 7 screening). No SARs: those belong to the AML Lab (ADR 0006).
--
-- How it fits together, in plain words:
--   items         the facts about each piece of work, written once and never changed;
--   audit_events  everything that happened to an item, in order, append-only. Each row stores a
--                 fingerprint (SHA-256 hash) of itself plus the previous row's fingerprint, so
--                 changing or removing any old row breaks every fingerprint after it;
--   item_state    where each item stands now (open / in review / decided). Only the audit log may
--                 change it, so the current state can always be rebuilt from the log and compared.
-- Changing or deleting rows is refused by triggers, for every user. A database superuser could still
-- switch the triggers off; the fingerprint chain is what would show that afterwards (ADR 0010).

create schema fraud_ops;

-- --- Fixed lists ----------------------------------------------------------------------------------

create table fraud_ops.item_kinds (
    kind text primary key,
    description text not null
);

insert into fraud_ops.item_kinds (kind, description) values
    ('held_payment', 'An outgoing payment held for a call to the customer (Phase 6 hold and call)'),
    ('mule_freeze', 'An account on the mule review list: freeze it or clear it (Phase 5)'),
    ('sanctions_hit', 'A customer or payee name that matched a sanctions list (Phase 7)');

create table fraud_ops.outcomes (
    kind text not null references fraud_ops.item_kinds,
    outcome text not null,
    description text not null,
    primary key (kind, outcome)
);

insert into fraud_ops.outcomes (kind, outcome, description) values
    ('held_payment', 'released', 'The customer confirmed it is genuine; the payment was sent'),
    ('held_payment', 'stopped', 'A scam, or the customer agreed to stop; the payment was not sent'),
    ('mule_freeze', 'frozen', 'Frozen as a likely mule account'),
    ('mule_freeze', 'cleared', 'Not a mule; the account stays open'),
    ('sanctions_hit', 'confirmed', 'The same party as the listed one; blocked and escalated'),
    ('sanctions_hit', 'cleared', 'A different party with a similar name (a false alarm)');

-- --- The work items -------------------------------------------------------------------------------

create table fraud_ops.items (
    item_id bigint generated always as identity primary key,
    kind text not null references fraud_ops.item_kinds,
    -- What it came from, e.g. the simulated payment's event id or the screening hit's id. With
    -- `kind` it is unique, so filling the queue twice adds nothing the second time.
    source_ref text not null,
    customer_ref text not null,          -- the simulated customer's neutral id (never a real person)
    amount_cents bigint check (amount_cents >= 0),
    raised_at timestamptz not null,      -- when the item entered the queue
    due_by timestamptz,                  -- when it should be decided by (e.g. the hold's time limit)
    summary text not null,               -- the template case summary shown to the reviewer
    details jsonb not null default '{}'::jsonb,
    unique (kind, source_ref),
    check (due_by is null or due_by >= raised_at)
);

create table fraud_ops.audit_events (
    seq bigint primary key,              -- 1, 2, 3, ... with no gaps; set by the trigger
    item_id bigint not null references fraud_ops.items,
    action text not null check (action in ('raised', 'opened', 'call', 'note', 'decided')),
    actor text not null check (length(actor) > 0),
    occurred_at timestamptz not null,    -- when it happened (the simulated clock, or the reviewer's)
    recorded_at timestamptz not null default now(),  -- when the database wrote it down
    outcome text,                        -- only on 'decided'
    details jsonb not null default '{}'::jsonb,
    prev_hash text not null,             -- the previous row's hash (64 zeros for the first row)
    hash text not null                   -- SHA-256 of this row's fields and prev_hash
);

create index audit_events_by_item on fraud_ops.audit_events (item_id, seq);

create table fraud_ops.item_state (
    item_id bigint primary key references fraud_ops.items,
    status text not null check (status in ('open', 'in_review', 'decided')),
    outcome text,
    decided_by text,
    decided_at timestamptz,
    first_touched_at timestamptz,        -- the first reviewer action (for "time to first look")
    events integer not null,
    last_seq bigint not null,
    last_at timestamptz not null
);

create index item_state_by_status on fraud_ops.item_state (status);

-- --- The fingerprints -----------------------------------------------------------------------------
-- Every field goes in as "<length>:<text>" (or "-" when empty), so two different rows can never
-- produce the same input by moving text between fields. casemgmt/audit.py builds the same input
-- in Python and checks every hash independently of these functions.

create function fraud_ops.field(v text) returns text
language sql immutable as $$
    select case when v is null then '-' else length(v)::text || ':' || v end
$$;

create function fraud_ops.utc_text(t timestamptz) returns text
language sql stable as $$
    select to_char(t at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"')
$$;

create function fraud_ops.sha256_hex(v text) returns text
language sql immutable as $$
    select encode(sha256(convert_to(v, 'UTF8')), 'hex')
$$;

create function fraud_ops.item_digest(i fraud_ops.items) returns text
language sql stable as $$
    select fraud_ops.sha256_hex(
        fraud_ops.field(i.item_id::text)
        || fraud_ops.field(i.kind)
        || fraud_ops.field(i.source_ref)
        || fraud_ops.field(i.customer_ref)
        || fraud_ops.field(i.amount_cents::text)
        || fraud_ops.field(fraud_ops.utc_text(i.raised_at))
        || fraud_ops.field(fraud_ops.utc_text(i.due_by))
        || fraud_ops.field(i.summary)
        || fraud_ops.field(i.details::text)
    )
$$;

create function fraud_ops.event_hash(e fraud_ops.audit_events) returns text
language sql stable as $$
    select fraud_ops.sha256_hex(
        fraud_ops.field(e.seq::text)
        || fraud_ops.field(e.item_id::text)
        || fraud_ops.field(e.action)
        || fraud_ops.field(e.actor)
        || fraud_ops.field(fraud_ops.utc_text(e.occurred_at))
        || fraud_ops.field(fraud_ops.utc_text(e.recorded_at))
        || fraud_ops.field(e.outcome)
        || fraud_ops.field(e.details::text)
        || fraud_ops.field(e.prev_hash)
    )
$$;

-- --- Writing to the audit log ---------------------------------------------------------------------

create function fraud_ops.audit_before_insert() returns trigger
language plpgsql as $$
declare
    last_event fraud_ops.audit_events;
    the_item fraud_ops.items;
    state fraud_ops.item_state;
begin
    -- One writer at a time, so every row links to the one written just before it.
    perform pg_advisory_xact_lock(hashtext('fraud_ops.audit_events'));

    select * into the_item from fraud_ops.items where item_id = new.item_id;
    if not found then
        raise exception 'item % does not exist', new.item_id;
    end if;
    select * into state from fraud_ops.item_state where item_id = new.item_id;

    if new.action = 'raised' then
        -- Written only by the items trigger below, at the moment the item is added.
        if pg_trigger_depth() < 2 then
            raise exception 'a raised event is written only when an item is added';
        end if;
    elsif state.item_id is null then
        raise exception 'item % has no raised event', new.item_id;
    elsif state.status = 'decided' then
        raise exception 'item % is already decided (%); nothing more can be recorded',
            new.item_id, state.outcome;
    elsif new.occurred_at < state.last_at then
        raise exception 'events for item % must be in time order', new.item_id;
    end if;

    if new.action = 'decided' then
        if new.outcome is null or not exists (
            select 1 from fraud_ops.outcomes o
            where o.kind = the_item.kind and o.outcome = new.outcome
        ) then
            raise exception '% is not an outcome for a %', coalesce(new.outcome, 'nothing'),
                the_item.kind;
        end if;
    elsif new.outcome is not null then
        raise exception 'only a decision has an outcome';
    end if;

    select * into last_event from fraud_ops.audit_events order by seq desc limit 1;
    new.seq := coalesce(last_event.seq, 0) + 1;
    new.prev_hash := coalesce(last_event.hash, repeat('0', 64));
    new.hash := fraud_ops.event_hash(new);
    return new;
end
$$;

create trigger audit_before_insert
before insert on fraud_ops.audit_events
for each row execute function fraud_ops.audit_before_insert();

-- Each event moves the item's current state on. casemgmt/audit.py replays the log with the same
-- rules and must arrive at exactly this table.
create function fraud_ops.audit_after_insert() returns trigger
language plpgsql as $$
begin
    if new.action = 'raised' then
        insert into fraud_ops.item_state (item_id, status, events, last_seq, last_at)
        values (new.item_id, 'open', 1, new.seq, new.occurred_at);
    else
        update fraud_ops.item_state set
            status = case when new.action = 'decided' then 'decided' else 'in_review' end,
            outcome = case when new.action = 'decided' then new.outcome else outcome end,
            decided_by = case when new.action = 'decided' then new.actor else decided_by end,
            decided_at = case when new.action = 'decided' then new.occurred_at else decided_at end,
            first_touched_at = coalesce(first_touched_at, new.occurred_at),
            events = events + 1,
            last_seq = new.seq,
            last_at = new.occurred_at
        where item_id = new.item_id;
    end if;
    return null;
end
$$;

create trigger audit_after_insert
after insert on fraud_ops.audit_events
for each row execute function fraud_ops.audit_after_insert();

-- Adding an item writes its first event, which carries the item's own fingerprint: so the item's
-- facts are covered by the chain too.
create function fraud_ops.items_after_insert() returns trigger
language plpgsql as $$
begin
    insert into fraud_ops.audit_events (item_id, action, actor, occurred_at, details)
    values (new.item_id, 'raised', 'system', new.raised_at,
            jsonb_build_object('item_digest', fraud_ops.item_digest(new)));
    return null;
end
$$;

create trigger items_after_insert
after insert on fraud_ops.items
for each row execute function fraud_ops.items_after_insert();

-- --- Nothing is ever changed or deleted -----------------------------------------------------------

create function fraud_ops.refuse_change() returns trigger
language plpgsql as $$
begin
    raise exception 'fraud_ops.% is append-only: % is not allowed', tg_table_name, tg_op;
end
$$;

create function fraud_ops.state_only_from_log() returns trigger
language plpgsql as $$
begin
    if tg_op = 'DELETE' or pg_trigger_depth() < 2 then
        raise exception 'fraud_ops.item_state is kept by the audit log; record an audit event instead';
    end if;
    return new;
end
$$;

create trigger refuse_change before update or delete on fraud_ops.items
for each row execute function fraud_ops.refuse_change();
create trigger refuse_truncate before truncate on fraud_ops.items
for each statement execute function fraud_ops.refuse_change();

create trigger refuse_change before update or delete on fraud_ops.audit_events
for each row execute function fraud_ops.refuse_change();
create trigger refuse_truncate before truncate on fraud_ops.audit_events
for each statement execute function fraud_ops.refuse_change();

create trigger refuse_change before update or delete on fraud_ops.item_kinds
for each row execute function fraud_ops.refuse_change();
create trigger refuse_truncate before truncate on fraud_ops.item_kinds
for each statement execute function fraud_ops.refuse_change();

create trigger refuse_change before update or delete on fraud_ops.outcomes
for each row execute function fraud_ops.refuse_change();
create trigger refuse_truncate before truncate on fraud_ops.outcomes
for each statement execute function fraud_ops.refuse_change();

create trigger state_only_from_log before insert or update or delete on fraud_ops.item_state
for each row execute function fraud_ops.state_only_from_log();
create trigger refuse_truncate before truncate on fraud_ops.item_state
for each statement execute function fraud_ops.refuse_change();

-- --- What the reviewer sees -----------------------------------------------------------------------

create view fraud_ops.queue as
select i.item_id, i.kind, i.source_ref, i.customer_ref, i.amount_cents, i.raised_at, i.due_by,
       i.summary, s.status, s.first_touched_at, s.events
from fraud_ops.items i
join fraud_ops.item_state s using (item_id)
where s.status <> 'decided';
