-- Additive, namespaced schema. Apply transactionally through scripts/admin.py.
create extension if not exists vector with schema extensions;

create table public.ck_snapshots (
 id uuid primary key, label text not null, created_at timestamptz not null default now(),
 status text not null default 'building' check (status in ('building','complete','failed')),
 chunks_count integer not null default 0, avgdl double precision not null default 0,
 embedding_model text not null default 'gemini-embedding-001', embedding_dimensions integer not null default 768 check (embedding_dimensions=768),
 coverage jsonb not null default '{}', manifest jsonb not null default '{}'
);
create table public.ck_repositories (
 snapshot_id uuid references public.ck_snapshots on delete cascade, name text not null,
 sha text, tag text, license text, status text not null, details jsonb not null default '{}',
 primary key (snapshot_id,name)
);
create table public.ck_documents (
 id uuid primary key, snapshot_id uuid not null references public.ck_snapshots on delete cascade,
 repository text not null, api text not null, version text not null, experimental boolean not null default false,
 path text not null, sha text not null, hash text not null, source_url text not null, license text,
 unique(snapshot_id,repository,sha,path)
);
create table public.ck_chunks (
 id uuid primary key, snapshot_id uuid not null references public.ck_snapshots on delete cascade,
 document_id uuid not null references public.ck_documents on delete cascade,
 api text not null, version text not null, title text not null, content text not null,
 source_url text not null, embedding extensions.vector(768) not null,
 length integer not null check(length>0), metadata jsonb not null default '{}'
);
create index ck_chunks_filters on public.ck_chunks(snapshot_id,api,version);
create index ck_chunks_embedding on public.ck_chunks using hnsw (embedding extensions.vector_cosine_ops);
create table public.ck_postings (
 chunk_id uuid not null references public.ck_chunks on delete cascade,
 term text not null, tf integer not null check(tf>0), primary key(chunk_id,term)
);
create index ck_postings_term on public.ck_postings(term,chunk_id);
create table public.ck_terms (
 snapshot_id uuid references public.ck_snapshots on delete cascade,
 term text not null, df integer not null, primary key(snapshot_id,term)
);
create table public.ck_ingestion_runs (
 id uuid primary key default gen_random_uuid(), snapshot_id uuid references public.ck_snapshots on delete cascade,
 started_at timestamptz default now(), finished_at timestamptz, status text not null, report jsonb default '{}'
);
create table public.ck_conversations (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users on delete cascade,
 title text not null, created_at timestamptz not null default now()
);
create table public.ck_messages (
 id uuid primary key default gen_random_uuid(), conversation_id uuid not null references public.ck_conversations on delete cascade,
 role text not null check(role in ('user','assistant')), content text not null,
 sources jsonb not null default '[]', usage jsonb not null default '{}', created_at timestamptz default now()
);
create index ck_messages_conversation on public.ck_messages(conversation_id,created_at);
create table public.ck_usage (
 user_id uuid references auth.users on delete cascade, day date not null default current_date,
 queries integer not null default 0, primary key(user_id,day)
);
create table public.ck_settings (key text primary key, value integer not null check(value>0));
insert into public.ck_settings values ('daily_query_limit',100);
create table public.ck_evaluations (
 id uuid primary key default gen_random_uuid(), snapshot_id uuid references public.ck_snapshots,
 created_at timestamptz default now(), config jsonb not null, metrics jsonb not null, artifact_url text
);

-- RLS is applied to every table, including future direct REST reads.
alter table public.ck_snapshots enable row level security;
alter table public.ck_repositories enable row level security;
alter table public.ck_documents enable row level security;
alter table public.ck_chunks enable row level security;
alter table public.ck_postings enable row level security;
alter table public.ck_terms enable row level security;
alter table public.ck_ingestion_runs enable row level security;
alter table public.ck_conversations enable row level security;
alter table public.ck_messages enable row level security;
alter table public.ck_usage enable row level security;
alter table public.ck_settings enable row level security;
alter table public.ck_evaluations enable row level security;

