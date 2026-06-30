begin;

alter table public.conversation_memories
  add column if not exists source_verifier_version text,
  add column if not exists stale_reason text,
  add column if not exists invalidated_at timestamptz;

update public.conversation_memories
   set source_verifier_version = 'legacy-unknown'
 where source_verifier_version is null;

alter table public.conversation_memories
  alter column source_verifier_version set not null;

alter table public.conversation_memories
  drop constraint if exists conversation_memories_status_check;
alter table public.conversation_memories
  add constraint conversation_memories_status_check
  check (status in ('active', 'superseded', 'disputed', 'failed', 'stale'));
alter table public.conversation_memories
  drop constraint if exists conversation_memories_verifier_version_check;
alter table public.conversation_memories
  add constraint conversation_memories_verifier_version_check
  check (char_length(source_verifier_version) between 1 and 128);
alter table public.conversation_memories
  drop constraint if exists conversation_memories_stale_reason_check;
alter table public.conversation_memories
  add constraint conversation_memories_stale_reason_check
  check (stale_reason is null or char_length(stale_reason) between 1 and 64);

do $migration$
begin
  if not exists (
    select 1 from pg_constraint
     where conrelid = 'public.messages'::regclass
       and conname = 'messages_id_owner_conversation_unique'
  ) then
    alter table public.messages
      add constraint messages_id_owner_conversation_unique
      unique (message_id, user_id, conversation_id);
  end if;
  if not exists (
    select 1 from pg_constraint
     where conrelid = 'public.conversation_memories'::regclass
       and conname =
         'conversation_memories_id_owner_conversation_version_unique'
  ) then
    alter table public.conversation_memories
      add constraint
        conversation_memories_id_owner_conversation_version_unique
      unique (memory_id, user_id, conversation_id, memory_version);
  end if;
end
$migration$;

create table if not exists public.conversation_memory_invalidations (
  invalidation_id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  conversation_id uuid not null,
  source_message_id uuid not null,
  reason text not null check (char_length(reason) between 1 and 64),
  active boolean not null default true,
  generation bigint not null check (generation > 0),
  created_at timestamptz not null default now(),
  resolved_at timestamptz,
  constraint conversation_memory_invalidations_conversation_owner_fk
    foreign key (conversation_id, user_id)
    references public.conversations(conversation_id, user_id) on delete cascade,
  constraint conversation_memory_invalidations_message_owner_conversation_fk
    foreign key (source_message_id, user_id, conversation_id)
    references public.messages(message_id, user_id, conversation_id)
    on delete cascade,
  constraint conversation_memory_invalidations_resolution_check
    check (
      (active and resolved_at is null) or
      (not active and resolved_at is not null)
    ),
  unique (conversation_id, generation)
);

create unique index if not exists conversation_memory_invalidations_active_source_uidx
  on public.conversation_memory_invalidations
    (user_id, conversation_id, source_message_id)
  where active;
create index if not exists conversation_memory_invalidations_owner_conversation_idx
  on public.conversation_memory_invalidations
    (user_id, conversation_id, generation desc);

