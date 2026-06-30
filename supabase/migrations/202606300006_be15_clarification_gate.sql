begin;

create table if not exists public.pending_clarifications (
  clarification_id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  conversation_id uuid not null,
  original_message_id uuid not null,
  final_request_id uuid,
  intent text not null,
  intent_catalog_version text not null,
  collected_slots_ciphertext text not null,
  collected_slots_key_version integer not null,
  missing_slots text[] not null default '{}',
  current_slot text,
  round_count integer not null default 1,
  status text not null default 'pending',
  version integer not null default 1,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  expires_at timestamptz not null default (now() + interval '30 minutes'),
  completed_at timestamptz,
  cancelled_at timestamptz,
  expired_at timestamptz,
  constraint pending_clarifications_conversation_owner_fk
    foreign key (conversation_id, user_id)
    references public.conversations(conversation_id, user_id) on delete cascade,
  constraint pending_clarifications_original_message_owner_conversation_fk
    foreign key (original_message_id, user_id, conversation_id)
    references public.messages(message_id, user_id, conversation_id) on delete cascade
);

alter table public.pending_clarifications
  drop constraint if exists pending_clarifications_status_check;
alter table public.pending_clarifications
  add constraint pending_clarifications_status_check
  check (status in ('pending', 'ready', 'completed', 'cancelled', 'expired'));
alter table public.pending_clarifications
  drop constraint if exists pending_clarifications_round_check;
alter table public.pending_clarifications
  add constraint pending_clarifications_round_check
  check (round_count between 1 and 20);
alter table public.pending_clarifications
  drop constraint if exists pending_clarifications_version_check;
alter table public.pending_clarifications
  add constraint pending_clarifications_version_check
  check (version >= 1);
alter table public.pending_clarifications
  drop constraint if exists pending_clarifications_ciphertext_check;
alter table public.pending_clarifications
  add constraint pending_clarifications_ciphertext_check
  check (
    char_length(intent) between 1 and 128 and
    char_length(intent_catalog_version) between 1 and 128 and
    char_length(collected_slots_ciphertext) > 0 and
    collected_slots_key_version > 0 and
    (current_slot is null or char_length(current_slot) between 1 and 128)
  );

create unique index if not exists pending_clarifications_one_pending_conversation_idx
  on public.pending_clarifications (user_id, conversation_id)
  where status = 'pending';
create index if not exists pending_clarifications_owner_status_idx
  on public.pending_clarifications (user_id, conversation_id, status, updated_at desc);
create index if not exists pending_clarifications_expiry_idx
  on public.pending_clarifications (status, expires_at);

create table if not exists public.clarification_slot_sources (
  clarification_id uuid not null references public.pending_clarifications(clarification_id) on delete cascade,
  slot_name text not null,
  source_message_id uuid not null,
  normalized_value_ciphertext text not null,
  confidence text not null,
  created_at timestamptz not null default now(),
  primary key (clarification_id, slot_name),
  constraint clarification_slot_sources_message_fk
    foreign key (source_message_id)
    references public.messages(message_id) on delete cascade
);

alter table public.clarification_slot_sources
  drop constraint if exists clarification_slot_sources_confidence_check;
alter table public.clarification_slot_sources
  add constraint clarification_slot_sources_confidence_check
  check (confidence in ('low', 'medium', 'high'));

alter table public.pending_clarifications enable row level security;
alter table public.pending_clarifications force row level security;
alter table public.clarification_slot_sources enable row level security;
alter table public.clarification_slot_sources force row level security;

drop policy if exists pending_clarifications_owner_all on public.pending_clarifications;
create policy pending_clarifications_owner_all on public.pending_clarifications
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
drop policy if exists clarification_slot_sources_owner_select on public.clarification_slot_sources;
create policy clarification_slot_sources_owner_select on public.clarification_slot_sources
  for select using (
    exists (
      select 1 from public.pending_clarifications p
       where p.clarification_id = clarification_slot_sources.clarification_id
         and p.user_id = auth.uid()
    )
  );

create or replace function public.create_pending_clarification(
  p_clarification_id uuid,
  p_user_id uuid,
  p_conversation_id uuid,
  p_original_message_id uuid,
  p_intent text,
  p_intent_catalog_version text,
  p_collected_slots_ciphertext text,
  p_collected_slots_key_version integer,
  p_missing_slots text[],
  p_current_slot text,
  p_round_count integer,
  p_expires_in_seconds integer
) returns setof public.pending_clarifications
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_row public.pending_clarifications%rowtype;
begin
  if p_user_id is null or p_conversation_id is null or p_original_message_id is null or
     p_clarification_id is null or coalesce(p_collected_slots_ciphertext, '') = '' then
    raise exception using errcode = '22023', message = 'clarification_invalid_input';
  end if;
  if not exists (
    select 1 from public.messages m
     where m.user_id = p_user_id and m.conversation_id = p_conversation_id
       and m.message_id = p_original_message_id and m.role = 'user'
  ) then
    raise exception using errcode = '42501', message = 'clarification_owner_denied';
  end if;
  perform pg_advisory_xact_lock(hashtextextended(p_conversation_id::text, 2));
  select * into v_row
    from public.pending_clarifications c
   where c.user_id = p_user_id and c.conversation_id = p_conversation_id
     and c.status = 'pending'
   order by c.created_at desc
   limit 1
   for update;
  if found then
    return query select v_row.*;
    return;
  end if;
  return query
    insert into public.pending_clarifications(
      clarification_id, user_id, conversation_id, original_message_id,
      intent, intent_catalog_version, collected_slots_ciphertext,
      collected_slots_key_version, missing_slots, current_slot, round_count,
      expires_at
    ) values (
      p_clarification_id, p_user_id, p_conversation_id, p_original_message_id,
      p_intent, p_intent_catalog_version, p_collected_slots_ciphertext,
      p_collected_slots_key_version, coalesce(p_missing_slots, '{}'),
      nullif(p_current_slot, ''), greatest(1, p_round_count),
      now() + make_interval(secs => greatest(60, least(86400, p_expires_in_seconds)))
    ) returning *;
