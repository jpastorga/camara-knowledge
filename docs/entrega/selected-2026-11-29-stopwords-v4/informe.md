# Stopwords en BM25 — experimento histórico v4

Versión editorial en español. [Original preservado](../../../evaluation/selected-2026-11-29-stopwords-v4/informe.txt) · [Índice de entrega](../README.md).
Estado: **evidencia histórica o auxiliar**. Los comandos y rutas se interpretan
desde la raíz. Los resultados vigentes están en el estudio prospectivo.

## Objetivo y método

Comparar el filtro conservador de once stopwords sobre las mismas traducciones congeladas. Los promedios usan 16 consultas respondibles históricas; las cuatro sin respuesta se informan aparte.

## Resultados

Comparación de consultas en inglés con y sin stopwords en BM25

Decisión: mantener BM25_REMOVE_STOPWORDS=false. En esta muestra el filtrado no mejora la recuperación.

Mismo snapshot, 589 chunks, 20 consultas y traducciones congeladas. Promedios sobre las mismas 16 consultas respondibles; cuatro consultas sin respuesta se informan aparte.
Lista english-conservative-v1: a, an, the, of, is, are, was, were, be, been, being.
El filtro opera solo sobre la consulta BM25. No modifica chunks, estadísticas del índice, consultas semánticas ni preguntas para reranking.

| Condición               | Método   | Recall@5 | MRR@10   | nDCG@10  | Tiempo medio |
| ----------------------- | -------- | -------- | -------- | -------- | ------------ |
| without_stopword_filter | bm25     | 0.427083 | 0.588542 | 0.579652 | 0.549 s      |
| without_stopword_filter | semantic | 0.585417 | 0.428373 | 0.497486 | 1.014 s      |
| without_stopword_filter | hybrid   | 0.679167 | 0.579167 | 0.630352 | 1.563 s      |
| without_stopword_filter | rerank   | 0.925000 | 1.000000 | 0.977727 | 7.259 s      |
| with_stopword_filter    | bm25     | 0.427083 | 0.525174 | 0.532865 | 0.530 s      |
| with_stopword_filter    | semantic | 0.585417 | 0.428373 | 0.497486 | 0.995 s      |
| with_stopword_filter    | hybrid   | 0.679167 | 0.570833 | 0.625610 | 1.525 s      |
| with_stopword_filter    | rerank   | 0.904167 | 1.000000 | 0.972492 | 7.663 s      |

Análisis:
BM25: Recall@5 permanece en 0,427083. MRR@10 baja de 0,588542 a 0,525174 y nDCG@10 de 0,579652 a 0,532865.
No hubo mejoras de MRR en ninguna consulta respondible; hubo tres regresiones. nDCG mejoró en una y empeoró en tres.
Semántica: las tres métricas de calidad permanecen iguales. Los rankings respondibles coinciden. En s18/s19 (sin respuesta) se intercambiaron vecinos de puntuación cercana entre dos llamadas de embeddings; no atribuir esa variación al filtro BM25.
Híbrida: Recall@5 permanece igual; MRR y nDCG bajan levemente.
Reranking: Recall y nDCG bajan en esta ejecución. El LLM puede variar aunque los candidatos sean iguales: estas diferencias no aíslan exclusivamente el efecto del filtro.

Ejemplos BM25:
s01: En SIM Swap 2.2.0, ¿qué unidad, mínimo, máximo y valor por defecto tiene maxAge en POST /check?
Términos eliminados: are, the, of
Diferencia MRR@10: -0.500000; nDCG@10: -0.369070.
s10: En KYC Fill-in 0.5.0, ¿cómo se codifican el país de nacimiento y la nacionalidad del cliente, y cuál se informa si tiene varias nacionalidades?
Términos eliminados: of, the
Diferencia MRR@10: +0.000000; nDCG@10: +0.003976.
s11: En KYC Tenure 0.3.0, ¿tenureDate es obligatorio y qué formato y longitud exige POST /check-tenure?
Términos eliminados: is
Diferencia MRR@10: -0.500000; nDCG@10: -0.369070.
s14: En Location Retrieval 1.0.0, ¿cómo solicito una ubicación calculada de nuevo, qué antigüedad se acepta si no la limito y en qué unidad se limita la superficie?
Términos eliminados: a, the
Diferencia MRR@10: -0.013889; nDCG@10: -0.014435.

## Alcance y limitaciones

Los resultados son exploratorios, sobre consultas usadas para desarrollo y etiquetas de origen asistente. Las confirmaciones posteriores de positivos se registran por separado; no equivalen a revisión exhaustiva de negativos. Este informe conserva su fecha y no sustituye el test prospectivo pendiente.

El primer intento se detuvo por una clave heredada de OpenAI rechazada con HTTP 401; se utilizó luego la clave válida del proyecto sin modificar archivos de entorno.
v1 completó los 20 pares: s09 tuvo dos salidas incompletas del reranker. En v2 y v3 el reranker sin filtro fue válido, pero la condición filtrada devolvió índices inválidos.
v4 conservó los 19 pares exitosos y repitió ambas condiciones de s09 con el mismo modelo, prompt, candidatos máximos y límite de salida. Ambas salidas de s09 fueron válidas. Los intentos previos están conservados; no se debilitó la validación.
La consulta s09 requirió cuatro intentos por condición. Las otras 19 consultas se ejecutaron una vez por condición. Hay 160 rankings finales válidos; los reintentos no son observaciones independientes.
Los tiempos son una medición por resultado retenido, no una estimación estable de rendimiento. Excluyen resolución del snapshot, traducción, generación y tiempo de intentos descartados.
No se solicitó traducción nueva, generación ni evaluación RAGAS/DeepEval. No se evalúa abstención generativa en este experimento.
Juicios y consultas usados durante el desarrollo; no hay test reservado. La confirmación de positivos no equivale a revisión exhaustiva de todos los negativos.
Resultados: evaluation/selected-2026-11-29-stopwords-v4/comparativa.csv
Detalle: cambios-por-consulta.csv; query-preprocessing.json; raw-records.json; execution-config.json.
Diagnóstico de las salidas finales de s09: artifacts/evaluation/stopword-rerank-diagnostic.json.

Verificación: 81 pruebas de TypeScript, chequeo de tipos, build de Next.js y 18 pruebas de navegador pasaron. Los cálculos archivados se reprodujeron para las 128 filas respondibles y 32 sin respuesta.