create policy ck_snapshot_read on public.ck_snapshots for select to authenticated using (status='complete');
create policy ck_repo_read on public.ck_repositories for select to authenticated using (exists(select 1 from public.ck_snapshots s where s.id=snapshot_id));
create policy ck_document_read on public.ck_documents for select to authenticated using (exists(select 1 from public.ck_snapshots s where s.id=snapshot_id));
create policy ck_chunk_read on public.ck_chunks for select to authenticated using (exists(select 1 from public.ck_snapshots s where s.id=snapshot_id));
create policy ck_posting_read on public.ck_postings for select to authenticated using (exists(select 1 from public.ck_chunks c where c.id=chunk_id));
create policy ck_terms_read on public.ck_terms for select to authenticated using (exists(select 1 from public.ck_snapshots s where s.id=snapshot_id));
create policy ck_evaluation_read on public.ck_evaluations for select to authenticated using (exists(select 1 from public.ck_snapshots s where s.id=snapshot_id));
create policy ck_conversation_owner on public.ck_conversations for all to authenticated using (user_id=(select auth.uid())) with check(user_id=(select auth.uid()));
create policy ck_message_owner on public.ck_messages for all to authenticated using (exists(select 1 from public.ck_conversations c where c.id=conversation_id and c.user_id=(select auth.uid()))) with check (exists(select 1 from public.ck_conversations c where c.id=conversation_id and c.user_id=(select auth.uid())));
create policy ck_usage_read on public.ck_usage for select to authenticated using (user_id=(select auth.uid()));

grant select on public.ck_snapshots,public.ck_repositories,public.ck_documents,public.ck_chunks,public.ck_postings,public.ck_terms,public.ck_evaluations,public.ck_usage to authenticated;
grant select,insert,update,delete on public.ck_conversations,public.ck_messages to authenticated;
grant all on public.ck_snapshots,public.ck_repositories,public.ck_documents,public.ck_chunks,public.ck_postings,public.ck_terms,public.ck_ingestion_runs,public.ck_conversations,public.ck_messages,public.ck_usage,public.ck_settings,public.ck_evaluations to service_role;
revoke all on public.ck_snapshots,public.ck_repositories,public.ck_documents,public.ck_chunks,public.ck_postings,public.ck_terms,public.ck_ingestion_runs,public.ck_conversations,public.ck_messages,public.ck_usage,public.ck_settings,public.ck_evaluations from anon;

create function public.ck_search_bm25(p_snapshot uuid,p_query text,p_api text default null,p_version text default null,p_count integer default 50)
returns table(id uuid,api text,version text,title text,content text,source_url text,score double precision)
language sql stable security invoker set search_path=public,extensions as $$
 with q as (select distinct m[1] term from regexp_matches(lower(p_query),'([a-z0-9_]+)','g') m),
 scores as (
 select c.id, sum(ln(1.0+(s.chunks_count-t.df+0.5)/(t.df+0.5)) *
 (p.tf*2.5)/(p.tf+1.5*(0.25+0.75*c.length/greatest(s.avgdl,1))))::double precision score
 from ck_chunks c join ck_snapshots s on s.id=c.snapshot_id
 join ck_postings p on p.chunk_id=c.id join q on q.term=p.term
 join ck_terms t on t.snapshot_id=c.snapshot_id and t.term=p.term
 where c.snapshot_id=p_snapshot and (p_api is null or c.api=p_api) and (p_version is null or c.version=p_version)
 group by c.id
 ) select c.id,c.api,c.version,c.title,c.content,c.source_url,r.score
 from scores r join ck_chunks c on c.id=r.id order by r.score desc,c.id limit least(greatest(p_count,1),100);
$$;
create function public.ck_search_dense(p_snapshot uuid,p_embedding extensions.vector(768),p_api text default null,p_version text default null,p_count integer default 50)
returns table(id uuid,api text,version text,title text,content text,source_url text,score double precision)
language sql stable security invoker set search_path=public,extensions as $$
 select c.id,c.api,c.version,c.title,c.content,c.source_url,(1-(c.embedding <=> p_embedding))::double precision
 from ck_chunks c where c.snapshot_id=p_snapshot and (p_api is null or c.api=p_api) and (p_version is null or c.version=p_version)
 order by c.embedding <=> p_embedding,c.id limit least(greatest(p_count,1),100);
