# Respuesta al criterio 2

Versión editorial en español. [Original preservado](../../../evaluation/rag-pipeline-2026-12-03/respuesta-criterio-2.md) · [Índice de entrega](../README.md).
Estado: **Evidencia histórica o auxiliar del 3 de diciembre de 2026**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

Se mantuvo el chunking estructural de OpenAPI y se agregaron experimentos para justificar las decisiones del pipeline.

- **Versiones:** se midió la redundancia en los top-10 de los cuatro métodos. En híbrida, el exceso medio de versiones por operación bajó de 4,20 a 0,20 al seleccionar la API y las versiones expresadas en la pregunta, conservando ambas cuando se comparan. El contexto medio bajó de 23.235 a 5.992 caracteres y Recall@10 se mantuvo. Es una selección experimental sobre rankings guardados, todavía no integrada al buscador.
- **Tamaño:** se compararon límites de 1500, 3000 y 6000 caracteres mediante subdivisión estructural. Híbrida obtuvo nDCG@10 de 0,5767, 0,6309 y 0,6304, respectivamente. Faithfulness, sobre tres respuestas por tamaño, fue 0,9333, 0,9333 y 1,0000. Esto respalda conservar 6000 como límite candidato de la híbrida; no demuestra un óptimo universal. Los hijos requieren juicios específicos y las etiquetas nuevas son asistidas, no una validación independiente.
- **Costo y latencia:** se reportan p50/p95 de los cuatro métodos. Híbrida con reranking tuvo p50 de 8,31 s y p95 de 9,51 s en el runner de evaluación; el costo medio informado del reranker fue USD 0,00271 por consulta. Su entrada real promedió 18.735 tokens. Los costos no registrados se declaran desconocidos.
- **Dimensiones:** se compararon 768 y 1536 con las mismas entradas y búsqueda exacta. 1536 no mejoró nDCG@10 en este conjunto y duplica las coordenadas almacenadas, lo que respalda conservar 768. La aplicación solicita esa dimensión a la API; no realiza un corte arbitrario.
- **Abstención:** los cuatro casos fuera de alcance produjeron abstención correcta en los cuatro métodos, según clasificación automática. También se probó un gate de evidencia: aceptar evidencia parcial dejó falsas admisiones; exigir suficiencia las eliminó en esta muestra, pero rechazó dos controles respondibles de semántica. No se presenta como un gate validado o integrado.
- **Citas:** se prepararon ocho pares afirmación–fuente para revisión de contenido. La precisión manual queda pendiente de los juicios humanos solicitados. La revisión automática se informa por separado y no sustituye la validación semántica de cada cita.
- **Alternativas:** se midió sensibilidad del reranker al invertir y permutar candidatos, con una repetición del orden original. Cambiaron algunos chunks y hubo una salida incompleta, aunque nDCG no cambió en los casos exitosos. También se documentó el ablation de preparación al inglés: en híbrida, nDCG@10 pasó de 0,6205 a 0,6304.

El informe completo incluye tablas, datos por consulta, scripts y limitaciones. Sigue pendiente integrar un presupuesto explícito de tokens y, si se adoptan, la selección de versiones y un mecanismo de abstención validado. Los experimentos son exploratorios sobre las consultas existentes; no se los presenta como validación en preguntas nuevas.

## Alcance y limitaciones

Las muestras son pequeñas y reutilizadas para desarrollo; los juicios de los nuevos subchunks son asistidos. Las métricas automáticas no sustituyen corrección humana de respuestas, calibración de jueces ni revisión de citas. El costo monetario total no está registrado. Las variantes de selección de versiones, gate y presupuesto de tokens no se presentan como cambios desplegados.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