create table if not exists public.conversation_memory_rebuild_jobs (
  job_id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  conversation_id uuid not null,
  trigger_kind text not null
    check (trigger_kind in (
      'source_invalidated', 'stale_corpus', 'stale_verifier',
      'incompatible_schema', 'feedback_changed_reverify'
    )),
  trigger_identity text not null
    check (char_length(trigger_identity) between 1 and 128),
  target_corpus_fingerprint text not null
    check (char_length(target_corpus_fingerprint) between 1 and 256),
  target_verifier_version text not null
    check (char_length(target_verifier_version) between 1 and 128),
  base_memory_id uuid,
  base_memory_version integer check (
    base_memory_version is null or base_memory_version > 0
  ),
  invalidation_generation bigint not null check (invalidation_generation >= 0),
  status text not null default 'pending'
    check (status in (
      'pending', 'running', 'retry_wait', 'succeeded', 'dead_letter'
    )),
  attempts integer not null default 0 check (attempts between 0 and 100),
  next_attempt_at timestamptz not null default now(),
  lease_owner text check (
    lease_owner is null or char_length(lease_owner) between 1 and 128
  ),
  lease_until timestamptz,
  last_error_code text check (
    last_error_code is null or char_length(last_error_code) between 1 and 64
  ),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  completed_at timestamptz,
  constraint conversation_memory_rebuild_jobs_conversation_owner_fk
    foreign key (conversation_id, user_id)
    references public.conversations(conversation_id, user_id) on delete cascade,
  constraint conversation_memory_rebuild_jobs_base_owner_conversation_fk
    foreign key (
      base_memory_id, user_id, conversation_id, base_memory_version
    ) references public.conversation_memories(
      memory_id, user_id, conversation_id, memory_version
    ) on delete set null (base_memory_id, base_memory_version),
  constraint conversation_memory_rebuild_jobs_base_identity_check
    check (
      (base_memory_id is null and base_memory_version is null) or
      (base_memory_id is not null and base_memory_version is not null)
    ),
  constraint conversation_memory_rebuild_jobs_lease_check
    check (
      (status = 'running' and lease_owner is not null and lease_until is not null) or
      (status <> 'running' and lease_owner is null and lease_until is null)
    ),
  constraint conversation_memory_rebuild_jobs_completion_check
    check (
      (status in ('succeeded', 'dead_letter') and completed_at is not null) or
      (status not in ('succeeded', 'dead_letter') and completed_at is null)
    )
);

create index if not exists conversation_memory_rebuild_jobs_due_idx
  on public.conversation_memory_rebuild_jobs (status, next_attempt_at)
  where status in ('pending', 'retry_wait', 'running');
create index if not exists conversation_memory_rebuild_jobs_owner_conversation_idx
  on public.conversation_memory_rebuild_jobs
    (user_id, conversation_id, created_at desc);
create unique index if not exists conversation_memory_rebuild_jobs_effective_uidx
  on public.conversation_memory_rebuild_jobs
    (user_id, conversation_id, trigger_kind, trigger_identity,
     invalidation_generation)
  where status in ('pending', 'running', 'retry_wait');

alter table public.conversation_memory_invalidations enable row level security;
alter table public.conversation_memory_invalidations force row level security;
alter table public.conversation_memory_rebuild_jobs enable row level security;
alter table public.conversation_memory_rebuild_jobs force row level security;

drop policy if exists conversation_memory_invalidations_owner_all
  on public.conversation_memory_invalidations;
create policy conversation_memory_invalidations_owner_all
  on public.conversation_memory_invalidations
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
drop policy if exists conversation_memory_rebuild_jobs_owner_all
  on public.conversation_memory_rebuild_jobs;
create policy conversation_memory_rebuild_jobs_owner_all
  on public.conversation_memory_rebuild_jobs
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop function if exists public.write_owned_conversation_memory(
  uuid,uuid,uuid,text,text,bigint,bigint,text,integer,integer,integer,jsonb
);
drop function if exists public.replace_active_conversation_memory(
  uuid,uuid,uuid,integer,text,text,bigint,bigint,text,integer,integer,jsonb
);
drop function if exists public.mark_conversation_memories_disputed_by_message(
  uuid,uuid
);
drop function if exists public.dispute_memory_for_message(uuid,uuid);

create or replace function public.write_owned_conversation_memory_v2(
  p_memory_id uuid,
  p_user_id uuid,
  p_conversation_id uuid,
  p_mode text,
  p_compactor_version text,
  p_source_corpus_fingerprint text,
  p_source_verifier_version text,
  p_covered_from_sequence bigint,
  p_covered_until_sequence bigint,
  p_memory_ciphertext text,
  p_memory_key_version integer,
  p_memory_token_count integer,
  p_expected_head_id uuid default null,
  p_expected_head_version integer default null,
  p_expected_invalidation_generation bigint default 0,
  p_source_links jsonb default '[]'::jsonb
) returns setof public.conversation_memories
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_active public.conversation_memories%rowtype;
  v_head public.conversation_memories%rowtype;
  v_current_generation bigint;
  v_next_version integer;
  v_link jsonb;
