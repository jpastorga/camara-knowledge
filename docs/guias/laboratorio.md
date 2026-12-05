# Laboratorio local con RAGAS y DeepEval

[Inicio](../../README.md) · [Configuración](configuracion.md) · [Operación](operacion.md)

## Inicio y variables

Next.js y la API Python corren localmente; Supabase mantiene corpus,
autenticación y conversaciones. OpenCode genera y OpenAI proporciona embeddings
y modelos evaluadores. Se requiere conexión a internet.

```sh
npm ci
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-lock.txt
npm run dev:local
```

Configurar `.env.local` según la [guía](configuracion.md). El launcher inicia
Next.js en `http://127.0.0.1:3000` y el evaluador en `http://127.0.0.1:8000`.
Ambos escuchan solo en loopback, terminan con Ctrl+C y se detienen si uno falla.
No instala dependencias ni modifica datos o configuración de Supabase.

Genera un token privado temporal compartido y configura `RAGAS_SERVICE_URL`.
Puede fijarse `RAGAS_SERVICE_TOKEN` en `.env.local`, sin prefijo `NEXT_PUBLIC_`.
`PORT` y `RAGAS_PORT` cambian los puertos; `RAGAS_PYTHON` selecciona Python.
`DATABASE_URL` no es necesario. Next.js necesita `SUPABASE_SECRET_KEY` para
persistencia del chat; el evaluador Python no recibe credenciales de Supabase.

Para `OPENAI_API_KEY`, el launcher prioriza un valor no vacío de los archivos
`.env` de Next.js frente al heredado de la terminal. Si no hay valor en archivos,
conserva el heredado. Reiniciar ambos procesos después de cambiar la clave.

## Comparar y evaluar

En **Laboratorio**, seleccionar **Comparar métodos**. Se prepara una sola consulta
inglesa mediante `/api/prepare`, visible en la interfaz y común a los cuatro
métodos. Las métricas de recuperación usan las etiquetas introducidas durante
esa sesión: P@5, Recall@5, Hit Rate@5, MRR@10, MAP@10 y nDCG@10.

**Evaluar con RAGAS**, **Evaluar con DeepEval** o **Evaluar con ambos** genera una
respuesta por método usando la pregunta original y los chunks de su ranking,
sin historial. Cada método evaluado reserva una consulta adicional de cuota.
Al evaluar con ambos, los dos motores reciben la misma respuesta y los mismos
chunks en el mismo orden. Repetir la evaluación genera respuestas nuevas.

| Motor    | Métrica              | Interpretación                                                     |
| -------- | -------------------- | ------------------------------------------------------------------ |
| RAGAS    | Faithfulness         | Proporción de afirmaciones respaldadas por el contexto             |
| RAGAS    | Answer Relevancy     | Relación con la pregunta mediante preguntas generadas y embeddings |
| RAGAS    | Context Utilization  | Posición de chunks útiles respecto de la respuesta generada        |
| DeepEval | Faithfulness         | Respaldo estimado por su propio procedimiento                      |
| DeepEval | Answer Relevancy     | Relevancia estimada de la respuesta                                |
| DeepEval | Contextual Relevancy | Relevancia estimada del contexto                                   |

RAGAS usa `ragas.metrics.collections`, `RAGAS_EVALUATOR_MODEL=gpt-4o-mini` y
`RAGAS_EMBEDDING_MODEL=text-embedding-3-small` por defecto. Sus embeddings de
evaluación son independientes de los vectores del corpus. DeepEval usa
`DEEPEVAL_EVALUATOR_MODEL=gpt-4o-mini` y `OPENAI_API_KEY`; no requiere embeddings.
Se ejecuta en modo LLM, sin umbrales de aprobación ni referencias de respuesta.
El adaptador desactiva telemetría y no publica resultados en Confident AI.
`requirements-ragas.txt` declara ambos motores y versiones compatibles de
`datasets` y `huggingface-hub`; el lock fija el entorno completo.

Los motores corren en paralelo y las métricas de cada motor, secuencialmente.
Los errores de un motor no anulan al otro. Las tablas incluyen definiciones,
rangos y enlaces a la documentación oficial; los scores de motores diferentes
se presentan por separado.

## Errores y exportación

Next.js comprueba sesión, membresía y cuota, y obtiene el contenido por ID y
snapshot. La API Python exige el token privado; el navegador no la llama
directamente. Si falta `OPENAI_API_KEY` o el servicio, se informa antes de gastar
una petición de generación. Se excluyen métodos sin chunks y fallback de
reranking. Cada métrica tiene 60 segundos de límite; un fallo conserva las otras
y los valores no disponibles aparecen como `—`.

**Exportar evaluación JSON** permite guardar resultados, incluso parciales o
solo DeepEval, sin anotar previamente los chunks. Incluye pregunta, snapshot,
rankings, respuestas, métricas, modelos, versiones, fecha y uso de generación.
`retrieved_contexts` conserva el texto exacto evaluado y `metric_references`, las
definiciones y URLs de ambos motores. `ragas` mantiene su nombre histórico como
contenedor por método; usar `evaluations.ragas` y `evaluations.deepeval` para
distinguir motores y estados. Los campos superiores de RAGAS se conservan por
compatibilidad. No se estima el costo USD del evaluador.

Los resultados y etiquetas son de sesión: se reinician al comparar otra pregunta,
salir o recargar. Exportarlos para conservarlos. No se agregan tablas ni
migraciones, ni se cargan automáticamente los juicios de investigación guardados.

## Alcance y limitaciones

Estas métricas automáticas son exploratorias, sin respuestas de referencia;
no sustituyen qrels ni revisión humana de respuestas y citas. Dos frameworks
con el mismo modelo no son dos jueces independientes. Context Utilization y
Contextual Relevancy miden aspectos distintos y sus scores no se promedian.

Las búsquedas reales requieren claves válidas, corpus accesible y saldo. La
evidencia congelada de `evaluation/` es independiente de las sesiones del
navegador. Consultar [la guía de revisión](../../REVIEWING.md) para verificarla
offline y [operación](operacion.md#verificación-del-producto) para los checks del producto.
