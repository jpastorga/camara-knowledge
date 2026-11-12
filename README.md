# CAMARA Knowledge

Asistente sobre especificaciones oficiales de [CAMARA](https://github.com/camaraproject), con citas a commits inmutables, acceso por invitación y evaluación de recuperación para el TP de NLP de la Universidad de Palermo.

## Arquitectura

Next.js/TypeScript en Vercel → Supabase Auth + PostgreSQL/pgvector. La ingesta Python corre fuera de Vercel. Recuperación BM25 y semántica (50 candidatos cada una), RRF con constante 60, Cohere reordena los primeros 30 y el chat utiliza hasta 10 fuentes. GPT-6-Luna responde a través de OpenCode Console. Gemini embedding-001 produce vectores normalizados de 768 dimensiones.

El reranker no agrega documentos. Si falla se muestra el ranking híbrido y una advertencia; esas solicitudes no se consideran resultados de la variante con reranking en los experimentos. Los puntajes BM25, coseno, RRF y Cohere tienen escalas diferentes y no son probabilidades comparables.

## Ejecutar localmente

Requisitos: Node 22.14 o superior (hasta 24), Python 3.12 y acceso administrativo al proyecto Supabase.

```sh
npm ci
cp .env.example .env.local
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
npm run dev
```

Completar `.env.local` con la URL, clave publicable, conexión administrativa y claves privadas. Nunca subir ese archivo. El proyecto Supabase previsto es `yufyjegvaxbqaqojzpqs`.

| Variable | Uso |
| --- | --- |
| `NEXT_PUBLIC_SUPABASE_URL` | URL pública del proyecto |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Identificación del cliente; RLS determina permisos |
| `DATABASE_URL` | Migraciones administrativas, conexión PostgreSQL con SSL |
| `SUPABASE_SECRET_KEY` | Ingesta y administración, nunca en el navegador |
| `OPENCODE_API_KEY` | Respuestas del chat |
| `GEMINI_API_KEY` | Embeddings de documentos y consultas |
| `COHERE_API_KEY` | Reranking |
| `OPENCODE_MODEL` | Por defecto `gpt-6-luna` |
| `EMBEDDING_MODEL` | Por defecto `gemini-embedding-001`; debe coincidir con el snapshot |
| `RERANK_MODEL` | Por defecto `rerank-v5.0-pro` |
| `MAX_OUTPUT_TOKENS` | Por defecto 1500 |

La cuota diaria se guarda en `ck_settings` (100 por usuario inicialmente), no en la memoria de una función serverless. Cada búsqueda, incluida cada método del laboratorio, consume una consulta. El límite de pregunta es de 2000 caracteres. No hay ejecución de APIs de operadoras: el asistente consulta su documentación.

## Base de datos y acceso

Las migraciones crean tablas con prefijo `ck_`, RLS e índices pgvector. Inspeccionar la base antes de migrar; las herramientas de `scripts.admin` aplican las migraciones dentro de transacciones y registran las aplicadas. Usar una conexión administrativa real, sin el placeholder `[YOUR-PASSWORD]`. Si el host directo no es accesible por IPv6, obtener del panel la conexión del pooler de sesión.

En Supabase → Authentication → Sign In / Providers → desactivar **Allow new users to sign up**. Configurar Site URL con el dominio de producción y las URLs de redirección necesarias. El código no publica una pantalla de registro; además exige pertenencia a `ck_members` para acceder a los endpoints y al chat, incluso si el registro del proyecto sigue abierto.

Las cuentas se crean desde la herramienta administrativa; la contraseña se ingresa por un prompt oculto, nunca por argumento de shell. Para acceso perdido contactar al administrador. La aplicación no implementa un flujo público de recuperación de contraseña.

## Ingesta, evaluación y operación

Consultar las opciones con:

```sh
python -m scripts.ingest --help
python -m scripts.admin --help
python -m scripts.evaluate --help
```

El manifiesto auditado se conserva en `corpus/manifest.json`: 98 repositorios examinados, 62 incluidos, 84 APIs y 735 documentos al fijar esta versión. Para reconstruir exactamente ese corpus, usar `python -m scripts.ingest index --manifest corpus/manifest.json`; los archivos faltantes se descargan desde sus SHA fijados y se comprueba cada hash antes de indexar. Una ejecución de `discover` crea un inventario nuevo del estado actual, no reemplaza el corpus de experimentos anteriores.

El workflow **CAMARA corpus ingestion** permite descubrir/cargar el corpus manualmente. Configurar sus secretos de Supabase y Gemini. El token de GitHub del workflow permite leer repositorios públicos; para uso local configurar `GITHUB_TOKEN` con permisos de lectura. Conservar el manifiesto y los hashes para reproducir el corpus. No se versionan embeddings ni archivos descargados dentro del código: se guardan como artifacts y en Supabase.

Una carga parcial o con errores no acredita cobertura total. Cada snapshot conserva repositorio, licencia, versión, commit, ruta y fuente. El inventario incluye repositorios retirados, no documentales y excluidos con motivos. Los documentos experimentales están marcados como tales.

Ver [verificación y límites reales](docs/verification.md) y [evaluación](evaluation/README.md) para anotar consultas, producir juicios humanos y ejecutar las cuatro variantes. Las consultas candidatas no son un conjunto ya validado: no hay métricas ni conclusiones académicas hasta completar la anotación humana y ejecutar los experimentos. Las preguntas sin respuesta se analizan por separado. El cambio de modelo de embeddings exige otro snapshot; nunca mezclar vectores de modelos distintos.

## Verificación

```sh
npm run typecheck
npm test
npm run build
npx playwright install chromium
npx playwright test
python -m unittest discover -s tests_python -v
```

La suite de base ejecuta la migración real en PostgreSQL con pgvector mediante PGlite. Verifica BM25, búsqueda vectorial, filtros, RLS, restricciones de escritura y cuotas. Esto no sustituye el smoke test contra el Supabase y los proveedores reales una vez configurados.

## Publicación

Importar el repositorio GitHub en Vercel con framework Next.js y Node 22.x. La integración nativa requiere una Login Connection de GitHub en la cuenta Vercel. Si no está configurada, publicar manualmente con `npx vercel --prod --scope jpa-projects`; el despliegue manual no habilita actualizaciones automáticas por push. Configurar las variables públicas y las claves de OpenCode, Gemini y Cohere en el entorno de producción antes de desplegar. La aplicación usa la sesión de cada usuario para consultar Supabase; la clave secreta y `DATABASE_URL` no son necesarias para servir el chat, solo para administración/ingesta.

No configurar credenciales de producción en previews de contribuciones externas. Los previews no ejecutan migraciones ni ingestas. GitHub Actions ejecuta comprobación de tipos, pruebas web/Python y build. `/api/health` indica configuración pendiente sin revelar valores; no verifica conectividad ni que exista un corpus.

Conservar el despliegue anterior y el snapshot previo para rollback. Una publicación del código no equivale a una ingesta completada: verificar login, corpus, pregunta en español, reranking, generación y apertura de las citas antes de declarar la demo operativa.

## Licencias y uso de IA

El manifiesto registra la licencia de cada repositorio original; conservar atribución y avisos al redistribuir documentación. Las respuestas no reemplazan las especificaciones oficiales. La implementación fue asistida por IA; la relevancia del conjunto de evaluación debe ser revisada por personas. Consultar los términos vigentes de cada proveedor para precios y tratamiento de datos. No se envían contraseñas ni claves al modelo; sí preguntas y fragmentos públicos recuperados.