begin
  if p_memory_id is null or p_user_id is null or p_conversation_id is null or
     p_mode not in ('append', 'rebuild') or
     coalesce(char_length(p_compactor_version), 0) not between 1 and 128 or
     coalesce(char_length(p_source_corpus_fingerprint), 0) not between 1 and 256 or
     coalesce(char_length(p_source_verifier_version), 0) not between 1 and 128 or
     p_covered_from_sequence is null or p_covered_from_sequence <= 0 or
     p_covered_until_sequence is null or
     p_covered_until_sequence < p_covered_from_sequence or
     coalesce(p_memory_ciphertext, '') = '' or p_memory_key_version <= 0 or
     p_memory_token_count < 0 or p_expected_invalidation_generation < 0 or
     jsonb_typeof(coalesce(p_source_links, '[]'::jsonb)) <> 'array' then
    raise exception using errcode = '22023',
      message = 'memory_invalid_input';
  end if;
  if (p_expected_head_id is null) <> (p_expected_head_version is null) then
    raise exception using errcode = '22023',
      message = 'memory_invalid_expected_head';
  end if;
  if not exists (
    select 1 from public.conversations c
     where c.conversation_id = p_conversation_id
       and c.user_id = p_user_id and c.deleted_at is null
  ) then
    raise exception using errcode = '42501',
      message = 'memory_owner_denied';
  end if;

  perform pg_advisory_xact_lock(hashtextextended(p_conversation_id::text, 0));
  select * into v_head
    from public.conversation_memories m
   where m.conversation_id = p_conversation_id
     and m.user_id = p_user_id
   order by m.memory_version desc
   limit 1
   for update;
  select * into v_active
    from public.conversation_memories m
   where m.conversation_id = p_conversation_id
     and m.user_id = p_user_id and m.status = 'active'
   for update;
  if (v_head.memory_id is not null and (
        p_expected_head_id is null or
        v_head.memory_id <> p_expected_head_id or
        v_head.memory_version <> p_expected_head_version
      )) or
     (v_head.memory_id is null and p_expected_head_id is not null) then
    raise exception using errcode = '40001',
      message = 'memory_version_conflict';
  end if;

  select coalesce(max(i.generation), 0)
    into v_current_generation
    from public.conversation_memory_invalidations i
   where i.user_id = p_user_id
     and i.conversation_id = p_conversation_id;
  if v_current_generation <> p_expected_invalidation_generation then
    raise exception using errcode = '40001',
      message = 'memory_invalidation_conflict';
  end if;

  if p_mode = 'append' then
    if v_active.memory_id is null then
      if p_covered_from_sequence <> 1 then
        raise exception using errcode = '22023',
          message = 'memory_coverage_gap';
      end if;
    elsif p_covered_from_sequence <> v_active.covered_until_sequence + 1 then
      raise exception using errcode = '22023',
        message = 'memory_coverage_gap';
    end if;
  end if;

  for v_link in
    select value from jsonb_array_elements(coalesce(p_source_links, '[]'::jsonb))
  loop
    if jsonb_typeof(v_link) <> 'object' or
       not (v_link ? 'source_message_id') or not (v_link ? 'relation') or
       v_link->>'relation' not in (
         'fact', 'verified_answer', 'constraint', 'open_question'
       ) or not exists (
         select 1 from public.messages msg
          where msg.message_id = (v_link->>'source_message_id')::uuid
            and msg.user_id = p_user_id
            and msg.conversation_id = p_conversation_id
       ) then
      raise exception using errcode = '22023',
        message = 'memory_invalid_source_link';
    end if;
  end loop;

  select coalesce(max(m.memory_version), 0) + 1
    into v_next_version
    from public.conversation_memories m
   where m.conversation_id = p_conversation_id;

  if v_active.memory_id is not null then
    update public.conversation_memories
       set status = 'superseded'
     where memory_id = v_active.memory_id;
  end if;

  return query
    insert into public.conversation_memories(
      memory_id, conversation_id, user_id, memory_version, compactor_version,
      source_corpus_fingerprint, source_verifier_version,
      covered_from_sequence, covered_until_sequence, memory_ciphertext,
      memory_key_version, memory_token_count, status
    ) values (
      p_memory_id, p_conversation_id, p_user_id, v_next_version,
      p_compactor_version, p_source_corpus_fingerprint,
      p_source_verifier_version, p_covered_from_sequence,
      p_covered_until_sequence, p_memory_ciphertext, p_memory_key_version,
      p_memory_token_count, 'active'
    )
    returning *;

  insert into public.conversation_memory_links(
    memory_id, source_message_id, relation
  )
  select p_memory_id, (item->>'source_message_id')::uuid, item->>'relation'
    from jsonb_array_elements(coalesce(p_source_links, '[]'::jsonb)) item
  on conflict do nothing;
