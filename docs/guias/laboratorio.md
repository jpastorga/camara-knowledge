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
inglesa mediante `/api/prepare`, visible en la interfaz y común a los cinco
métodos. La comparación usa `/api/compare`: una recuperación BM25 y una semántica compartidas,
con los mismos 30 candidatos para LLM y Cross-Encoder. Preparación y comparación
consumen dos consultas de cuota en total. Las métricas de recuperación usan las etiquetas introducidas durante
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
una petición de generación. La evaluación generativa excluye métodos sin chunks y fallback de
reranking. Las métricas de recuperación del sistema sí incluyen el ranking
híbrido del fallback, identificado en la tabla; la exportación separa también
`conditional_reranker_metrics` para los rerankings aplicados. Cada métrica tiene 60 segundos de límite; un fallo conserva las otras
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

## Cross-Encoder en chat y laboratorio

La aplicación permite elegir **Híbrida + Cross-Encoder** y **Híbrida + LLM**.
Ambas alternativas reordenan hasta 30 candidatos híbridos y devuelven diez.
El Cross-Encoder puntúa cada pareja consulta–chunk; sus logits pueden ser
negativos y no son probabilidades. Los del LLM son puntajes derivados de posición.

El modelo inicial es `BAAI/bge-reranker-v2-m3`, multilingüe, fijado a la revisión
`953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e`. La inferencia usa un servicio Python
independiente del evaluador RAGAS para aislar dependencias y uso de memoria.
Crear un entorno separado (Python 3.12 o posterior):

```sh
python3 -m venv .venv-cross-encoder
# CPU; para GPU, instalar la variante de PyTorch compatible con el equipo.
.venv-cross-encoder/bin/python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.venv-cross-encoder/bin/python -m pip install -r requirements-cross-encoder.txt
```

Configurar en `.env.local`:

```dotenv
CROSS_ENCODER_ENABLED=true
CROSS_ENCODER_SERVICE_URL=http://127.0.0.1:8001
CROSS_ENCODER_SERVICE_TOKEN=usar-un-token-privado-propio
CROSS_ENCODER_MODEL=BAAI/bge-reranker-v2-m3
CROSS_ENCODER_REVISION=953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e
CROSS_ENCODER_MAX_LENGTH=8192
CROSS_ENCODER_DEVICE=cpu
CROSS_ENCODER_BATCH_SIZE=2
```

`npm run dev:local` inicia opcionalmente ese tercer proceso, con token propio y
puerto distinto. `CROSS_ENCODER_PYTHON` permite elegir otro entorno y
`CROSS_ENCODER_PORT` cambia el puerto local. Para ejecutarlo por separado:

```sh
.venv-cross-encoder/bin/python -m scripts.cross_encoder_service --warmup
.venv-cross-encoder/bin/python -m uvicorn scripts.cross_encoder_service:app --host 127.0.0.1 --port 8001 --no-access-log
```

El warmup descarga los pesos y comprueba una inferencia antes de usar la web.
El primer uso puede tardar más por la carga del modelo. Un proceso atiende una
inferencia por vez; si está ocupado, falta configuración o falla, el chat y el
laboratorio conservan el ranking híbrido y muestran una advertencia. El cliente
web admite hasta 60 segundos por inferencia. El servicio no necesita claves de
OpenAI/OpenCode; los otros pasos del RAG siguen usando sus proveedores.

Para probar una alternativa pequeña en inglés, configurar conjuntamente:

```dotenv
CROSS_ENCODER_MODEL=cross-encoder/ms-marco-MiniLM-L6-v2
CROSS_ENCODER_REVISION=233902d25c440f23af6f7d6e94d2946bac0bee0a
CROSS_ENCODER_MAX_LENGTH=512
```

La longitud máxima incluye consulta, documento y tokens especiales. Los pares
que exceden ese límite se truncan; `usage.rerank.truncated_pairs` registra los
índices afectados y la interfaz avisa. La exportación conserva modelo, revisión,
dispositivo, límite y tiempo. Reducir el límite puede omitir restricciones
OpenAPI y cambia la condición experimental; no comparar resultados sin declararlo.

