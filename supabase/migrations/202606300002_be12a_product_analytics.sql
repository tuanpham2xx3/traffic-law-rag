begin;

-- BE-11 compatibility hardening: user and assistant messages may share the
-- same request_id, and the backend repository calls append_owned_message
-- without the removed p_create_conversation parameter.
drop index if exists public.messages_owner_request_uidx;
create index if not exists messages_owner_request_idx
  on public.messages (user_id, request_id) where request_id is not null;
create unique index if not exists messages_owner_request_role_uidx
  on public.messages (user_id, request_id, role) where request_id is not null;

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
  if p_role not in ('user', 'assistant') or p_content_ciphertext = '' then
    raise exception 'invalid message input';
  end if;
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

create table if not exists public.interaction_usage (
  interaction_id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  conversation_id uuid not null,
  request_id uuid not null unique,
  model_id text not null,
  response_status text not null check (response_status in ('completed','refused','failed','expired','cancelled','rejected')),
  prompt_tokens integer not null default 0 check (prompt_tokens >= 0),
  output_tokens integer not null default 0 check (output_tokens >= 0),
  cached_tokens integer not null default 0 check (cached_tokens >= 0),
  total_tokens integer not null default 0 check (total_tokens >= 0),
  thought_tokens integer not null default 0 check (thought_tokens >= 0),
  provider_attempts integer not null default 0 check (provider_attempts >= 0),
  task_role text not null,
  quota_scope text,
  quota_used integer check (quota_used is null or quota_used >= 0),
  quota_limit integer check (quota_limit is null or quota_limit >= 0),
  estimated_cost numeric check (estimated_cost is null or estimated_cost >= 0),
  latency_ms integer check (latency_ms is null or latency_ms >= 0),
  cache_hit boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint interaction_usage_conversation_owner_fk
    foreign key (conversation_id, user_id)
    references public.conversations(conversation_id, user_id) on delete cascade
);

