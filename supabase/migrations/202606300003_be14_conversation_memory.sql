begin;

alter table public.messages
  add column if not exists sequence_number bigint;

with numbered as (
  select
    message_id,
    row_number() over (
      partition by conversation_id
      order by created_at asc, message_id asc
    ) as sequence_number
  from public.messages
)
update public.messages m
   set sequence_number = numbered.sequence_number
  from numbered
 where m.message_id = numbered.message_id
   and m.sequence_number is null;

alter table public.messages
  alter column sequence_number set not null;

create unique index if not exists messages_conversation_sequence_uidx
  on public.messages (conversation_id, sequence_number);

create table if not exists public.conversation_memories (
  memory_id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null,
  user_id uuid not null references auth.users(id) on delete cascade,
  memory_version integer not null check (memory_version > 0),
  compactor_version text not null,
  source_corpus_fingerprint text not null,
  covered_from_sequence bigint not null check (covered_from_sequence > 0),
  covered_until_sequence bigint not null check (covered_until_sequence >= covered_from_sequence),
  memory_ciphertext text not null check (memory_ciphertext <> ''),
  memory_key_version integer not null check (memory_key_version > 0),
  memory_token_count integer not null check (memory_token_count >= 0),
  status text not null check (status in ('active', 'superseded', 'disputed', 'failed')),
  created_at timestamptz not null default now(),
  constraint conversation_memories_conversation_owner_fk
    foreign key (conversation_id, user_id)
    references public.conversations(conversation_id, user_id) on delete cascade,
  constraint conversation_memories_version_unique unique (conversation_id, memory_version)
);

create table if not exists public.conversation_memory_links (
  memory_id uuid not null references public.conversation_memories(memory_id) on delete cascade,
  source_message_id uuid not null,
  relation text not null check (
    relation in ('fact', 'verified_answer', 'constraint', 'open_question')
  ),
  primary key (memory_id, source_message_id, relation),
  constraint conversation_memory_links_message_fk
    foreign key (source_message_id)
    references public.messages(message_id) on delete cascade
);

create unique index if not exists conversation_memories_one_active_uidx
  on public.conversation_memories (conversation_id)
  where status = 'active';
create index if not exists conversation_memories_owner_idx
  on public.conversation_memories (user_id, conversation_id, status, created_at desc);

alter table public.conversation_memories enable row level security;
alter table public.conversation_memories force row level security;
alter table public.conversation_memory_links enable row level security;
alter table public.conversation_memory_links force row level security;

drop policy if exists conversation_memories_owner_all on public.conversation_memories;
create policy conversation_memories_owner_all on public.conversation_memories
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists conversation_memory_links_owner_all on public.conversation_memory_links;
create policy conversation_memory_links_owner_all on public.conversation_memory_links
  for all using (
    exists (
      select 1 from public.conversation_memories m
       where m.memory_id = conversation_memory_links.memory_id
         and m.user_id = auth.uid()
    )
  ) with check (
    exists (
      select 1 from public.conversation_memories m
       where m.memory_id = conversation_memory_links.memory_id
         and m.user_id = auth.uid()
    )
  );

drop function if exists public.create_conversation_with_first_message(
  uuid,text,uuid,uuid,text,integer,text,timestamptz
);

create function public.create_conversation_with_first_message(
  p_user_id uuid,
  p_idempotency_key text,
  p_request_id uuid,
  p_message_id uuid,
  p_content_ciphertext text,
  p_content_key_version integer,
  p_title text default null,
  p_content_expires_at timestamptz default null
) returns table(conversation_id uuid, message_id uuid)
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_conversation_id uuid;
  v_message_id uuid;
begin
  if p_user_id is null or p_content_ciphertext = '' or
     char_length(p_idempotency_key) not between 1 and 128 then
    raise exception 'invalid conversation input';
  end if;
  perform pg_advisory_xact_lock(hashtextextended(p_user_id::text, 0));
  select i.conversation_id, i.message_id
    into v_conversation_id, v_message_id
    from public.chat_idempotency i
    where i.user_id = p_user_id and i.idempotency_key = p_idempotency_key
    for update;
  if found then
    return query select v_conversation_id, v_message_id;
    return;
  end if;
  if (
    select count(*) from public.conversations c
    where c.user_id = p_user_id and c.deleted_at is null
  ) >= 100 then
    raise exception 'active conversation limit reached';
  end if;
  insert into public.conversations(user_id, title)
    values (p_user_id, p_title) returning conversations.conversation_id into v_conversation_id;
  insert into public.messages(
    message_id, conversation_id, user_id, request_id, role, content_ciphertext,
    content_key_version, status, sequence_number, content_expires_at
  ) values (
    p_message_id, v_conversation_id, p_user_id, p_request_id, 'user',
    p_content_ciphertext, p_content_key_version, 'submitted', 1, p_content_expires_at
  );
  insert into public.chat_idempotency(user_id, idempotency_key, conversation_id, message_id)
    values (p_user_id, p_idempotency_key, v_conversation_id, p_message_id);
  return query select v_conversation_id, p_message_id;
exception when unique_violation then
  select i.conversation_id, i.message_id
    into v_conversation_id, v_message_id
    from public.chat_idempotency i
    where i.user_id = p_user_id and i.idempotency_key = p_idempotency_key;
  if not found then raise; end if;
  return query select v_conversation_id, v_message_id;
end;
$$;