En Vercel, alojar el servicio Python fuera del proceso Next.js y configurar
`CROSS_ENCODER_SERVICE_URL` y `CROSS_ENCODER_SERVICE_TOKEN` solo en el servidor.
Usar HTTPS para un servicio remoto y un token exclusivo. El launcher local no
publica ese servicio ni lo instala en Vercel.

### Evaluación sobre el banco de desarrollo

La [corrida de desarrollo](../estudio.md#cross-encoder-en-el-banco-de-desarrollo)
completó 40 inferencias en una RTX 5080. Los siete juicios adicionales ya se completaron y hay métricas comparables para
las 32 respondibles sobre el mismo pool ampliado. Los artefactos se verifican offline con el comando al final de esta sección.

El evaluador offline reutiliza las 40 necesidades de desarrollo, sus consultas
inglesas y los primeros 30 candidatos híbridos congelados. Calcula medias de
ranking para las 32 respondibles; las ocho negativas permanecen separadas.
Usa el BGE y la revisión indicados arriba, 8192 tokens y batch 2.
El dispositivo por defecto es CPU; `collect --device cuda` ejecuta una corrida
separada en GPU y registra el hardware y las versiones de CUDA y PyTorch.
No necesita Supabase ni claves de OpenAI/OpenCode. La primera colección descarga
los pesos de Hugging Face; conviene una caché local con espacio suficiente.

Para una nueva corrida, elegir una salida nueva bajo `artifacts/`:

```sh
.venv-cross-encoder/bin/python -m scripts.evaluate_cross_encoder collect --output artifacts/cross-encoder-new
.venv-cross-encoder/bin/python -m scripts.evaluate_cross_encoder report --output artifacts/cross-encoder-new
```

`collect --resume` continúa solo con el mismo protocolo, entradas, código y
versiones del entorno y hardware. Para reanudar GPU, conservar también `--device cuda`.
Cada consulta conserva ranking, logits, tiempo,
truncamientos y estado de fallback. La carga del modelo se mide aparte; un fallo
de carga interrumpe la colección. Los fallos de inferencia conservan el top10 híbrido.

`report` compara los cinco métodos sobre el mismo subconjunto con top10
completamente juzgado. Los pares desconocidos producen N/A y se exportan con
grado, anotador y fecha vacíos en `annotation-packet/`. Entregar únicamente ese
paquete a quienes anoten, sin el resto de la corrida. Tras añadir juicios de
relevancia, deben recalcularse los cinco métodos sobre el pool ampliado.
La corrida publicada conserva el análisis provisional y la ampliación juzgada
por separado. Para verificar la comparación vigente de los cinco métodos:

```sh
.venv/bin/python -m scripts.analyze_cross_encoder_judgments --verify --output evaluation/cross-encoder-judged
```

La verificación posterior usa el entorno de investigación, sin cargar el modelo:

```sh
.venv/bin/python -m scripts.evaluate_cross_encoder verify --output evaluation/cross-encoder-dev
```

Los nuevos artefactos permanecen separados del estudio congelado. Los pesos y la
infraestructura tienen costos de almacenamiento y cómputo; los tiempos locales
no representan la latencia de la aplicación desplegada.

## Alcance y limitaciones

Estas métricas automáticas son exploratorias, sin respuestas de referencia;
no sustituyen qrels ni revisión humana de respuestas y citas. Dos frameworks
con el mismo modelo no son dos jueces independientes. Context Utilization y
Contextual Relevancy miden aspectos distintos y sus scores no se promedian.

Las búsquedas reales requieren claves válidas, corpus accesible y saldo. La
evidencia congelada de `evaluation/` es independiente de las sesiones del
navegador. Consultar [la guía de revisión](../../REVIEWING.md) para verificarla
offline y [operación](operacion.md#verificación-del-producto) para los checks del producto.