exception
  when invalid_text_representation then
    raise exception using errcode = '22023',
      message = 'memory_invalid_source_link';
end;
$$;

create or replace function public.invalidate_memory_source_and_enqueue_rebuild(
  p_user_id uuid,
  p_conversation_id uuid,
  p_source_message_id uuid,
  p_reason text,
  p_trigger_identity text,
  p_target_corpus_fingerprint text,
  p_target_verifier_version text
) returns setof public.conversation_memory_rebuild_jobs
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_generation bigint;
  v_invalidation_id uuid;
  v_base public.conversation_memories%rowtype;
begin
  if p_user_id is null or p_conversation_id is null or
     p_source_message_id is null or
     coalesce(char_length(p_reason), 0) not between 1 and 64 or
     coalesce(char_length(p_trigger_identity), 0) not between 1 and 128 or
     coalesce(char_length(p_target_corpus_fingerprint), 0) not between 1 and 256 or
     coalesce(char_length(p_target_verifier_version), 0) not between 1 and 128 then
    raise exception using errcode = '22023',
      message = 'memory_invalidation_invalid_input';
  end if;
  if not exists (
    select 1 from public.messages m
     where m.message_id = p_source_message_id and m.user_id = p_user_id
       and m.conversation_id = p_conversation_id
  ) then
    raise exception using errcode = '42501',
      message = 'memory_owner_denied';
  end if;

  perform pg_advisory_xact_lock(hashtextextended(p_conversation_id::text, 0));
  select i.invalidation_id, i.generation
    into v_invalidation_id, v_generation
    from public.conversation_memory_invalidations i
   where i.user_id = p_user_id and i.conversation_id = p_conversation_id
     and i.source_message_id = p_source_message_id and i.active
   for update;
  if not found then
    select coalesce(max(i.generation), 0) + 1 into v_generation
      from public.conversation_memory_invalidations i
     where i.conversation_id = p_conversation_id;
    insert into public.conversation_memory_invalidations(
      user_id, conversation_id, source_message_id, reason, generation
    ) values (
      p_user_id, p_conversation_id, p_source_message_id, p_reason, v_generation
    ) returning invalidation_id into v_invalidation_id;
  end if;

  select * into v_base
    from public.conversation_memories m
   where m.user_id = p_user_id and m.conversation_id = p_conversation_id
     and m.status = 'active'
     and exists (
       select 1 from public.conversation_memory_links l
        where l.memory_id = m.memory_id
          and l.source_message_id = p_source_message_id
     )
   for update;
  if found then
    update public.conversation_memories m
       set status = 'disputed', stale_reason = 'source_invalidated',
           invalidated_at = coalesce(m.invalidated_at, now())
     where m.memory_id = v_base.memory_id;
  end if;

  insert into public.conversation_memory_rebuild_jobs(
    user_id, conversation_id, trigger_kind, trigger_identity,
    target_corpus_fingerprint, target_verifier_version, base_memory_id,
    base_memory_version, invalidation_generation
  ) values (
    p_user_id, p_conversation_id, 'source_invalidated', p_trigger_identity,
    p_target_corpus_fingerprint, p_target_verifier_version,
    v_base.memory_id, v_base.memory_version, v_generation
  ) on conflict (
    user_id, conversation_id, trigger_kind, trigger_identity,
    invalidation_generation
  ) where status in ('pending', 'running', 'retry_wait') do nothing;

  return query
    select j.* from public.conversation_memory_rebuild_jobs j
     where j.user_id = p_user_id and j.conversation_id = p_conversation_id
       and j.trigger_kind = 'source_invalidated'
       and j.trigger_identity = p_trigger_identity
       and j.invalidation_generation = v_generation
       and j.status in ('pending', 'running', 'retry_wait')
     order by j.created_at desc limit 1;
