# Protocolo del criterio 2

Versión editorial en español. [Original preservado](../../../evaluation/rag-pipeline-2026-12-03/protocol.md) · [Índice de entrega](../README.md).
Estado: **Evidencia histórica o auxiliar del 3 de diciembre de 2026**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

Estudio local, sin modificar la aplicación ni publicar resultados. Corpus y evaluaciones anteriores congelados.

1. Auditar redundancia entre versiones por (api, method, path) en los top-10 de los cuatro métodos. Evaluar una selección posterior al ranking: detectar API y versiones explícitas en el texto, conservar ambas versiones si se comparan y, cuando no se pide versión, preferir la más reciente disponible por unidad de evidencia (kind y section_path incluidos). No fusionar request con response ni códigos HTTP distintos. El experimento sobre rankings archivados no rellena las posiciones eliminadas: medir también cantidad de fuentes y Recall@10 para mostrar esa limitación.
2. Extraer p50/p95 de latencia, costo informado y tokens reales del reranking desde las ejecuciones originales. Diferenciar recuperación, reescritura y generación, e informar costos desconocidos como null. Los tiempos corresponden a una ejecución de cada una de 20 consultas, no a repeticiones de una misma consulta.
3. Reproducir el ablation español original frente a consulta reescrita al inglés con las mismas etiquetas. No atribuir al traductor la variabilidad adicional de un reranker no determinista.
4. Completar abstención con los cuatro casos fuera de alcance y controles respondibles, conservando respuestas, fuentes y evaluaciones. No elegir un umbral numérico sobre puntajes RRF/rangos, porque no representan una probabilidad de relevancia.
5. Tamaños: comparar 1500, 3000 y 6000 caracteres subdividiendo estructuralmente los chunks congelados, sin cortar YAML arbitrariamente. Mantener procedencia al chunk padre. Los positivos de nuevos hijos requieren juicios nuevos sobre su contenido; no propagar relevancia a todos los hijos. Si se usan juicios asistidos, declararlos y no atribuir revisión humana inexistente. Generación y faithfulness sobre la muestra fija s02, s03 y s07, con el mismo método híbrido y modelos en cada tamaño. Reportar también métricas de los tres recuperadores deterministas y mantener aparte el reranking histórico.
6. Medir sensibilidad del reranker en s02, s03 y s07 con candidatos constantes y tres órdenes: original, reverso y permutación de semilla fija. No interpretar toda variación de una llamada por orden como efecto causal de posición.
7. Preparar una muestra de afirmación-cita-fuente para revisión de contenido. La revisión del asistente y la de un juez son distintas de una revisión humana; la precisión manual solicitada queda pendiente hasta una confirmación real de las filas.
8. Justificar 768 como reducción mediante el parámetro dimensions de la API, con menor almacenamiento/cómputo vectorial y calidad medida a esa dimensión. No afirmar equivalencia con 1536 sin medirla ni ahorro de tokens facturados por reducir dimensiones.

## Alcance y limitaciones

Las muestras son pequeñas y reutilizadas para desarrollo; los juicios de los nuevos subchunks son asistidos. Las métricas automáticas no sustituyen corrección humana de respuestas, calibración de jueces ni revisión de citas. El costo monetario total no está registrado. Las variantes de selección de versiones, gate y presupuesto de tokens no se presentan como cambios desplegados.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