create table if not exists public.feedback (
  feedback_id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  message_id uuid not null,
  request_id uuid not null,
  rating text not null check (rating in ('like', 'dislike')),
  categories text[] not null default '{}'::text[]
    check (categories <@ array['incorrect','outdated_law','wrong_citation','unclear','irrelevant','helpful']::text[]),
  comment_ciphertext text,
  comment_key_version integer check (comment_key_version is null or comment_key_version > 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  content_expires_at timestamptz,
  constraint feedback_message_owner_fk
    foreign key (message_id, user_id)
    references public.messages(message_id, user_id) on delete cascade,
  unique (user_id, message_id)
);

create index if not exists interaction_usage_owner_created_idx
  on public.interaction_usage (user_id, created_at desc);
create index if not exists interaction_usage_model_role_created_idx
  on public.interaction_usage (model_id, task_role, created_at desc);
create index if not exists feedback_owner_updated_idx
  on public.feedback (user_id, updated_at desc);
create index if not exists feedback_request_idx
  on public.feedback (request_id);

alter table public.interaction_usage enable row level security;
alter table public.interaction_usage force row level security;
alter table public.feedback enable row level security;
alter table public.feedback force row level security;

create policy interaction_usage_owner_select on public.interaction_usage
  for select using (auth.uid() = user_id);
create policy feedback_owner_select on public.feedback
  for select using (auth.uid() = user_id);

create or replace function public.record_interaction_usage(
  p_user_id uuid,
  p_conversation_id uuid,
  p_request_id uuid,
  p_model_id text,
  p_response_status text,
  p_prompt_tokens integer default 0,
  p_output_tokens integer default 0,
  p_cached_tokens integer default 0,
  p_total_tokens integer default 0,
  p_thought_tokens integer default 0,
  p_provider_attempts integer default 0,
  p_task_role text default 'rag',
  p_quota_scope text default null,
  p_quota_used integer default null,
  p_quota_limit integer default null,
  p_estimated_cost numeric default null,
  p_latency_ms integer default null,
  p_cache_hit boolean default false
) returns setof public.interaction_usage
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
    insert into public.interaction_usage(
      user_id, conversation_id, request_id, model_id, response_status,
      prompt_tokens, output_tokens, cached_tokens, total_tokens, thought_tokens,
      provider_attempts, task_role, quota_scope, quota_used, quota_limit,
      estimated_cost, latency_ms, cache_hit
    ) values (
      p_user_id, p_conversation_id, p_request_id, coalesce(nullif(p_model_id, ''), 'unknown'),
      p_response_status, greatest(coalesce(p_prompt_tokens, 0), 0),
      greatest(coalesce(p_output_tokens, 0), 0),
      greatest(coalesce(p_cached_tokens, 0), 0),
      greatest(coalesce(p_total_tokens, 0), 0),
      greatest(coalesce(p_thought_tokens, 0), 0),
      greatest(coalesce(p_provider_attempts, 0), 0),
      coalesce(nullif(p_task_role, ''), 'rag'), p_quota_scope,
      case when p_quota_used is null then null else greatest(p_quota_used, 0) end,
      case when p_quota_limit is null then null else greatest(p_quota_limit, 0) end,
      p_estimated_cost, p_latency_ms, coalesce(p_cache_hit, false)
    )
    on conflict (request_id) do update set
      response_status = excluded.response_status,
      prompt_tokens = excluded.prompt_tokens,
      output_tokens = excluded.output_tokens,
      cached_tokens = excluded.cached_tokens,
      total_tokens = excluded.total_tokens,
      thought_tokens = excluded.thought_tokens,
      provider_attempts = excluded.provider_attempts,
      task_role = excluded.task_role,
      quota_scope = excluded.quota_scope,
      quota_used = excluded.quota_used,
      quota_limit = excluded.quota_limit,
      estimated_cost = excluded.estimated_cost,
      latency_ms = excluded.latency_ms,
      cache_hit = excluded.cache_hit,
      updated_at = now()
    where public.interaction_usage.user_id = p_user_id
      and public.interaction_usage.conversation_id = p_conversation_id
    returning *;
end;
$$;

create or replace function public.upsert_feedback(
  p_user_id uuid,
  p_message_id uuid default null,
  p_request_id uuid default null,
  p_rating text default null,
  p_categories text[] default '{}'::text[],
  p_comment_ciphertext text default null,
  p_comment_key_version integer default null,
  p_content_expires_at timestamptz default null
) returns setof public.feedback
language plpgsql security definer
set search_path = public, pg_temp
as $$
declare
  v_message_id uuid;
  v_request_id uuid;
begin
  if p_rating not in ('like', 'dislike') then
    raise exception 'invalid feedback rating';
  end if;
  if p_categories is null or not (p_categories <@ array['incorrect','outdated_law','wrong_citation','unclear','irrelevant','helpful']::text[]) then
    raise exception 'invalid feedback categories';
  end if;
  if p_message_id is null and p_request_id is null then
    raise exception 'message or request required';
  end if;
  select m.message_id, m.request_id into v_message_id, v_request_id
    from public.messages m
    join public.conversations c on c.conversation_id = m.conversation_id and c.user_id = m.user_id
   where m.user_id = p_user_id
     and m.role = 'assistant'
     and c.deleted_at is null
     and (
       (p_message_id is not null and m.message_id = p_message_id)
       or (p_message_id is null and p_request_id is not null and m.request_id = p_request_id)
     )
   order by m.created_at desc
   limit 1;
  if not found then
    raise exception 'message not found';
  end if;
  return query
    insert into public.feedback(
      user_id, message_id, request_id, rating, categories, comment_ciphertext,
      comment_key_version, content_expires_at
    ) values (
      p_user_id, v_message_id, coalesce(v_request_id, p_request_id), p_rating,
      p_categories, p_comment_ciphertext, p_comment_key_version,
      p_content_expires_at
    )
    on conflict (user_id, message_id) do update set
      rating = excluded.rating,
      categories = excluded.categories,
      comment_ciphertext = excluded.comment_ciphertext,
      comment_key_version = excluded.comment_key_version,
      content_expires_at = excluded.content_expires_at,
      updated_at = now()
    returning *;
end;
$$;

create or replace function public.summary_report(
  p_since timestamptz default null,
  p_until timestamptz default null
) returns jsonb
language sql security definer
set search_path = public, pg_temp
as $$
  with usage_rows as (
    select *
      from public.interaction_usage
     where created_at >= coalesce(p_since, now() - interval '30 days')
       and created_at < coalesce(p_until, now())
  ), feedback_rows as (
    select *
      from public.feedback
     where updated_at >= coalesce(p_since, now() - interval '30 days')
       and updated_at < coalesce(p_until, now())
  )
  select jsonb_build_object(
    'active_askers', coalesce((select count(distinct user_id) from usage_rows), 0),
    'conversations', coalesce((select count(distinct conversation_id) from usage_rows), 0),
    'questions', coalesce((select count(*) from usage_rows), 0),
    'completed', coalesce((select count(*) from usage_rows where response_status = 'completed'), 0),
    'refused', coalesce((select count(*) from usage_rows where response_status = 'refused'), 0),
    'failed', coalesce((select count(*) from usage_rows where response_status = 'failed'), 0),
    'feedback_count', coalesce((select count(*) from feedback_rows), 0),
    'likes', coalesce((select count(*) from feedback_rows where rating = 'like'), 0),
    'dislikes', coalesce((select count(*) from feedback_rows where rating = 'dislike'), 0),
    'tokens', jsonb_build_object(
      'prompt', coalesce((select sum(prompt_tokens) from usage_rows), 0),
      'output', coalesce((select sum(output_tokens) from usage_rows), 0),
      'cached', coalesce((select sum(cached_tokens) from usage_rows), 0),
      'thought', coalesce((select sum(thought_tokens) from usage_rows), 0),
      'total', coalesce((select sum(total_tokens) from usage_rows), 0)
    ),
    'cache_hit_rate', coalesce((select avg(case when cache_hit then 1.0 else 0.0 end) from usage_rows), 0),
    'latency_p50_ms', coalesce((select percentile_cont(0.50) within group (order by latency_ms) from usage_rows where latency_ms is not null), 0),
    'latency_p95_ms', coalesce((select percentile_cont(0.95) within group (order by latency_ms) from usage_rows where latency_ms is not null), 0)
  );
$$;

revoke all on function public.append_owned_message(
  uuid,uuid,uuid,uuid,text,text,integer,text,text,text,text,jsonb,timestamptz
) from public, anon, authenticated;
revoke all on function public.record_interaction_usage(
  uuid,uuid,uuid,text,text,integer,integer,integer,integer,integer,integer,text,text,integer,integer,numeric,integer,boolean
) from public, anon, authenticated;
revoke all on function public.upsert_feedback(
  uuid,uuid,uuid,text,text[],text,integer,timestamptz
) from public, anon, authenticated;
revoke all on function public.summary_report(timestamptz,timestamptz)
  from public, anon, authenticated;

grant execute on function public.append_owned_message(
  uuid,uuid,uuid,uuid,text,text,integer,text,text,text,text,jsonb,timestamptz
) to service_role;
grant execute on function public.record_interaction_usage(
  uuid,uuid,uuid,text,text,integer,integer,integer,integer,integer,integer,text,text,integer,integer,numeric,integer,boolean
) to service_role;
grant execute on function public.upsert_feedback(
  uuid,uuid,uuid,text,text[],text,integer,timestamptz
) to service_role;
grant execute on function public.summary_report(timestamptz,timestamptz)
  to service_role;

commit;