end;
$$;

create or replace function public.enqueue_stale_memory_rebuild(
  p_user_id uuid,
  p_conversation_id uuid,
  p_memory_id uuid,
  p_memory_version integer,
  p_stale_reason text,
  p_idempotency_key text,
  p_target_corpus_fingerprint text,
  p_target_verifier_version text
) returns setof public.conversation_memory_rebuild_jobs
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_kind text;
  v_generation bigint;
begin
  v_kind := case p_stale_reason
    when 'stale_corpus' then 'stale_corpus'
    when 'stale_verifier' then 'stale_verifier'
    when 'incompatible_schema' then 'incompatible_schema'
    else null
  end;
  if p_user_id is null or p_conversation_id is null or p_memory_id is null or
     p_memory_version is null or p_memory_version <= 0 or v_kind is null or
     coalesce(char_length(p_idempotency_key), 0) not between 1 and 128 or
     coalesce(char_length(p_target_corpus_fingerprint), 0) not between 1 and 256 or
     coalesce(char_length(p_target_verifier_version), 0) not between 1 and 128 then
    raise exception using errcode = '22023',
      message = 'memory_stale_invalid_input';
  end if;

  perform pg_advisory_xact_lock(hashtextextended(p_conversation_id::text, 0));
  update public.conversation_memories m
     set status = 'stale', stale_reason = p_stale_reason,
         invalidated_at = coalesce(m.invalidated_at, now())
   where m.memory_id = p_memory_id and m.memory_version = p_memory_version
     and m.user_id = p_user_id and m.conversation_id = p_conversation_id
     and m.status = 'active';
  if not found and not exists (
    select 1 from public.conversation_memories m
     where m.memory_id = p_memory_id and m.memory_version = p_memory_version
       and m.user_id = p_user_id and m.conversation_id = p_conversation_id
       and m.status = 'stale'
  ) then
    raise exception using errcode = '40001',
      message = 'memory_version_conflict';
  end if;

  select coalesce(max(i.generation), 0) into v_generation
    from public.conversation_memory_invalidations i
   where i.user_id = p_user_id and i.conversation_id = p_conversation_id;
  insert into public.conversation_memory_rebuild_jobs(
    user_id, conversation_id, trigger_kind, trigger_identity,
    target_corpus_fingerprint, target_verifier_version,
    base_memory_id, base_memory_version, invalidation_generation
  ) values (
    p_user_id, p_conversation_id, v_kind, p_idempotency_key,
    p_target_corpus_fingerprint, p_target_verifier_version,
    p_memory_id, p_memory_version, v_generation
  ) on conflict (
    user_id, conversation_id, trigger_kind, trigger_identity,
    invalidation_generation
  ) where status in ('pending', 'running', 'retry_wait') do nothing;

  return query
    select j.* from public.conversation_memory_rebuild_jobs j
     where j.user_id = p_user_id and j.conversation_id = p_conversation_id
       and j.trigger_kind = v_kind and j.trigger_identity = p_idempotency_key
       and j.invalidation_generation = v_generation
       and j.status in ('pending', 'running', 'retry_wait')
     order by j.created_at desc limit 1;
