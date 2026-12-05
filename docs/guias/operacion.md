# Operación, corpus y verificación

[Inicio](../../README.md) · [Configuración](configuracion.md) · [Laboratorio](laboratorio.md)

## Base de datos y acceso

Las migraciones crean tablas `ck_`, políticas RLS e índices pgvector. Inspeccionar
antes de migrar; `scripts.admin` aplica migraciones en transacción y registra sus
hashes. Utilizar una conexión administrativa real con SSL. Si el host directo no
es accesible por IPv6, obtener el session pooler desde el dashboard.

Aplicar la migración de persistencia del asistente y la versión correspondiente
de la aplicación juntas, en una ventana de mantenimiento. El código anterior
escribe mensajes del asistente directamente y no es compatible con la política
más estricta. El despliegue web no aplica migraciones automáticamente.

En Supabase → Authentication → Sign In / Providers, desactivar **Allow new users
to sign up**. Configurar Site URL con el dominio de producción y los redirects
necesarios. La aplicación no expone registro público y exige `ck_members`
incluso si el proyecto permite signup. Las cuentas se crean con la herramienta
administrativa: solicita la contraseña de forma oculta, nunca como argumento.
La aplicación no tiene recuperación pública de contraseña; contactar al administrador.

## Preparar un proyecto propio

Ejecutar estos comandos administrativos únicamente contra el proyecto elegido,
con credenciales propias; no forman parte de la revisión offline:

```sh
python -m scripts.admin inspect
python -m scripts.admin migrate
python -m scripts.scope_corpus prepare
python -m scripts.scope_corpus publish
python -m scripts.admin disable-signup
python -m scripts.admin create-user professor@example.com
```

Requieren `DATABASE_URL`, `SUPABASE_SECRET_KEY`, `NEXT_PUBLIC_SUPABASE_URL`
y `OPENAI_API_KEY`. Desactivar signup por Management API requiere además
`SUPABASE_ACCESS_TOKEN` y la URL original `https://<project-ref>.supabase.co`;
puede hacerse desde el dashboard como alternativa. La publicación calcula
embeddings y puede generar cargos. Iniciar después con `npm run dev` o
`npm run dev:local`. Next.js no requiere `DATABASE_URL` ni `SUPABASE_ACCESS_TOKEN`.

## Ingesta y corpus

```sh
python -m scripts.ingest --help
python -m scripts.admin --help
python -m scripts.scope_corpus --help
```

El corpus activo está fijado en
[selected-manifest.json](../../corpus/selected-manifest.json) y
[selected-versions.json](../../corpus/selected-versions.json). `prepare` conserva
versiones estables y reconstruye cachés desde commits fijados. `publish` rechaza
versiones preliminares y documentos experimentales, calcula embeddings antes de
abrir la transacción, carga documentos/chunks/postings por lotes y publica de
forma atómica. Repetir la misma combinación de manifiesto y modelo devuelve el
snapshot existente. No elimina automáticamente otros snapshots. Si una clave
OpenAI heredada desplaza la local, usar `env -u OPENAI_API_KEY` al publicar.

El manifiesto global histórico `corpus/manifest.json` corresponde a otro alcance:
98 repositorios examinados, 62 incluidos, 84 APIs y 735 documentos al fijarlo.
`python -m scripts.ingest index --manifest corpus/manifest.json` reconstruye ese
corpus desde sus SHAs y comprueba hashes. `discover` crea un inventario nuevo del
estado actual; no reemplaza el corpus de experimentos anteriores.

El workflow **CAMARA corpus ingestion** prepara el corpus seleccionado de ocho
APIs y opcionalmente lo publica; no hace descubrimiento global. Configurar
`DATABASE_URL` y `OPENAI_API_KEY` como secrets del repositorio. El token de GitHub
Actions puede leer repositorios públicos; localmente puede usarse `GITHUB_TOKEN`
con permiso de lectura. Conservar manifiestos y hashes. Los archivos descargados
y embeddings se almacenan como artefactos y en Supabase, fuera del código.

Cada snapshot conserva repositorio, licencia, versión, commit, path y fuente.
El inventario registra repositorios retirados, exclusiones y sus motivos.
Una carga parcial o con errores no acredita cobertura completa. Ver también
[referencia de scripts](../../scripts/README.md).

## Inspeccionar peticiones RAG

Para depuración local con preguntas ficticias, configurar temporalmente
`RAG_LOG_LEVEL=full` y reiniciar `npm run dev:local`. La terminal del servidor
imprime líneas JSON con prefijo `[rag]`. Cada solicitud tiene `trace_id`, también
en la cabecera `X-RAG-Trace-ID` de `/api/chat`, `/api/search` y `/api/evaluate`.
Una comparación crea un ID por método; cada evaluación tiene el suyo.

