import { beforeAll, afterAll, describe, expect, it } from "vitest";
import { PGlite } from "@electric-sql/pglite";
import { vector } from "@electric-sql/pglite-pgvector";
import { readFileSync } from "node:fs";
const db = new PGlite({ extensions: { vector } });
const snapshot = "11111111-1111-4111-8111-111111111111";
const building = "22222222-2222-4222-8222-222222222222";
const doc = "33333333-3333-4333-8333-333333333333";
const user = "44444444-4444-4444-8444-444444444444";
const other = "55555555-5555-4555-8555-555555555555";
const chunk = "66666666-6666-4666-8666-666666666666";
const embedding = JSON.stringify([1, ...Array(767).fill(0)]);
beforeAll(async () => {
  await db.exec(`create schema auth;create schema extensions;create role authenticated;create role anon;create role service_role bypassrls;
 create table auth.users(id uuid primary key);grant usage on schema auth,extensions to authenticated,anon,service_role;
 create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;
 grant execute on function auth.uid() to authenticated,anon,service_role;`);
  await db.exec(
    readFileSync("supabase/migrations/202611110001_knowledge.sql", "utf8"),
  );
  await db.query("insert into auth.users values ($1),($2)", [user, other]);
  await db.query("insert into ck_snapshots(id,label) values ($1,$3),($2,$4)", [
    snapshot,
    building,
    "test",
    "private building",
  ]);
  await db.query(
    `insert into ck_documents(id,snapshot_id,repository,api,version,path,sha,hash,source_url) values($1,$2,'SIMSwap','SIMSwap','1','openapi.yaml','sha','hash','https://github.com/camaraproject/SIMSwap/blob/sha/openapi.yaml')`,
    [doc, snapshot],
  );
  await db.query(
    `insert into ck_chunks(id,snapshot_id,document_id,api,version,title,content,source_url,embedding,length) values($1,$2,$3,'SIMSwap','1','Check','SIM swap check','https://github.com/camaraproject/SIMSwap/blob/sha/openapi.yaml',$4::extensions.vector,3)`,
    [chunk, snapshot, doc, embedding],
  );
  await db.query(
    `insert into ck_postings values($1,'sim',1),($1,'swap',1),($1,'check',1)`,
    [chunk],
  );
  await db.query(`select ck_finalize_snapshot($1,'{"complete":true}'::jsonb)`, [
    snapshot,
  ]);
  await db.query(
    `insert into ck_conversations(user_id,title) values($1,'mine'),($2,'other')`,
    [user, other],
  );
  await db.query("insert into ck_members(user_id) values($1)", [user]);
  await db.exec(`set role authenticated; set request.jwt.claim.sub='${user}';`);
}, 30000);
afterAll(async () => {
  await db.close();
});
describe("real PostgreSQL migration and permissions", () => {
  it("publishes aggregates, searches lexical/vector and preserves filters", async () => {
    const lexical = await db.query<{ id: string; score: number }>(
      "select * from ck_search_bm25($1,$2)",
      [snapshot, "SIM swap"],
    );
    expect(lexical.rows[0].id).toBe(chunk);
    expect(lexical.rows[0].score).toBeGreaterThan(0);
    const noMatch = await db.query("select * from ck_search_bm25($1,$2,$3)", [
      snapshot,
      "SIM swap",
      "NumberVerification",
    ]);
    expect(noMatch.rows).toEqual([]);
    const dense = await db.query<{ id: string; score: number }>(
      "select * from ck_search_dense($1,$2::extensions.vector)",
      [snapshot, embedding],
    );
    expect(dense.rows[0].id).toBe(chunk);
    expect(dense.rows[0].score).toBeCloseTo(1);
  });
  it("hides unpublished snapshots and other users conversations", async () => {
    expect((await db.query("select id from ck_snapshots")).rows).toHaveLength(
      1,
    );
    expect((await db.query("select user_id from ck_members")).rows).toEqual([
      { user_id: user },
    ]);
    await expect(
      db.query("insert into ck_members(user_id) values($1)", [other]),
    ).rejects.toThrow(/permission denied/);
    expect(
      (await db.query<{ title: string }>("select title from ck_conversations"))
        .rows,
    ).toEqual([{ title: "mine" }]);
    await expect(
      db.query("insert into ck_conversations(user_id,title) values($1,$2)", [
        other,
        "intrusion",
      ]),
    ).rejects.toThrow(/row-level security/);
  });
  it("blocks corpus writes and privileged finalization", async () => {
    await expect(
      db.query("update ck_chunks set content='changed' where id=$1", [chunk]),
    ).rejects.toThrow(/permission denied/);
    await expect(
      db.query(`select ck_finalize_snapshot($1,'{}'::jsonb)`, [building]),
    ).rejects.toThrow(/permission denied/);
  });
  it("enforces quota atomically and rolls back rejected reservations", async () => {
    await db.exec(
      `reset role;update ck_settings set value=2 where key='daily_query_limit';set role authenticated;`,
    );
    await db.query("select ck_reserve_query()");
    await db.query("select ck_reserve_query()");
    await expect(db.query("select ck_reserve_query()")).rejects.toThrow(
      /quota_exceeded/,
    );
    expect(
      (await db.query<{ queries: number }>("select queries from ck_usage"))
        .rows[0].queries,
    ).toBe(2);
  });
  it("denies direct database access to authenticated accounts without membership", async () => {
    await db.exec(`set request.jwt.claim.sub='${other}';`);
    try {
      expect((await db.query("select id from ck_snapshots")).rows).toEqual([]);
      expect(
        (
          await db.query("select * from ck_search_bm25($1,$2)", [
            snapshot,
            "swap",
          ])
        ).rows,
      ).toEqual([]);
      expect((await db.query("select * from ck_conversations")).rows).toEqual(
        [],
      );
      await expect(db.query("select ck_reserve_query()")).rejects.toThrow(
        /unauthorized/,
      );
    } finally {
      await db.exec(`set request.jwt.claim.sub='${user}';`);
    }
  });
  it("revokes database access immediately without waiting for JWT expiry", async () => {
    await db.exec(
      `reset role;delete from ck_members where user_id='${user}';set role authenticated;`,
    );
    try {
      expect((await db.query("select id from ck_snapshots")).rows).toEqual([]);
    } finally {
      await db.exec(
        `reset role;insert into ck_members(user_id) values('${user}');set role authenticated;`,
      );
    }
  });
  it("rejects stored messages that could bypass model input limits", async () => {
    const conversation = (
      await db.query<{ id: string }>("select id from ck_conversations limit 1")
    ).rows[0].id;
    await expect(
      db.query(
        "insert into ck_messages(conversation_id,role,content) values($1,$2,$3)",
        [conversation, "user", "x".repeat(2001)],
      ),
    ).rejects.toThrow(/check constraint/);
    await expect(
      db.query(
        "insert into ck_messages(conversation_id,role,content) values($1,$2,$3)",
        [conversation, "assistant", "x".repeat(32001)],
      ),
    ).rejects.toThrow(/check constraint/);
  });
  it("denies anonymous reads and function execution", async () => {
    await db.exec("set role anon;");
    await expect(db.query("select * from ck_chunks")).rejects.toThrow(
      /permission denied/,
    );
    await expect(
      db.query("select * from ck_search_bm25($1,$2)", [snapshot, "swap"]),
    ).rejects.toThrow(/permission denied/);
    await db.exec("set role authenticated;");
  });
});
