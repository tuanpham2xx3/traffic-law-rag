begin;

alter table public.feedback
  drop constraint if exists feedback_user_id_message_id_key;

alter table public.feedback
  add constraint feedback_user_id_message_id_key unique (user_id, message_id);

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
    on conflict (user_id, message_id) do nothing
    returning *;
  if not found then
    raise exception using errcode = '23505',
      message = 'feedback_already_submitted';
  end if;
end;
$$;

revoke all on function public.upsert_feedback(
  uuid,uuid,uuid,text,text[],text,integer,timestamptz
) from public, anon, authenticated;

grant execute on function public.upsert_feedback(
  uuid,uuid,uuid,text,text[],text,integer,timestamptz
) to service_role;

commit;