`full` incluye cuerpos enviados y recibidos de OpenAI/OpenCode, vectores,
candidatos con texto y scores, RRF, ranking, prompt, historial, uso y errores.
Registra llamadas y resultados del servicio local, sin instrumentar sus llamadas
internas de Python. Omite cabeceras de autenticación y reemplaza campos sensibles
y valores de credenciales configuradas por `[REDACTED]`. Las preguntas, historial
y respuestas siguen visibles: esa redacción no anonimiza contenido ni detecta
necesariamente otros secretos introducidos por el usuario.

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

BM25 y semántica corren en paralelo y sus eventos pueden intercalarse.
`http.response` marca apertura del stream; `provider.generation.output` conserva
texto acumulado y respuesta final del proveedor; `chat.complete`, la respuesta
con citas validadas guardada para el usuario. No se imprime una línea por token.
Ante interrupción, `chat.error` conserva texto parcial en modo detallado.

Para guardar una corrida privada local:

```sh
umask 077
CAMARA_RAG_LOG="$(mktemp "${TMPDIR:-/tmp}/camara-rag.XXXXXX")"
npm run dev:local 2>&1 | tee "$CAMARA_RAG_LOG"
```

Después de Ctrl+C, inspeccionar en la misma terminal y borrar al terminar:

```sh
sed -n 's/^\[rag\] //p' "$CAMARA_RAG_LOG" | jq .
rm -- "$CAMARA_RAG_LOG"
```

`summary` muestra etapas, conteos, tiempos y ranking final sin cuerpos completos
ni texto de preguntas/respuestas. `off` los desactiva. No se crean tablas ni
archivos de log automáticamente. Usar `off` o `summary` en Vercel y entornos
compartidos; limitar acceso y retención. Revisar antes de compartir logs.

## Verificación del producto

Desde la raíz, con las dependencias de Node y Python instaladas:

```sh
.venv/bin/python -m pip install --require-hashes -r requirements-lock.txt
npm run lint
npm run format:check
npm test
npm run typecheck
npm run build
.venv/bin/ruff check scripts tests_python
.venv/bin/ruff format --check scripts tests_python
.venv/bin/python -m pytest
# Regresiones opcionales de navegador, escritorio y móvil:
npx playwright install chromium
npm run test:browser
```

CI comprueba pruebas web/Python/navegador, lint, formato, tipos y build. Usa
fixtures sintéticas y proveedores simulados. PGlite con pgvector aplica las
migraciones y prueba RLS como roles autenticado, anónimo y servidor.

`requirements-lock.txt` fija dependencias transitivas y hashes; Python 3.12 es
el entorno objetivo. CI instala el lock y ejecuta `pip check`. Los otros
`requirements*.txt` son entradas. OpenTelemetry API 1.46.0 con FastAPI 0.165.0
reprodujo ocho fallos de servicio (`TypeError: get_logger()`); el lock usa 1.46.1.
Para actualizarlo, editar las entradas y regenerar con uv 0.11.7:

```sh
uv pip compile requirements-dev.txt requirements-research.txt --python-version 3.12 --universal --generate-hashes --no-annotate --output-file requirements-lock.txt
```

Validar luego en un entorno Python 3.12 nuevo. La cobertura incluye YAML válido
y acotado, restricciones heredadas, texto largo sin pérdidas, métricas calculadas
a mano, RRF/reranking, citas en streaming y aislamiento de usuarios.
[retrieval-parity.json](../../tests/fixtures/retrieval-parity.json) comparte casos
entre TypeScript, Python y SQL; el contrato centraliza reglas léxicas y texto de
reranking. `retrieve_all` es el runner offline cubierto por pruebas de paridad.
Las regresiones de investigación se ejecutan aparte del pytest del producto;
ver [guía de revisión](../../REVIEWING.md).

## Despliegue

Importar el repositorio en Vercel como Next.js con Node 22.x. La integración nativa
requiere GitHub Login Connection. Sin ella, desplegar manualmente con
`npx vercel --prod --scope TU_EQUIPO_VERCEL`, reemplazando el equipo; esto no activa
actualizaciones automáticas por push. Configurar variables públicas y claves de
OpenCode/OpenAI antes de desplegar. Las lecturas y escrituras de mensajes del
usuario usan su sesión; la persistencia del asistente usa la RPC del servidor.

No configurar credenciales de producción en previews de contribuciones externas.
Las previews no ejecutan migraciones ni ingesta. `/api/health` informa variables
faltantes sin valores, pero no comprueba conectividad ni disponibilidad del corpus.
Conservar despliegue y snapshot anteriores para rollback. Antes de declarar la
demo operativa, comprobar login, selección de corpus, pregunta española,
reranking, generación y apertura de citas.

## Alcance y limitaciones

Los tests locales no auditan el Supabase desplegado ni verifican credenciales
reales o disponibilidad del corpus. Publicar código no completa la ingesta.
Las migraciones históricas permanecen intactas y las correcciones se agregan
mediante migraciones fechadas. Las operaciones administrativas y llamadas reales
son independientes de la verificación offline de la entrega.