create or replace function public.append_owned_message(
  p_user_id uuid,
  p_conversation_id uuid,
  p_message_id uuid,
  p_request_id uuid,
  p_role text,
  p_content_ciphertext text,
  p_content_key_version integer,
  p_status text,
  p_model_id text default null,
  p_task_role text default null,
  p_source_verdict text default null,
  p_citation_ids jsonb default '[]'::jsonb,
  p_content_expires_at timestamptz default null
) returns setof public.messages
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_sequence_number bigint;
begin
  if not exists (
    select 1 from public.conversations c
    where c.conversation_id = p_conversation_id
      and c.user_id = p_user_id and c.deleted_at is null
  ) then raise exception 'conversation not found'; end if;
  perform pg_advisory_xact_lock(hashtextextended(p_conversation_id::text, 0));
  select coalesce(max(m.sequence_number), 0) + 1
    into v_sequence_number
    from public.messages m
   where m.conversation_id = p_conversation_id;
  return query
    insert into public.messages(
      message_id, conversation_id, user_id, request_id, role, content_ciphertext,
      content_key_version, status, model_id, task_role, source_verdict,
      citation_ids, sequence_number, content_expires_at
    ) values (
      p_message_id, p_conversation_id, p_user_id, p_request_id, p_role,
      p_content_ciphertext, p_content_key_version, p_status, p_model_id,
      p_task_role, p_source_verdict, p_citation_ids, v_sequence_number,
      p_content_expires_at
    ) returning *;
  update public.conversations set updated_at = now()
    where conversation_id = p_conversation_id and user_id = p_user_id;
end;
$$;

drop function if exists public.begin_owned_ask(
  uuid,uuid,boolean,text,uuid,uuid,text,integer,text,timestamptz
);

create function public.begin_owned_ask(
  p_user_id uuid,
  p_conversation_id uuid,
  p_create_conversation boolean,
  p_idempotency_key text,
  p_request_id uuid,
  p_message_id uuid,
  p_content_ciphertext text,
  p_content_key_version integer,
  p_title text default null,
  p_content_expires_at timestamptz default null
) returns table(conversation_id uuid, message_id uuid, request_id uuid, created boolean, sequence_number bigint)
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_conversation_id uuid;
  v_message_id uuid;
  v_request_id uuid;
  v_sequence_number bigint;
begin
  if p_user_id is null or p_conversation_id is null or p_content_ciphertext = '' or
     char_length(p_idempotency_key) not between 1 and 128 then
    raise exception 'invalid ask input';
  end if;
  perform pg_advisory_xact_lock(hashtextextended(p_user_id::text, 0));
  select i.conversation_id, i.message_id, m.request_id, m.sequence_number
    into v_conversation_id, v_message_id, v_request_id, v_sequence_number
    from public.chat_idempotency i
    join public.messages m on m.message_id = i.message_id and m.user_id = i.user_id
   where i.user_id = p_user_id and i.idempotency_key = p_idempotency_key;
  if found then
    return query select v_conversation_id, v_message_id, v_request_id, false, v_sequence_number;
    return;
  end if;
  if p_create_conversation then
    if (
      select count(*) from public.conversations c
       where c.user_id = p_user_id and c.deleted_at is null
    ) >= 100 then raise exception 'active conversation limit reached'; end if;
    insert into public.conversations(conversation_id, user_id, title)
      values (p_conversation_id, p_user_id, p_title)
      returning conversations.conversation_id into v_conversation_id;
    v_sequence_number := 1;
  else
    select c.conversation_id into v_conversation_id
      from public.conversations c
     where c.conversation_id = p_conversation_id
       and c.user_id = p_user_id and c.deleted_at is null;
    if not found then raise exception 'conversation not found'; end if;
    perform pg_advisory_xact_lock(hashtextextended(v_conversation_id::text, 0));
    select coalesce(max(m.sequence_number), 0) + 1
      into v_sequence_number
      from public.messages m
     where m.conversation_id = v_conversation_id;
  end if;
  insert into public.messages(
    message_id, conversation_id, user_id, request_id, role, content_ciphertext,
    content_key_version, status, sequence_number, content_expires_at
  ) values (
    p_message_id, v_conversation_id, p_user_id, p_request_id, 'user',
    p_content_ciphertext, p_content_key_version, 'submitted', v_sequence_number,
    p_content_expires_at
  );
  insert into public.chat_idempotency(user_id, idempotency_key, conversation_id, message_id)
    values (p_user_id, p_idempotency_key, v_conversation_id, p_message_id);
  update public.conversations set updated_at = now()
   where conversations.conversation_id = v_conversation_id;
  return query select v_conversation_id, p_message_id, p_request_id, true, v_sequence_number;
end;
$$;

revoke all on function public.create_conversation_with_first_message(
  uuid,text,uuid,uuid,text,integer,text,timestamptz
) from public, anon, authenticated;
revoke all on function public.append_owned_message(
  uuid,uuid,uuid,uuid,text,text,integer,text,text,text,text,jsonb,timestamptz
) from public, anon, authenticated;
revoke all on function public.begin_owned_ask(
  uuid,uuid,boolean,text,uuid,uuid,text,integer,text,timestamptz
) from public, anon, authenticated;

grant execute on function public.create_conversation_with_first_message(
  uuid,text,uuid,uuid,text,integer,text,timestamptz
) to service_role;
grant execute on function public.append_owned_message(
  uuid,uuid,uuid,uuid,text,text,integer,text,text,text,text,jsonb,timestamptz
) to service_role;
grant execute on function public.begin_owned_ask(
  uuid,uuid,boolean,text,uuid,uuid,text,integer,text,timestamptz
) to service_role;

commit;
