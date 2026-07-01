\set ON_ERROR_STOP on

-- BE-11/12A/14/15 live Supabase post-migration verification.
-- This file is read-only: it checks tables, RLS, policies, and RPC functions.

do $$
declare
  missing text[];
begin
  with expected(name) as (
    values
      ('profiles'),
      ('conversations'),
      ('messages'),
      ('chat_idempotency'),
      ('interaction_usage'),
      ('feedback'),
      ('conversation_memories'),
      ('conversation_memory_links'),
      ('conversation_memory_invalidations'),
      ('conversation_memory_rebuild_jobs'),
      ('pending_clarifications'),
      ('clarification_slot_sources')
  )
  select array_agg(expected.name order by expected.name)
  into missing
  from expected
  left join pg_class c
    on c.relname = expected.name
   and c.relkind in ('r', 'p')
  left join pg_namespace n
    on n.oid = c.relnamespace
   and n.nspname = 'public'
  where c.oid is null;

  if missing is not null then
    raise exception 'missing expected BE live tables: %', missing;
  end if;
end $$;

do $$
declare
  disabled text[];
begin
  with expected(name) as (
    values
      ('profiles'),
      ('conversations'),
      ('messages'),
      ('chat_idempotency'),
      ('interaction_usage'),
      ('feedback'),
      ('conversation_memories'),
      ('conversation_memory_links'),
      ('conversation_memory_invalidations'),
      ('conversation_memory_rebuild_jobs'),
      ('pending_clarifications'),
      ('clarification_slot_sources')
  )
  select array_agg(expected.name order by expected.name)
  into disabled
  from expected
  join pg_class c
    on c.relname = expected.name
   and c.relkind in ('r', 'p')
  join pg_namespace n
    on n.oid = c.relnamespace
   and n.nspname = 'public'
  where c.relrowsecurity is not true;

  if disabled is not null then
    raise exception 'RLS is not enabled on expected BE live tables: %', disabled;
  end if;
end $$;

do $$
declare
  missing text[];
begin
  with expected(name) as (
    values
      ('create_conversation_with_first_message'),
      ('append_owned_message'),
      ('begin_owned_ask'),
      ('tombstone_owned_conversation'),
      ('record_interaction_usage'),
      ('upsert_feedback'),
      ('summary_report'),
      ('replace_active_conversation_memory'),
      ('dispute_memory_for_message'),
      ('write_owned_conversation_memory'),
      ('mark_conversation_memories_disputed_by_message'),
      ('write_owned_conversation_memory_v2'),
      ('invalidate_memory_source_and_enqueue_rebuild'),
      ('enqueue_stale_memory_rebuild'),
      ('upsert_feedback_and_invalidate_memory'),
      ('claim_memory_rebuild_jobs'),
      ('complete_memory_rebuild_job'),
      ('fail_memory_rebuild_job'),
      ('purge_expired_memory_checkpoints'),
      ('create_pending_clarification'),
      ('answer_pending_clarification'),
      ('complete_pending_clarification'),
      ('cancel_pending_clarification'),
      ('expire_pending_clarifications')
  )
  select array_agg(expected.name order by expected.name)
  into missing
  from expected
  left join pg_proc p
    on p.proname = expected.name
  left join pg_namespace n
    on n.oid = p.pronamespace
   and n.nspname = 'public'
  where p.oid is null;

  if missing is not null then
    raise exception 'missing expected BE live RPC functions: %', missing;
  end if;
end $$;

do $$
declare
  missing text[];
begin
  with expected(name) as (
    values
      ('profiles_owner_all'),
      ('conversations_owner_all'),
      ('messages_owner_all'),
      ('chat_idempotency_owner_all'),
      ('interaction_usage_owner_select'),
      ('feedback_owner_select'),
      ('conversation_memories_owner_all'),
      ('conversation_memory_links_owner_all'),
      ('conversation_memory_invalidations_owner_all'),
      ('conversation_memory_rebuild_jobs_owner_all'),
      ('pending_clarifications_owner_all'),
      ('clarification_slot_sources_owner_select')
  )
  select array_agg(expected.name order by expected.name)
  into missing
  from expected
  left join pg_policies p
    on p.schemaname = 'public'
   and p.policyname = expected.name
  where p.policyname is null;

  if missing is not null then
    raise exception 'missing expected BE live RLS policies: %', missing;
  end if;
end $$;

select 'be_live_migration_verify_ok' as status;
