# CAMARA Knowledge

An assistant for official [CAMARA](https://github.com/camaraproject) specifications, with citations to immutable commits, invitation-only access, and retrieval evaluation.

**Reviewing the project?** Start with the [research executive summary](evaluation/EXECUTIVE_SUMMARY.md) and [credential-free reviewer guide](REVIEWING.md). The guide includes a single-command artifact/metric verifier and explains which scientific validation remains pending.

The [prospective evaluation package](evaluation/prospective-study-2026-12-04/README.md) adds independently annotated development data as confirmed by the user, a reproducible parameter sweep, and a frozen 72-query test with raw rankings. Test judgments and final test metrics remain pending.

The [A–H follow-up report](evaluation/followup-2026-12-04/README.md) adds pooling contributions, 24 reranking repetitions, 30 generated answers with a full-API context baseline, and three controlled follow-up dialogues. These dev measurements retain automated-judge limitations and do not establish held-out or deployed assistant quality. Start with the [executive summary](evaluation/EXECUTIVE_SUMMARY.md), then the report and [reviewer commands](REVIEWING.md).

The included corpus manifests cover **SIM Swap, Device Swap, KYC Match, KYC Fill-in, KYC Tenure, Location Retrieval, Location Verification, and Number Verification**. It includes **41 stable API-version combinations**, excluding preliminary versions and experimental releases. The pinned manifest is stored in `corpus/selected-manifest.json`, and the catalog of releases, commits, and original paths is in `corpus/selected-versions.json`. The application selects the newest completed snapshot unless another one is chosen.

The `structural-openai-v4-semantic-sections` pipeline splits each operation into its description and configuration (`overview`), request body (`request`), and responses by HTTP status code (`response`). Each chunk includes the API, version, method, path, and location within its section. Large blocks are split by YAML fields, repeating schema constraints where appropriate; each chunk is valid YAML and contains at most 6000 characters. Descriptions exceeding this limit continue in numbered parts. Schemas already fully expanded within operations are not duplicated as standalone chunks; the remaining schemas retain their own evidence. All four methods continue to use the same retrieval algorithms.

## Architecture

Next.js/TypeScript on Vercel → Supabase Auth + PostgreSQL/pgvector. Python ingestion runs outside Vercel. BM25 and semantic retrieval return 50 candidates each, RRF combines them with a constant of 60, OpenCode reranks the first 30, and the chat uses up to 10 sources. GPT-6-Luna generates answers through OpenCode Console. OpenAI text-embedding-3-small produces normalized 768-dimensional vectors.

The LLM reranker returns document indices; its score is derived from the ranking (`1 / position`) and does not represent confidence. The reranker does not add documents. If it fails, the application displays the hybrid ranking and a warning; these requests are excluded from the reranking variant's experimental results. BM25, cosine, RRF, and LLM reranking scores use different scales and are not comparable probabilities.

## Running locally

Requirements: Node 22.14 or later (up to 24), Python 3.12, and an authorized account in a Supabase project with a published corpus. Administrative access is needed only to set up the database, manage users, or run ingestion.

```sh
npm ci
cp .env.example .env.local
python -m venv .venv
. .venv/bin/activate
pip install --require-hashes -r requirements-lock.txt
npm run dev
```

To run the chat or laboratory, fill in `.env.local` with your Supabase project's URL and publishable key, `OPENCODE_API_KEY`, and `OPENAI_API_KEY`. `SUPABASE_SECRET_KEY` is required only on the Next.js server to persist assistant answers through an owner-checked RPC. Keep `DATABASE_URL` and `SUPABASE_ACCESS_TOKEN` out of the application environment; they are administrative credentials. Never commit `.env.local` or share its values. Only public variables intended for the browser should use the `NEXT_PUBLIC_` prefix.

| Variable                               | Purpose                                                                                          |
| -------------------------------------- | ------------------------------------------------------------------------------------------------ |
| `NEXT_PUBLIC_SUPABASE_URL`             | Public project URL                                                                               |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Client identification; RLS determines permissions                                                |
| `DATABASE_URL`                         | Administrative migrations; PostgreSQL connection with SSL                                        |
| `SUPABASE_SECRET_KEY`                  | Server-only assistant persistence, ingestion, and administration; never expose it to the browser |
| `OPENCODE_API_KEY`                     | Chat answers and reranking                                                                       |
| `OPENAI_API_KEY`                       | Document and query embeddings                                                                    |
| `OPENCODE_MODEL`                       | Defaults to `gpt-6-luna`                                                                         |
| `EMBEDDING_MODEL`                      | Defaults to `text-embedding-3-small`; must match the snapshot                                    |
| `RERANK_MODEL`                         | Defaults to the value of `OPENCODE_MODEL` (`gpt-6-luna`)                                         |
| `MAX_OUTPUT_TOKENS`                    | Defaults to 1500                                                                                 |
| `RAG_LOG_LEVEL`                        | `off` (default), `summary`, or `full`; server-side logs                                          |

To enable OpenAI, set `OPENAI_API_KEY` in `.env.local` and in Vercel → Settings → Environment Variables. Use `EMBEDDING_MODEL=text-embedding-3-small`; both the application and ingestion explicitly request 768 dimensions. Restart the local server and redeploy after configuring Vercel. For ingestion through GitHub Actions, add `OPENAI_API_KEY` as a repository secret. No other embedding or reranking provider keys are required.

Ingestion must create a new snapshot with this model before querying. To load the selected corpus, follow the setup commands in the ingestion section below. Snapshots created with other models are rejected even if their dimensions match.

The daily quota is stored in `ck_settings` (initially 100 per user), rather than in serverless function memory. Each search, including each laboratory method, consumes one query. Questions are limited to 2000 characters. The assistant consults operator API documentation; it does not execute those APIs.

## Local laboratory with RAGAS and DeepEval

Next.js and the Python API run on your machine; Supabase continues to host the corpus, authentication, and conversations. OpenCode generates answers, and OpenAI computes embeddings and provides the evaluation models. An internet connection is required.

```sh
npm ci
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-lock.txt
npm run dev:local
```

The command starts Next.js at `http://127.0.0.1:3000` and RAGAS at `http://127.0.0.1:8000`. Both listen only on the loopback interface and stop together with Ctrl+C; if one fails, the other stops. If `.env.local` is missing, copy `.env.example` and configure Supabase, `OPENCODE_API_KEY`, and `OPENAI_API_KEY`. `DATABASE_URL` is not required by the laboratory. The shared Next.js server needs `SUPABASE_SECRET_KEY` for chat persistence; the Python evaluator never receives it.

`npm run dev:local` generates a temporary private token shared by both processes and sets `RAGAS_SERVICE_URL`. You can set a fixed `RAGAS_SERVICE_TOKEN` in `.env.local`; never use the `NEXT_PUBLIC_` prefix for these variables. `PORT` and `RAGAS_PORT` let you change the ports. Select a virtual environment with `RAGAS_PYTHON`. The command does not install dependencies automatically or change Supabase data or configuration.

For `OPENAI_API_KEY`, this local launcher gives priority to a nonempty value from Next.js `.env` files over a variable inherited from the terminal. Updating `.env.local` therefore changes the key used by both Next.js and the Python evaluator after restarting. If the files provide no key, the inherited value is retained. After changing it, stop with Ctrl+C and run `npm run dev:local` again.

In **Laboratorio** (Laboratory), select **Comparar métodos** (Compare methods), then **Evaluar con RAGAS** (Evaluate with RAGAS). The comparison first prepares a single English search query (`/api/prepare`, using the same prompt as the chat) and uses it for all four methods; the interface displays that query. Evaluation generates separate answers from each ranking's chunks, using the original question without conversation history. Each evaluated method reserves one additional query from the daily quota. Evaluation uses the three reference-free metrics from the `ragas.metrics.collections` API:

| Automatic metric    | What it measures                                                           |
| ------------------- | -------------------------------------------------------------------------- |
| Faithfulness        | Proportion of claims supported by the chunks                               |
| Answer Relevancy    | Answer relevance to the question, using generated questions and embeddings |
| Context Utilization | Ranking of useful chunks relative to the generated answer                  |

The default evaluator is `gpt-4o-mini` (`RAGAS_EVALUATOR_MODEL`), and its embeddings use `text-embedding-3-small` (`RAGAS_EMBEDDING_MODEL`). These evaluation embeddings are independent of the corpus vectors. RAGAS receives the same document text used to generate the answer. No reference answers are used, and automatic evaluation does not replace the relevance judgments used for retrieval metrics. Automatic metrics are exploratory estimates, not independently validated academic results.

You can also select **Evaluar con DeepEval** (Evaluate with DeepEval) or **Evaluar con ambos** (Evaluate with both). Evaluating with both generates a single answer per method, reserves one quota query, and gives each evaluator exactly that answer and the same chunks in the same order. The engines run in parallel, with sequential metrics within each engine, and their errors are independent. Repeating an evaluation generates new answers; to compare engines on an identical answer, use **Evaluar con ambos**.

DeepEval uses `DEEPEVAL_EVALUATOR_MODEL` (default: `gpt-4o-mini`) and `OPENAI_API_KEY`. It computes Faithfulness, Answer Relevancy, and Contextual Relevancy, retaining the judge's explanations and the library version. It uses LLM mode, without approval thresholds or reference answers. Its metrics do not require embeddings. Results are not published to Confident AI, and DeepEval telemetry is disabled in the adapter. `requirements-ragas.txt` installs both engines and pins compatible versions of `datasets` and `huggingface-hub`.

Each table links to official documentation and includes expandable definitions and ranges. RAGAS and DeepEval scores are not averaged together or treated as interchangeable. Context Utilization and Contextual Relevancy measure different aspects. The interface links to the official metric documentation and describes the limits of each score.

The Next.js API validates the session, invitation membership, and quota, then retrieves chunk content by ID and snapshot before sending it to the models. The Python API requires the private token and does not receive Supabase credentials. The browser does not call the Python service directly. Without `OPENAI_API_KEY` or an available service, the laboratory displays a message before spending a generation request. Methods with no chunks and reranking fallback results are excluded. A metric failure preserves the other metrics; unavailable values appear as `—`, never zero. Each metric has a 60-second time limit.

You can select **Exportar evaluación JSON** (Export evaluation JSON) without annotating chunks once RAGAS results are available, including partial errors. The file retains the question, snapshot, rankings, answers, metrics, models, RAGAS version, date, and generation usage. The evaluator's USD cost is not estimated. Results remain in the session and reset when comparing another question, leaving the laboratory, or reloading; export them to keep a copy. No tables or migrations are added.

Exports also support DeepEval-only runs: `ragas` retains its historical name as the per-method container, while `evaluations.ragas` and `evaluations.deepeval` separate each engine's results. Exports include `retrieved_contexts` with the exact evaluated text and `metric_references` with both engines' definitions and URLs. Top-level RAGAS metric fields are retained for compatibility; use `evaluations` to distinguish engines and statuses in new exports.

To check the application, run `npm run typecheck` and `npm run build`. Real searches and automatic evaluations require valid provider keys, an accessible corpus, and sufficient balance. Product regression tests are included. Selected frozen research evidence is versioned under `evaluation/`; it is separate from current browser sessions and is not loaded by the application.

## Inspecting RAG requests and responses

For local debugging with fictional questions and no sensitive data, temporarily set `RAG_LOG_LEVEL=full` in `.env.local` and restart `npm run dev:local`. Keep `off` or `summary` in production and shared environments, and return to that level after debugging. Ask a chat question or run a comparison: the server terminal prints JSON lines prefixed with `[rag]`. These do not appear in the browser console. Each request has its own `trace_id`, also returned in the `X-RAG-Trace-ID` header of `/api/chat`, `/api/search`, and `/api/evaluate` (visible in Network). A comparison produces one identifier per method; evaluations have their own identifiers.

The `full` mode includes JSON bodies sent to and received from OpenAI and OpenCode, the embedding vector, search parameters, all candidate chunks with content and scores, RRF fusion, the final ranking, the prompt with evidence and history, token usage, errors, and the final answer. It also records calls to the local RAGAS/DeepEval service and their results; it does not instrument those Python libraries' internal calls. Authentication headers are never copied into logs; sensitive fields and configured credential values are replaced with `[REDACTED]`. Questions, history, and answers remain visible in `full`. Redacting configured credentials does not anonymize content or guarantee detection of other secrets entered by the user. Do not publish or attach these logs without reviewing them.

Typical event sequence for a chat using reranking:

```text
http.request → chat.input
provider.query_preparation.request / response → query.prepared
retrieval.start
retrieval.bm25.request / response
provider.embeddings.request / response → retrieval.dense.request / response
retrieval.rrf → provider.rerank.request / response
retrieval.result
provider.generation.request / response → provider.generation.output
chat.complete
```

BM25 and semantic retrieval run in parallel, so their events may interleave. `http.response` records the opening of the HTTP stream; `provider.generation.output` contains the accumulated text and the provider's final response, and `chat.complete` contains the answer with validated citations saved for the user. Logging does not print a line per token. If generation is interrupted, `chat.error` retains the partial text in detailed mode.

To save a local run to a private temporary file:

```sh
umask 077
CAMARA_RAG_LOG="$(mktemp "${TMPDIR:-/tmp}/camara-rag.XXXXXX")"
npm run dev:local 2>&1 | tee "$CAMARA_RAG_LOG"
```

After stopping the server with Ctrl+C, inspect the file in the same terminal and delete it when finished (requires `jq`):

```sh
sed -n 's/^\[rag\] //p' "$CAMARA_RAG_LOG" | jq .
rm -- "$CAMARA_RAG_LOG"
```

`summary` shows stages, counts, timings, and the final ranking without full bodies or question and answer text; `off` disables these logs. No database tables or log files are created automatically. On Vercel, use `off` or `summary`; execution logs may be accessible to other team members. Limit access and retention.

## Database and access

Apply the assistant-persistence migration and matching application release together during a maintenance window: older application code writes assistant messages directly and is incompatible with the stricter policy. No migration is applied automatically by a web deployment.

Migrations create tables prefixed with `ck_`, RLS policies, and pgvector indexes. Inspect the database before migrating; `scripts.admin` tools apply migrations transactionally and record which ones have been applied. Use a real administrative connection rather than the `[YOUR-PASSWORD]` placeholder. If the direct host is not reachable over IPv6, obtain the session pooler connection from the dashboard.

In Supabase → Authentication → Sign In / Providers, disable **Allow new users to sign up**. Configure Site URL with the production domain and the required redirect URLs. The code does not expose a registration page; it also requires membership in `ck_members` to access endpoints and chat, even if project signup remains enabled.

Accounts are created through the administrative tool; passwords are entered through a hidden prompt, never as shell arguments. Contact the administrator if access is lost. The application does not implement a public password recovery flow.

## Ingestion, evaluation, and operation

Inspect the available options with:

```sh
python -m scripts.ingest --help
python -m scripts.admin --help
python -m scripts.scope_corpus --help
```

The audited manifest is retained in `corpus/manifest.json`: 98 repositories examined, 62 included, 84 APIs, and 735 documents when this version was pinned. To reconstruct that corpus exactly, run `python -m scripts.ingest index --manifest corpus/manifest.json`; missing files are downloaded from their pinned SHAs, and each hash is checked before indexing. Running `discover` creates a new inventory of the current state; it does not replace the corpus used in earlier experiments.

That global manifest is a local historical reference outside the active corpus. To reconstruct or publish the selected corpus, use `python -m scripts.scope_corpus prepare` and `python -m scripts.scope_corpus publish`. Preparation retains only stable versions and restores caches from pinned commits if missing. Publication rejects manifests containing preliminary versions or experimental documents; it requires `DATABASE_URL`, Supabase, and OpenAI configuration. It generates embeddings before opening the transaction, loads documents, chunks, and postings in batches, and publishes atomically. Repeating the same manifest/model combination returns the existing snapshot. The publisher does not delete other snapshots automatically. If a different OpenAI key is inherited from the terminal, run it with `env -u OPENAI_API_KEY`.

The **CAMARA corpus ingestion** workflow prepares the pinned selected eight-API corpus and optionally publishes it. It does not run global discovery. Configure `DATABASE_URL` and `OPENAI_API_KEY` as repository secrets before publishing. The workflow's GitHub token can read public repositories; for local use, configure `GITHUB_TOKEN` with read permissions. Keep the manifest and hashes to reproduce the corpus. Embeddings and downloaded files are not committed with the code; they are stored as artifacts and in Supabase.

A partial load or one containing errors does not establish full coverage. Each snapshot retains the repository, license, version, commit, path, and source. The inventory includes retired repositories, non-documentation repositories, and exclusions with reasons. Experimental documents are marked accordingly.

The laboratory computes Precision@5, Recall@5, Hit Rate@5, MRR@10, MAP@10, and nDCG@10 from relevance labels entered during the current session. It does not load saved research judgments or experimental results. Labels and results can be exported by the user and are not bundled with this repository.

## Setting up your own corpus

Use your own Supabase project and provider credentials. Run these administrative commands only against the project you intend to configure:

```sh
python -m scripts.admin inspect
python -m scripts.admin migrate
python -m scripts.scope_corpus prepare
python -m scripts.scope_corpus publish
python -m scripts.admin disable-signup
python -m scripts.admin create-user professor@example.com
```

For these commands, configure `DATABASE_URL`, `SUPABASE_SECRET_KEY`, `NEXT_PUBLIC_SUPABASE_URL`, and `OPENAI_API_KEY`. Disabling signup through the management API also requires `SUPABASE_ACCESS_TOKEN`; alternatively, disable it in the Supabase dashboard. Use the original `https://<project-ref>.supabase.co` URL for that administrative command. The user-creation command prompts for a password without displaying it. Corpus preparation downloads missing public files from their pinned commits; publication computes embeddings and can incur provider charges.

Once setup is complete, start the chat with `npm run dev` or the full local laboratory with `npm run dev:local`. The Next.js process requires the server-only `SUPABASE_SECRET_KEY` for assistant persistence; it does not require `DATABASE_URL` or `SUPABASE_ACCESS_TOKEN`. The Python evaluator receives none of these Supabase credentials. Supabase remains a separate service, and model calls require an internet connection. This is not an offline demo.

## Verification

```sh
pip install --require-hashes -r requirements-lock.txt
npm run lint
npm run format:check
npm test
npm run typecheck
npm run build
ruff check scripts tests_python
ruff format --check scripts tests_python
pytest
# Optional browser regressions (desktop and mobile, mocked services):
npx playwright install chromium
npm run test:browser
```

CI runs the web, desktop/mobile browser, and Python regression suites, linters, format checks, TypeScript checking, and the production build. Tests use synthetic fixtures and mocked providers, without live credentials or provider charges. PostgreSQL tests apply all migrations to PGlite with pgvector and exercise RLS as authenticated, anonymous, and server roles; they do not audit a deployed Supabase project.

`requirements-lock.txt` pins the complete Python environment, including transitive dependencies and distribution hashes, for application, development and research commands. CI installs this lock and runs `pip check`; Python 3.12 is the validation target. The smaller `requirements*.txt` files are dependency inputs, not locked environments. OpenTelemetry API 1.46.0 causes eight service-test failures with FastAPI 0.165.0 (`TypeError: get_logger()`); the lock uses 1.46.1. Existing adapter tests exercise the affected HTTP requests without paid model calls.

To update the lock, edit the dependency inputs, regenerate with uv 0.11.7, then install into a new Python 3.12 virtual environment and run the checks above:

```sh
uv pip compile requirements-dev.txt requirements-research.txt --python-version 3.12 --universal --generate-hashes --no-annotate --output-file requirements-lock.txt
```

Coverage includes valid bounded YAML chunks, inherited constraints, lossless long-text splitting, hand-calculated ranking metrics and edge cases, RRF/reranker validation, fragmented streaming citations, and cross-user message isolation. `tests/fixtures/retrieval-parity.json` supplies common examples for TypeScript, Python, and PostgreSQL tokenization; `config/retrieval-contract.json` centralizes lexical rules and reranker text. `retrieve_all` remains the offline research runner and is covered by product parity tests. Research regressions run separately from default pytest collection. Only the selected research files are versioned; provider caches and other private materials remain ignored.

These checks do not validate live provider credentials or corpus availability. Run the browser suite separately after installing Chromium. Historical migration files remain unchanged; corrections use dated incremental migrations.

## Research evidence

The [research index](evaluation/README.md) links to the historical evaluation, BM25/RRF sweep, tokenization and HNSW studies, chunking ablations, and statistical analysis. [Publication scope and reproduction](evaluation/PUBLICATION.md) explains the frozen inputs, omitted caches, and research test commands. [The publication manifest](evaluation/publication-manifest.json) records file hashes.

The historical results use 20 development questions (16 answerable) and assistant-origin relevance judgments. The [prospective study](evaluation/prospective-study-2026-12-04/README.md) publishes a 120-need bilingual bank, dev judgments declared by the user as coming from two independent humans, and a frozen 72-query test. Test judgments and final test relevance metrics remain pending. The declarations and authorship correction are traceable records; they do not independently authenticate who annotated or how. Publication does not establish a completed benchmark or imply that experimental variants are deployed.

Production retains BM25 k1=1.5/b=0.75 in SQL and RRF=60 in the shared contract. New dev selection chose standalone BM25 0.9/0.5 and hybrid 0.9/0.3/RRF=60; these values have not been validated on the frozen test. Keeping production unchanged avoids promoting dev-only results. Centralizing k1 and b remains an implementation gap: the current shared contract does not configure them.

## Deployment

Import the GitHub repository into Vercel using the Next.js framework and Node 22.x. Native integration requires a GitHub Login Connection in the Vercel account. If it is not configured, deploy manually with `npx vercel --prod --scope TU_EQUIPO_VERCEL` (replace `TU_EQUIPO_VERCEL` with your team); manual deployment does not enable automatic updates on push. Configure public variables and OpenCode and OpenAI keys in the production environment before deploying. The application uses each user's session for reads and user-message writes. Assistant answers use a server-only client and an RPC that checks conversation ownership and current invitation membership; clients cannot insert assistant messages or update stored messages.

Do not configure production credentials in previews of external contributions. Previews do not run migrations or ingestion. GitHub Actions runs type checking, web/Python tests, and the build. `/api/health` reports missing configuration without revealing values; it does not verify connectivity or corpus availability.

Keep the previous deployment and snapshot for rollback. Publishing code does not mean ingestion has completed: verify login, corpus selection, a question in Spanish, reranking, generation, and opening citations before declaring the demo operational.

## Query preparation

Configuration credentials are not automatically included in prompts. Questions, the history used, and retrieved chunks are sent to providers according to the RAG stage. Do not enter passwords, keys, or confidential information in questions.

The chat prepares an English search query with OpenCode, preserving API names, identifiers, versions, and relevant conversational context. It retrieves chunks using that query and answers in the original question's language. The sources event records `retrieval_query`; usage and latency include `query_preparation`. If preparation fails, the original query is used with a warning. This adds one model call per chat query.

Production BM25 uses the ASCII pattern `[a-z0-9_]+`, without accent normalization, identifier expansion or stemming. For example, `versión` becomes `versi` and `n`. Since the indexed OpenAPI text is predominantly English, Spanish lexical retrieval depends on the quality of the English preparation; fallback preserves availability but can reduce matching quality. Exact ASCII identifiers can still match in the original question. Identifier expansion, stemming and stopword removal were evaluated as experimental variants and are not production defaults.

The laboratory also prepares an English search query: it calls `/api/prepare` once (one quota query) and sends that translation to `/api/search` for all four methods. `/api/search` does not translate on its own. Unlike the chat, the laboratory does not use conversation history.