$$;
create function public.ck_catalog(p_snapshot uuid)
returns table(api text,version text,experimental boolean)
language sql stable security invoker set search_path=public as $$
 select distinct d.api,d.version,d.experimental from ck_documents d where d.snapshot_id=p_snapshot order by d.api,d.version;
$$;
create function public.ck_reserve_query() returns void
language plpgsql security definer set search_path=public as $$
declare n integer; lim integer;
begin
 if auth.uid() is null or not exists(select 1 from public.ck_members where user_id=auth.uid()) then raise exception 'unauthorized'; end if;
 select value into lim from ck_settings where key='daily_query_limit';
 insert into ck_usage(user_id,day,queries) values(auth.uid(),current_date,1)
 on conflict(user_id,day) do update set queries=ck_usage.queries+1 returning queries into n;
 if n>coalesce(lim,100) then raise exception 'quota_exceeded'; end if;
end; $$;
-- Refresh aggregate statistics only for unpublished snapshots; completed corpora are immutable.
create function public.ck_finalize_snapshot(p_snapshot uuid,p_coverage jsonb) returns void
language plpgsql security definer set search_path=public as $$
begin
 if not exists(select 1 from ck_snapshots where id=p_snapshot and status='building') then raise exception 'snapshot_not_building'; end if;
 delete from ck_terms where snapshot_id=p_snapshot;
 insert into ck_terms select p_snapshot,p.term,count(*) from ck_postings p join ck_chunks c on c.id=p.chunk_id where c.snapshot_id=p_snapshot group by p.term;
 update ck_snapshots set chunks_count=(select count(*) from ck_chunks where snapshot_id=p_snapshot),
 avgdl=coalesce((select avg(length) from ck_chunks where snapshot_id=p_snapshot),0),coverage=p_coverage,status='complete' where id=p_snapshot;
end; $$;
revoke execute on function public.ck_search_bm25(uuid,text,text,text,integer),public.ck_search_dense(uuid,extensions.vector,text,text,integer),public.ck_catalog(uuid),public.ck_reserve_query(),public.ck_finalize_snapshot(uuid,jsonb) from public,anon;
grant execute on function public.ck_search_bm25(uuid,text,text,text,integer),public.ck_search_dense(uuid,extensions.vector,text,text,integer),public.ck_catalog(uuid) to authenticated,service_role;
grant execute on function public.ck_reserve_query() to authenticated;
grant execute on function public.ck_finalize_snapshot(uuid,jsonb) to service_role;

create table public.ck_members (
 user_id uuid primary key references auth.users on delete cascade,
 created_at timestamptz not null default now()
);
alter table public.ck_members enable row level security;
create policy ck_member_read on public.ck_members for select to authenticated using(user_id=(select auth.uid()));
revoke all on public.ck_members from anon;
grant select on public.ck_members to authenticated;
grant all on public.ck_members to service_role;

alter table public.ck_messages add constraint ck_messages_content_length check (
 (role='user' and char_length(content)<=2000) or
 (role='assistant' and char_length(content)<=32000)
);
-- Restrictive policies intersect existing ownership and publication policies.
do $$
declare table_name text;
begin
 foreach table_name in array array['ck_snapshots','ck_repositories','ck_documents','ck_chunks','ck_postings','ck_terms','ck_evaluations','ck_conversations','ck_messages','ck_usage'] loop
  execute format('create policy ck_invited_only on public.%I as restrictive for all to authenticated using (exists(select 1 from public.ck_members where user_id=(select auth.uid()))) with check (exists(select 1 from public.ck_members where user_id=(select auth.uid())))',table_name);
 end loop;
end; $$;

alter table public.ck_messages alter column created_at set not null;
