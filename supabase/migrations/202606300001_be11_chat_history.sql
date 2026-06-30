begin;

create table if not exists public.profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);

create table if not exists public.conversations (
  conversation_id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  title text check (title is null or char_length(title) between 1 and 160),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  deleted_at timestamptz
);

alter table public.conversations
  add constraint conversations_id_owner_unique unique (conversation_id, user_id);

create table if not exists public.messages (
  message_id uuid primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  conversation_id uuid not null,
  request_id uuid,
  role text not null check (role in ('user', 'assistant')),
  content_ciphertext text not null check (content_ciphertext <> ''),
  content_key_version integer not null check (content_key_version > 0),
  status text not null,
  model_id text,
  task_role text,
  source_verdict text,
  citation_ids jsonb not null default '[]'::jsonb check (jsonb_typeof(citation_ids) = 'array'),
  created_at timestamptz not null default now(),
  content_expires_at timestamptz,
  constraint messages_conversation_owner_fk
    foreign key (conversation_id, user_id)
    references public.conversations(conversation_id, user_id) on delete cascade,
  constraint messages_id_owner_unique unique (message_id, user_id)
);

create table if not exists public.chat_idempotency (
  user_id uuid not null references auth.users(id) on delete cascade,
  idempotency_key text not null check (char_length(idempotency_key) between 1 and 128),
  conversation_id uuid not null,
  message_id uuid not null,
  created_at timestamptz not null default now(),
  primary key (user_id, idempotency_key),
  constraint chat_idempotency_conversation_owner_fk
    foreign key (conversation_id, user_id)
    references public.conversations(conversation_id, user_id) on delete cascade,
  constraint chat_idempotency_message_owner_fk
    foreign key (message_id, user_id)
    references public.messages(message_id, user_id) on delete cascade
);

create index if not exists conversations_owner_updated_idx
  on public.conversations (user_id, updated_at desc) where deleted_at is null;
create index if not exists messages_conversation_created_idx
  on public.messages (conversation_id, created_at, message_id);
create unique index if not exists messages_owner_request_uidx
  on public.messages (user_id, request_id) where request_id is not null;
create index if not exists messages_expiry_idx
  on public.messages (content_expires_at) where content_expires_at is not null;

alter table public.profiles enable row level security;
alter table public.profiles force row level security;
alter table public.conversations enable row level security;
alter table public.conversations force row level security;
alter table public.messages enable row level security;
alter table public.messages force row level security;
alter table public.chat_idempotency enable row level security;
alter table public.chat_idempotency force row level security;

create policy profiles_owner_all on public.profiles
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy conversations_owner_all on public.conversations
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy messages_owner_all on public.messages
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy chat_idempotency_owner_all on public.chat_idempotency
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create or replace function public.create_conversation_with_first_message(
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
  -- Serialize first-message creation per owner. This makes idempotent retries
  -- deterministic and closes the race around the active-conversation bound.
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
    content_key_version, status, content_expires_at
  ) values (
    p_message_id, v_conversation_id, p_user_id, p_request_id, 'user',
    p_content_ciphertext, p_content_key_version, 'submitted', p_content_expires_at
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
begin
  if not exists (
    select 1 from public.conversations c
    where c.conversation_id = p_conversation_id
      and c.user_id = p_user_id and c.deleted_at is null
  ) then raise exception 'conversation not found'; end if;
  return query
    insert into public.messages(
      message_id, conversation_id, user_id, request_id, role, content_ciphertext,
      content_key_version, status, model_id, task_role, source_verdict,
      citation_ids, content_expires_at
    ) values (
      p_message_id, p_conversation_id, p_user_id, p_request_id, p_role,
      p_content_ciphertext, p_content_key_version, p_status, p_model_id,
      p_task_role, p_source_verdict, p_citation_ids, p_content_expires_at
    ) returning *;
  update public.conversations set updated_at = now()
    where conversation_id = p_conversation_id and user_id = p_user_id;
end;
$$;

create or replace function public.begin_owned_ask(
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
) returns table(conversation_id uuid, message_id uuid, request_id uuid, created boolean)
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_conversation_id uuid;
  v_message_id uuid;
  v_request_id uuid;
begin
  if p_user_id is null or p_conversation_id is null or p_content_ciphertext = '' or
     char_length(p_idempotency_key) not between 1 and 128 then
    raise exception 'invalid ask input';
  end if;
  perform pg_advisory_xact_lock(hashtextextended(p_user_id::text, 0));
  select i.conversation_id, i.message_id, m.request_id
    into v_conversation_id, v_message_id, v_request_id
    from public.chat_idempotency i
    join public.messages m on m.message_id = i.message_id and m.user_id = i.user_id
   where i.user_id = p_user_id and i.idempotency_key = p_idempotency_key;
  if found then
    return query select v_conversation_id, v_message_id, v_request_id, false;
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
  else
    select c.conversation_id into v_conversation_id
      from public.conversations c
     where c.conversation_id = p_conversation_id
       and c.user_id = p_user_id and c.deleted_at is null;
    if not found then raise exception 'conversation not found'; end if;
  end if;
  insert into public.messages(
    message_id, conversation_id, user_id, request_id, role, content_ciphertext,
    content_key_version, status, content_expires_at
  ) values (
    p_message_id, v_conversation_id, p_user_id, p_request_id, 'user',
    p_content_ciphertext, p_content_key_version, 'submitted', p_content_expires_at
  );
  insert into public.chat_idempotency(user_id, idempotency_key, conversation_id, message_id)
    values (p_user_id, p_idempotency_key, v_conversation_id, p_message_id);
  update public.conversations set updated_at = now()
   where conversations.conversation_id = v_conversation_id;
  return query select v_conversation_id, p_message_id, p_request_id, true;
end;
$$;

create or replace function public.tombstone_owned_conversation(
  p_user_id uuid, p_conversation_id uuid
) returns boolean
language sql security definer
set search_path = public, pg_temp
as $$
  update public.conversations
     set deleted_at = coalesce(deleted_at, now())
   where conversation_id = p_conversation_id and user_id = p_user_id
     and deleted_at is null
  returning true;
$$;

revoke all on function public.create_conversation_with_first_message(
  uuid,text,uuid,uuid,text,integer,text,timestamptz
) from public, anon, authenticated;
revoke all on function public.append_owned_message(
  uuid,uuid,uuid,uuid,text,text,integer,text,text,text,text,jsonb,timestamptz
) from public, anon, authenticated;
revoke all on function public.tombstone_owned_conversation(uuid,uuid)
  from public, anon, authenticated;
grant execute on function public.create_conversation_with_first_message(
  uuid,text,uuid,uuid,text,integer,text,timestamptz
) to service_role;
grant execute on function public.append_owned_message(
  uuid,uuid,uuid,uuid,text,text,integer,text,text,text,text,jsonb,timestamptz
) to service_role;
revoke all on function public.begin_owned_ask(
  uuid,uuid,boolean,text,uuid,uuid,text,integer,text,timestamptz
) from public, anon, authenticated;
grant execute on function public.begin_owned_ask(
  uuid,uuid,boolean,text,uuid,uuid,text,integer,text,timestamptz
) to service_role;
grant execute on function public.tombstone_owned_conversation(uuid,uuid)
  to service_role;

commit;
