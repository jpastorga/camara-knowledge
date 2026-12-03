-- Clients may create user messages only. Generated answers are written by the
-- server after authentication; existing ownership and membership RLS still apply.
revoke update on public.ck_messages from authenticated;
create policy ck_message_user_insert on public.ck_messages
 as restrictive for insert to authenticated with check (role = 'user');

-- Invoker security is intentional: only the privileged server role can execute
-- this function. Recheck ownership and current membership inside the insert.
create function public.ck_store_assistant_message(
 p_user uuid, p_conversation uuid, p_content text, p_sources jsonb, p_usage jsonb
) returns void language plpgsql security invoker set search_path = '' as $$
begin
 insert into public.ck_messages(conversation_id, role, content, sources, usage)
 select c.id, 'assistant', p_content, p_sources, p_usage
 from public.ck_conversations c
 where c.id = p_conversation and c.user_id = p_user
 and exists (select 1 from public.ck_members m where m.user_id = p_user);
 if not found then raise exception 'unauthorized'; end if;
end;
$$;
revoke all on function public.ck_store_assistant_message(uuid, uuid, text, jsonb, jsonb)
 from public, anon, authenticated;
grant execute on function public.ck_store_assistant_message(uuid, uuid, text, jsonb, jsonb)
 to service_role;