end;
$$;

create or replace function public.upsert_feedback_and_invalidate_memory(
  p_user_id uuid,
  p_message_id uuid default null,
  p_request_id uuid default null,
  p_rating text default null,
  p_categories text[] default '{}'::text[],
  p_comment_ciphertext text default null,
  p_comment_key_version integer default null,
  p_content_expires_at timestamptz default null,
  p_conversation_id uuid default null,
  p_trigger_identity text default null,
  p_target_corpus_fingerprint text default null,
  p_target_verifier_version text default null
) returns jsonb
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_feedback public.feedback%rowtype;
  v_job public.conversation_memory_rebuild_jobs%rowtype;
  v_generation bigint;
  v_conversation_id uuid;
begin
  if p_user_id is null then
    raise exception using errcode = '22023',
      message = 'memory_feedback_invalid_input';
  end if;

  select f.* into v_feedback
    from public.upsert_feedback(
      p_user_id, p_message_id, p_request_id, p_rating, p_categories,
      p_comment_ciphertext, p_comment_key_version, p_content_expires_at
    ) f;
  if not found then
    raise exception using errcode = '42501',
      message = 'memory_owner_denied';
  end if;
  select m.conversation_id into v_conversation_id
    from public.messages m
   where m.message_id = v_feedback.message_id
     and m.user_id = p_user_id;
  if not found or (
    p_conversation_id is not null and
    p_conversation_id <> v_conversation_id
  ) then
    raise exception using errcode = '42501',
      message = 'memory_owner_denied';
  end if;

  if p_rating = 'dislike' then
    if coalesce(char_length(p_trigger_identity), 0) not between 1 and 128 or
       coalesce(char_length(p_target_corpus_fingerprint), 0)
         not between 1 and 256 or
       coalesce(char_length(p_target_verifier_version), 0)
         not between 1 and 128 then
      raise exception using errcode = '22023',
        message = 'memory_feedback_invalid_input';
    end if;
    select j.* into v_job
      from public.invalidate_memory_source_and_enqueue_rebuild(
        p_user_id, v_conversation_id, v_feedback.message_id,
        'feedback_dislike', p_trigger_identity,
        p_target_corpus_fingerprint, p_target_verifier_version
      ) j;
    select coalesce(max(i.generation), 0) into v_generation
     from public.conversation_memory_invalidations i
     where i.user_id = p_user_id
       and i.conversation_id = v_conversation_id;
  else
    v_generation := null;
  end if;

  return jsonb_build_object(
    'feedback', jsonb_build_object(
      'feedback_id', v_feedback.feedback_id,
      'message_id', v_feedback.message_id,
      'request_id', v_feedback.request_id,
      'rating', v_feedback.rating,
      'categories', to_jsonb(v_feedback.categories),
      'created_at', v_feedback.created_at,
      'updated_at', v_feedback.updated_at,
      'content_expires_at', v_feedback.content_expires_at
    ),
    'memory', jsonb_build_object(
      'invalidated', p_rating = 'dislike',
      'invalidation_generation', v_generation,
      'rebuild_job_id', v_job.job_id,
      'rebuild_status', v_job.status
    )
  );
exception
  when sqlstate 'P0001' then
    if sqlerrm = 'message not found' then
      raise exception using errcode = '42501',
        message = 'memory_owner_denied';
    end if;
    raise exception using errcode = '22023',
      message = 'memory_feedback_invalid_input';
