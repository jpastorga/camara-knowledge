-- Existing snapshots retain their recorded embedding model.
alter table public.ck_snapshots alter column embedding_model
 set default 'text-embedding-3-small';