end;
$$;

create or replace function public.answer_pending_clarification(
  p_clarification_id uuid,
  p_user_id uuid,
  p_conversation_id uuid,
  p_expected_version integer,
  p_collected_slots_ciphertext text,
  p_collected_slots_key_version integer,
  p_missing_slots text[],
  p_current_slot text,
  p_round_count integer
) returns setof public.pending_clarifications
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_row public.pending_clarifications%rowtype;
  v_status text;
begin
  if coalesce(p_collected_slots_ciphertext, '') = '' then
    raise exception using errcode = '22023', message = 'clarification_invalid_answer';
  end if;
  v_status := case when coalesce(array_length(p_missing_slots, 1), 0) = 0 then 'ready' else 'pending' end;
  update public.pending_clarifications
     set collected_slots_ciphertext = p_collected_slots_ciphertext,
         collected_slots_key_version = p_collected_slots_key_version,
         missing_slots = coalesce(p_missing_slots, '{}'),
         current_slot = nullif(p_current_slot, ''),
         round_count = greatest(1, p_round_count),
         status = v_status,
         version = version + 1,
         updated_at = now()
   where clarification_id = p_clarification_id
     and user_id = p_user_id
     and conversation_id = p_conversation_id
     and status = 'pending'
     and version = p_expected_version
   returning * into v_row;
  if not found then
    raise exception using errcode = '40001', message = 'clarification_version_conflict';
  end if;
  return query select v_row.*;
end;
$$;

create or replace function public.complete_pending_clarification(
  p_clarification_id uuid,
  p_user_id uuid,
  p_conversation_id uuid,
  p_final_request_id uuid
) returns setof public.pending_clarifications
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_row public.pending_clarifications%rowtype;
begin
  update public.pending_clarifications
     set status = 'completed',
         final_request_id = p_final_request_id,
         completed_at = now(),
         updated_at = now(),
         version = version + 1
   where clarification_id = p_clarification_id
     and user_id = p_user_id
     and conversation_id = p_conversation_id
     and status = 'ready'
   returning * into v_row;
  if not found then
    raise exception using errcode = '40001', message = 'clarification_not_ready';
  end if;
  return query select v_row.*;
end;
$$;

create or replace function public.cancel_pending_clarification(
  p_clarification_id uuid,
  p_user_id uuid,
  p_conversation_id uuid
) returns setof public.pending_clarifications
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_row public.pending_clarifications%rowtype;
begin
  update public.pending_clarifications
     set status = 'cancelled',
         cancelled_at = now(),
         updated_at = now(),
         version = version + 1
   where clarification_id = p_clarification_id
     and user_id = p_user_id
     and conversation_id = p_conversation_id
     and status = 'pending'
   returning * into v_row;
  if not found then
    raise exception using errcode = '40001', message = 'clarification_not_pending';
  end if;
  return query select v_row.*;
end;
$$;

create or replace function public.expire_pending_clarifications(
  p_max_age_seconds integer default 86400
) returns integer
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_count integer;
begin
  update public.pending_clarifications
     set status = 'expired',
         expired_at = now(),
         updated_at = now(),
         version = version + 1
   where status = 'pending'
     and (expires_at < now() or created_at < now() - make_interval(secs => greatest(p_max_age_seconds, 60)));
  get diagnostics v_count = row_count;
  return v_count;
end;
$$;

revoke all on function public.create_pending_clarification(
  uuid,uuid,uuid,uuid,text,text,text,integer,text[],text,integer,integer
) from public;
revoke all on function public.answer_pending_clarification(
  uuid,uuid,uuid,integer,text,integer,text[],text,integer
) from public;
revoke all on function public.complete_pending_clarification(uuid,uuid,uuid,uuid) from public;
revoke all on function public.cancel_pending_clarification(uuid,uuid,uuid) from public;
revoke all on function public.expire_pending_clarifications(integer) from public;

grant execute on function public.create_pending_clarification(
  uuid,uuid,uuid,uuid,text,text,text,integer,text[],text,integer,integer
) to service_role;
grant execute on function public.answer_pending_clarification(
  uuid,uuid,uuid,integer,text,integer,text[],text,integer
) to service_role;
grant execute on function public.complete_pending_clarification(uuid,uuid,uuid,uuid) to service_role;
grant execute on function public.cancel_pending_clarification(uuid,uuid,uuid) to service_role;
grant execute on function public.expire_pending_clarifications(integer) to service_role;

grant select, insert, update, delete on public.pending_clarifications to authenticated;
grant select on public.clarification_slot_sources to authenticated;

commit;