end;
$$;

create or replace function public.claim_memory_rebuild_jobs(
  p_lease_owner text,
  p_limit integer default 10,
  p_lease_seconds integer default 60
) returns setof public.conversation_memory_rebuild_jobs
language plpgsql security definer
set search_path = public, pg_temp
as $$
begin
  if coalesce(char_length(p_lease_owner), 0) not between 1 and 128 or
     p_limit not between 1 and 100 or p_lease_seconds not between 5 and 3600 then
    raise exception using errcode = '22023',
      message = 'memory_claim_invalid_input';
  end if;
  return query
    with ranked as materialized (
      select
        j.job_id,
        row_number() over (
          partition by j.user_id
          order by j.next_attempt_at, j.created_at, j.job_id
        ) as user_rank
        from public.conversation_memory_rebuild_jobs j
       where (
         (j.status in ('pending', 'retry_wait') and j.next_attempt_at <= now()) or
         (j.status = 'running' and j.lease_until <= now())
       )
    ), candidates as (
      select j.job_id
        from public.conversation_memory_rebuild_jobs j
        join ranked r on r.job_id = j.job_id and r.user_rank = 1
       order by j.next_attempt_at, j.created_at, j.job_id
       for update of j skip locked
       limit p_limit
    )
    update public.conversation_memory_rebuild_jobs j
       set status = 'running', attempts = j.attempts + 1,
           lease_owner = p_lease_owner,
           lease_until = now() + make_interval(secs => p_lease_seconds),
           updated_at = now(), last_error_code = null
      from candidates c
     where j.job_id = c.job_id
    returning j.*;
end;
$$;

create or replace function public.complete_memory_rebuild_job(
  p_job_id uuid,
  p_lease_owner text
) returns setof public.conversation_memory_rebuild_jobs
language plpgsql security definer
set search_path = public, pg_temp
as $$
begin
  return query
    update public.conversation_memory_rebuild_jobs j
       set status = 'succeeded', lease_owner = null, lease_until = null,
           completed_at = now(), updated_at = now()
     where j.job_id = p_job_id and j.status = 'running'
       and j.lease_owner = p_lease_owner and j.lease_until > now()
    returning j.*;
  if not found then
    raise exception using errcode = '40001',
      message = 'memory_job_lease_conflict';
  end if;
end;
$$;

create or replace function public.fail_memory_rebuild_job(
  p_job_id uuid,
  p_lease_owner text,
  p_error_code text,
  p_retryable boolean,
  p_max_attempts integer default 3,
  p_retry_delay_seconds integer default 30
) returns setof public.conversation_memory_rebuild_jobs
language plpgsql security definer
set search_path = public, pg_temp
as $$
begin
  if coalesce(char_length(p_error_code), 0) not between 1 and 64 or
     p_max_attempts not between 1 and 10 or
     p_retry_delay_seconds not between 1 and 86400 then
    raise exception using errcode = '22023',
      message = 'memory_job_failure_invalid_input';
  end if;
  return query
    update public.conversation_memory_rebuild_jobs j
       set status = case
             when p_retryable and j.attempts < p_max_attempts
               then 'retry_wait' else 'dead_letter'
           end,
           next_attempt_at = case
             when p_retryable and j.attempts < p_max_attempts
               then now() + make_interval(secs => p_retry_delay_seconds)
             else j.next_attempt_at
           end,
           lease_owner = null, lease_until = null,
           last_error_code = p_error_code, updated_at = now(),
           completed_at = case
             when p_retryable and j.attempts < p_max_attempts then null else now()
           end
     where j.job_id = p_job_id and j.status = 'running'
       and j.lease_owner = p_lease_owner and j.lease_until > now()
    returning j.*;
  if not found then
    raise exception using errcode = '40001',
      message = 'memory_job_lease_conflict';
  end if;
end;
$$;

