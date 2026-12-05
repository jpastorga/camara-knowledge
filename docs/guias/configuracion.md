# Configuración de CAMARA Knowledge

[Inicio](../../README.md) · [Laboratorio](laboratorio.md) · [Operación](operacion.md)

## Arquitectura y recuperación

Next.js/TypeScript en Vercel utiliza Supabase Auth y PostgreSQL/pgvector.
La ingesta Python se ejecuta fuera de Vercel. BM25 y semántica aportan hasta
50 candidatos cada uno; RRF los combina con k=60. OpenCode reordena los primeros
30 y el chat usa hasta diez fuentes. El generador es `gpt-6-luna`;
los embeddings son `text-embedding-3-small`, de 768 dimensiones y normalizados L2.

Producción conserva BM25 k1=1,5/b=0,75 en SQL y RRF=60 en el
[contrato compartido](../../config/retrieval-contract.json). El ajuste dev eligió
BM25 0,9/0,5 e híbrida 0,9/0,3/RRF60; su validación en test está pendiente.
El contrato compartido todavía no configura k1 ni b.

El reranker devuelve índices de documentos y su score es `1 / posición`.
Si falla, la aplicación muestra la lista híbrida y una advertencia. Las métricas
del sistema incluyen ese fallback; los análisis condicionados a reranking exitoso
se identifican por separado. BM25, coseno, RRF y reranking tienen escalas diferentes.

El chunking `structural-openai-v4-semantic-sections` separa `overview`, `request`
y `response` por código HTTP. Cada chunk conserva API, versión, método, path y
ubicación de sección. Los bloques se dividen por campos YAML y repiten las
restricciones necesarias; cada fragmento es YAML válido y tiene hasta 6000
caracteres. Las descripciones largas continúan en partes numeradas. Los esquemas
ya expandidos en operaciones no se duplican como chunks independientes.

## Inicio local

Requisitos: Node 22.14–24; para herramientas Python y laboratorio, Python 3.12.
El chat requiere una cuenta autorizada y un corpus publicado en Supabase.

```sh
npm ci
cp .env.example .env.local
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-lock.txt
npm run dev
```

Completar `.env.local` antes de iniciar. No versionarlo ni compartir sus valores.
Solo las variables públicas destinadas al navegador llevan `NEXT_PUBLIC_`.

| Variable                               | Uso                                                                         |
| -------------------------------------- | --------------------------------------------------------------------------- |
| `NEXT_PUBLIC_SUPABASE_URL`             | URL pública del proyecto                                                    |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Identificación del cliente; RLS determina los permisos                      |
| `SUPABASE_SECRET_KEY`                  | Persistencia de respuestas en el servidor; también ingesta y administración |
| `OPENCODE_API_KEY`                     | Generación, preparación de consultas y reranking                            |
| `OPENAI_API_KEY`                       | Embeddings de documentos y consultas; jueces del laboratorio                |
| `OPENCODE_MODEL`                       | Por defecto `gpt-6-luna`                                                    |
| `RERANK_MODEL`                         | Por defecto el valor de `OPENCODE_MODEL`                                    |
| `EMBEDDING_MODEL`                      | Por defecto `text-embedding-3-small`; debe coincidir con el snapshot        |
| `MAX_OUTPUT_TOKENS`                    | Por defecto 1500                                                            |
| `RAG_LOG_LEVEL`                        | `off` por defecto; también `summary` y `full`                               |
| `DATABASE_URL`                         | Conexión administrativa PostgreSQL con SSL; fuera del entorno web           |
| `SUPABASE_ACCESS_TOKEN`                | Administración por Management API; fuera del entorno web                    |

Configurar `OPENAI_API_KEY` también en Vercel para desplegar y como secret del
repositorio para ingesta mediante GitHub Actions. Aplicación e ingesta solicitan
explícitamente 768 dimensiones. Reiniciar el servidor o desplegar de nuevo tras
cambiar variables. Crear un snapshot con el modelo indicado antes de consultar:
se rechazan snapshots de otros modelos aunque tengan las mismas dimensiones.

## Acceso y cuotas

La aplicación exige sesión y membresía en `ck_members`. La cuota diaria se guarda
en `ck_settings`, inicialmente 100 consultas por usuario. Cada búsqueda del
laboratorio consume una consulta. Las preguntas admiten hasta 2000 caracteres.
El asistente consulta documentación; no ejecuta APIs de operadores.

La creación de cuentas, migraciones, configuración de signup y recuperación de
acceso corresponden al administrador; ver [operación](operacion.md#base-de-datos-y-acceso).

## Preparación de consultas

El chat prepara una consulta inglesa mediante OpenCode, conserva API,
identificadores, versiones y contexto conversacional, y responde en el idioma
de la pregunta original. El evento de fuentes registra `retrieval_query`;
uso y latencia incluyen `query_preparation`. Si falla, usa la pregunta original
con advertencia. Añade una llamada al modelo por consulta del chat.

El laboratorio llama una vez a `/api/prepare` y usa esa misma preparación para
los cinco métodos de `/api/compare`, con recuperación léxica y densa compartidas.
Preparación y comparación consumen dos consultas de cuota en total.
`/api/search` no traduce por sí solo; el laboratorio no usa historial.

El tokenizador de producción usa `[a-z0-9_]+`, sin normalizar acentos, expandir
identificadores ni aplicar stemming: `versión` se divide en `versi` y `n`.
Como el corpus es predominantemente inglés, el resultado léxico en español
depende de la preparación. El fallback puede perder coincidencias, aunque los
identificadores ASCII exactos siguen pudiendo coincidir. Las variantes de
tokenización y stopwords son experimentales.

## Alcance y limitaciones

La configuración no se incluye automáticamente en prompts. Las preguntas,
el historial utilizado y los chunks recuperados se envían a proveedores según
la etapa; no ingresar claves ni información confidencial en las preguntas.
El chat y el laboratorio necesitan conexión a servicios externos. Las claves
administrativas no son necesarias en el proceso web, salvo la clave secreta
del servidor para persistir respuestas mediante una RPC que comprueba propietario.
