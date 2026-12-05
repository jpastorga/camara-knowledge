# Protocolo de comprobación del criterio de recuperación

Versión editorial en español. [Original preservado](../../../evaluation/ir-understanding-2026-12-03/protocol.md) · [Índice de entrega](../README.md).
Estado: **Evidencia histórica o auxiliar del 3 de diciembre de 2026**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

Definido antes de ejecutar los nuevos experimentos, 2026-12-03.

1. Conservar corpus, qrels, traducciones y resultados históricos. Usar las mismas 20 consultas (16 respondibles), sin presentarlas como test independiente.
2. Tokenización: diseño factorial de tokenizador ASCII original / expansión camelCase y snake_case, stemming inglés Snowball apagado / encendido, y eliminación de la lista conservadora de stopwords solo en consultas apagada / encendida. Mantener los identificadores completos y agregar sus partes antes de pasar a minúsculas. Comparar con k1=1.5,b=.75 y repetir con k1=.9,b=.5 como sensibilidad, sin volver a ajustar parámetros sobre cada variante. Registrar las seis métricas existentes y Recall@10. RRF usa k=60 en la condición original y k=30 en la ajustada. Embeddings y candidatos semánticos congelados; sin nuevas llamadas al reranker.
3. HNSW: conexión de solo lectura, un snapshot consistente para la recolección. Registrar versión, índices y planes; comparar top-50 exacto con consulta real y HNSW forzado, ef_search 40/100/200, y ef_search=100 con iterative_scan=strict_order. Cubrir filtros snapshot, snapshot+API y snapshot+API+versión cuando las consultas tienen un destino válido. Consultas con dos versiones: medir cada versión por separado. Recall de vecinos = intersección / min(50, cantidad de chunks elegibles); informar también top-10, cantidad devuelta y tiempo de ejecución del servidor. No confundir este recall con relevancia según qrels. Ajustes SET LOCAL, ninguna mutación persistente.
4. Pooling: reconstruir unión top-10 de BM25, semántica, híbrida y reranking de los archivos originales, por idioma y consulta. Registrar procedencia y grados existentes. Distinguir grado cero por exclusión de alcance de revisión semántica y de ausencia de confirmación humana. Construir cola ciega para revisión, sin inventar nuevas etiquetas ni afirmar que todos los negativos fueron juzgados exhaustivamente.
5. Entrega: informe local con resultados, metodología y límites; sin publicar ni cambiar el comportamiento de la aplicación.

## Alcance y limitaciones

El estudio es exploratorio y reutiliza consultas de desarrollo, con paráfrasis relacionadas y juicios históricos de origen asistente. La completitud formal de los qrels no acredita revisión semántica independiente. Los planes SQL medidos no representan necesariamente las peticiones HTTP autenticadas. No se integraron variantes ni se ejecutaron nuevos jueces o rerankings.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