create or replace function public.purge_expired_memory_checkpoints(
  p_keep_count integer default 5,
  p_max_age_days integer default 30,
  p_limit integer default 500
) returns integer
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_deleted integer;
begin
  if p_keep_count not between 1 and 100 or p_max_age_days not between 1 and 3650
     or p_limit not between 1 and 5000 then
    raise exception using errcode = '22023',
      message = 'memory_purge_invalid_input';
  end if;
  with ranked as (
    select m.memory_id,
           row_number() over (
             partition by m.conversation_id order by m.memory_version desc
           ) as newest_rank
      from public.conversation_memories m
     where m.status <> 'active'
  ), doomed as (
    select r.memory_id
      from ranked r
      join public.conversation_memories m on m.memory_id = r.memory_id
     where r.newest_rank > p_keep_count
       and m.created_at < now() - make_interval(days => p_max_age_days)
       and not exists (
         select 1 from public.conversation_memory_rebuild_jobs j
          where j.base_memory_id = m.memory_id
            and j.status in ('pending', 'running', 'retry_wait')
       )
     order by m.created_at
     limit p_limit
  )
  delete from public.conversation_memories m
   using doomed d
   where m.memory_id = d.memory_id;
  get diagnostics v_deleted = row_count;
  return v_deleted;
end;
$$;

revoke all on table public.conversation_memory_invalidations
  from public, anon, authenticated;
revoke all on table public.conversation_memory_rebuild_jobs
  from public, anon, authenticated;
revoke execute on function public.upsert_feedback(
  uuid,uuid,uuid,text,text[],text,integer,timestamptz
) from service_role;

revoke all on function public.write_owned_conversation_memory_v2(
  uuid,uuid,uuid,text,text,text,text,bigint,bigint,text,integer,integer,
  uuid,integer,bigint,jsonb
) from public, anon, authenticated;
revoke all on function public.invalidate_memory_source_and_enqueue_rebuild(
  uuid,uuid,uuid,text,text,text,text
) from public, anon, authenticated;
revoke all on function public.enqueue_stale_memory_rebuild(
  uuid,uuid,uuid,integer,text,text,text,text
) from public, anon, authenticated;
revoke all on function public.upsert_feedback_and_invalidate_memory(
  uuid,uuid,uuid,text,text[],text,integer,timestamptz,uuid,text,text,text
) from public, anon, authenticated;
revoke all on function public.claim_memory_rebuild_jobs(text,integer,integer)
  from public, anon, authenticated;
revoke all on function public.complete_memory_rebuild_job(uuid,text)
  from public, anon, authenticated;
revoke all on function public.fail_memory_rebuild_job(
  uuid,text,text,boolean,integer,integer
) from public, anon, authenticated;
revoke all on function public.purge_expired_memory_checkpoints(
  integer,integer,integer
) from public, anon, authenticated;

grant execute on function public.write_owned_conversation_memory_v2(
  uuid,uuid,uuid,text,text,text,text,bigint,bigint,text,integer,integer,
  uuid,integer,bigint,jsonb
) to service_role;
grant execute on function public.invalidate_memory_source_and_enqueue_rebuild(
  uuid,uuid,uuid,text,text,text,text
) to service_role;
grant execute on function public.enqueue_stale_memory_rebuild(
  uuid,uuid,uuid,integer,text,text,text,text
) to service_role;
grant execute on function public.upsert_feedback_and_invalidate_memory(
  uuid,uuid,uuid,text,text[],text,integer,timestamptz,uuid,text,text,text
) to service_role;
grant execute on function public.claim_memory_rebuild_jobs(text,integer,integer)
  to service_role;
grant execute on function public.complete_memory_rebuild_job(uuid,text)
  to service_role;
grant execute on function public.fail_memory_rebuild_job(
  uuid,text,text,boolean,integer,integer
) to service_role;
grant execute on function public.purge_expired_memory_checkpoints(
  integer,integer,integer
) to service_role;

commit;
