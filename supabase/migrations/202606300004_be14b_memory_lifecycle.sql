begin;

create or replace function public.replace_active_conversation_memory(
  p_user_id uuid,
  p_conversation_id uuid,
  p_memory_id uuid,
  p_expected_previous_version integer,
  p_compactor_version text,
  p_source_corpus_fingerprint text,
  p_covered_from_sequence bigint,
  p_covered_until_sequence bigint,
  p_memory_ciphertext text,
  p_memory_key_version integer,
  p_memory_token_count integer,
  p_links jsonb default '[]'::jsonb
) returns setof public.conversation_memories
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_previous public.conversation_memories%rowtype;
  v_next_version integer;
begin
  if p_user_id is null or p_conversation_id is null or p_memory_id is null or
     p_memory_ciphertext = '' or p_covered_from_sequence <= 0 or
     p_covered_until_sequence < p_covered_from_sequence then
    raise exception 'invalid memory input';
  end if;
  if not exists (
    select 1 from public.conversations c
     where c.conversation_id = p_conversation_id
       and c.user_id = p_user_id and c.deleted_at is null
  ) then
    raise exception 'conversation not found';
  end if;
  perform pg_advisory_xact_lock(hashtextextended(p_conversation_id::text, 0));
  select * into v_previous
    from public.conversation_memories m
   where m.conversation_id = p_conversation_id
     and m.user_id = p_user_id
     and m.status = 'active'
   for update;
  if found then
    if p_expected_previous_version is null or
       v_previous.memory_version <> p_expected_previous_version then
      raise exception 'memory version conflict';
    end if;
    if p_covered_from_sequence <> v_previous.covered_until_sequence + 1 then
      raise exception 'memory coverage gap';
    end if;
    update public.conversation_memories
       set status = 'superseded'
     where memory_id = v_previous.memory_id;
    v_next_version := v_previous.memory_version + 1;
  else
    if p_expected_previous_version is not null then
      raise exception 'memory version conflict';
    end if;
    if p_covered_from_sequence <> 1 then
      raise exception 'memory coverage gap';
    end if;
    v_next_version := 1;
  end if;

  return query
    insert into public.conversation_memories(
      memory_id, conversation_id, user_id, memory_version, compactor_version,
      source_corpus_fingerprint, covered_from_sequence, covered_until_sequence,
      memory_ciphertext, memory_key_version, memory_token_count, status
    ) values (
      p_memory_id, p_conversation_id, p_user_id, v_next_version,
      p_compactor_version, p_source_corpus_fingerprint, p_covered_from_sequence,
      p_covered_until_sequence, p_memory_ciphertext, p_memory_key_version,
      p_memory_token_count, 'active'
    )
    returning *;

  insert into public.conversation_memory_links(memory_id, source_message_id, relation)
  select
    p_memory_id,
    (item->>'source_message_id')::uuid,
    item->>'relation'
  from jsonb_array_elements(coalesce(p_links, '[]'::jsonb)) as item
  where item ? 'source_message_id'
    and item ? 'relation'
    and item->>'relation' in ('fact', 'verified_answer', 'constraint', 'open_question')
  on conflict do nothing;
end;
$$;

create or replace function public.dispute_memory_for_message(
  p_user_id uuid,
  p_message_id uuid
) returns integer
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_count integer := 0;
begin
  if p_user_id is null or p_message_id is null then
    raise exception 'invalid dispute input';
  end if;
  update public.conversation_memories m
     set status = 'disputed'
   where m.user_id = p_user_id
     and m.status = 'active'
     and exists (
       select 1
         from public.conversation_memory_links l
        where l.memory_id = m.memory_id
          and l.source_message_id = p_message_id
     );
  get diagnostics v_count = row_count;
  return v_count;
end;
$$;

create or replace function public.write_owned_conversation_memory(
  p_memory_id uuid,
  p_user_id uuid,
  p_conversation_id uuid,
  p_compactor_version text,
  p_source_corpus_fingerprint text,
  p_covered_from_sequence bigint,
  p_covered_until_sequence bigint,
  p_memory_ciphertext text,
  p_memory_key_version integer,
  p_memory_token_count integer,
  p_expected_previous_version integer default null,
  p_source_links jsonb default '[]'::jsonb
) returns setof public.conversation_memories
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_active_version integer;
begin
  select m.memory_version into v_active_version
    from public.conversation_memories m
   where m.user_id = p_user_id
     and m.conversation_id = p_conversation_id
     and m.status = 'active';
  return query
    select *
      from public.replace_active_conversation_memory(
        p_user_id,
        p_conversation_id,
        p_memory_id,
        coalesce(p_expected_previous_version, v_active_version),
        p_compactor_version,
        p_source_corpus_fingerprint,
        p_covered_from_sequence,
        p_covered_until_sequence,
        p_memory_ciphertext,
        p_memory_key_version,
        p_memory_token_count,
        p_source_links
      );
end;
$$;

create or replace function public.mark_conversation_memories_disputed_by_message(
  p_user_id uuid,
  p_source_message_id uuid
) returns integer
language sql security definer
set search_path = public, pg_temp
as $$
  select public.dispute_memory_for_message(p_user_id, p_source_message_id);
$$;

revoke all on function public.replace_active_conversation_memory(
  uuid,uuid,uuid,integer,text,text,bigint,bigint,text,integer,integer,jsonb
) from public, anon, authenticated;
revoke all on function public.dispute_memory_for_message(uuid,uuid)
  from public, anon, authenticated;
revoke all on function public.write_owned_conversation_memory(
  uuid,uuid,uuid,text,text,bigint,bigint,text,integer,integer,integer,jsonb
) from public, anon, authenticated;
revoke all on function public.mark_conversation_memories_disputed_by_message(uuid,uuid)
  from public, anon, authenticated;

grant execute on function public.replace_active_conversation_memory(
  uuid,uuid,uuid,integer,text,text,bigint,bigint,text,integer,integer,jsonb
) to service_role;
grant execute on function public.dispute_memory_for_message(uuid,uuid)
  to service_role;
grant execute on function public.write_owned_conversation_memory(
  uuid,uuid,uuid,text,text,bigint,bigint,text,integer,integer,integer,jsonb
) to service_role;
grant execute on function public.mark_conversation_memories_disputed_by_message(uuid,uuid)
  to service_role;

commit;
