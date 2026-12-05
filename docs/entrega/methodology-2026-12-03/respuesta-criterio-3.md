# Respuesta al criterio 3

Versión editorial en español. [Original preservado](../../../evaluation/methodology-2026-12-03/respuesta-criterio-3.md) · [Índice de entrega](../README.md).
Estado: **Evidencia histórica o auxiliar del 3 de diciembre de 2026**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

La observación es válida: el laboratorio resuelve la exploración por consulta, pero aún no acredita una validación experimental completa. Hay avances adicionales fuera de la interfaz: contamos con 20 consultas, qrels, traducciones, rankings y configuración congelados en archivos. Esas preguntas ya se usaron para ajustar, por lo que las tratamos como desarrollo, aunque su etiqueta histórica diga test.

1. **Conjunto de consultas.** Falta construir y revisar un conjunto nuevo con partición por familias de preguntas. Se propone estratificar por las ocho APIs y cinco tipos, con preguntas españolas e inglesas emparejadas y configuración congelada antes de abrir test. Una propuesta concreta es 120 intenciones: 40 dev y 80 test. El tamaño no garantiza por sí solo potencia estadística; se debe fijar una diferencia mínima de interés y estudiar la variabilidad en dev.

2. **Anotación.** Se agregó una guía de relevancia 0/1/2, ejemplos, tratamiento de versiones y adjudicación. Se amplió el pool piloto de 388 a 838 pares consulta–chunk usando top-20 y una corrida de BM25 sin preparación al inglés; el reranker conserva solo sus diez salidas archivadas. Quedan pendientes los juicios independientes de dos personas y su kappa ponderado. La confirmación de etiquetas positivas no se presenta como segunda anotación.

3. **Estadística.** Se incorporaron IC95% con 20.000 remuestreos, tests pareados exactos, corrección de Holm y tamaños de efecto para las siete métricas y ambos idiomas. Se agrupan las paráfrasis conocidas. En inglés, reranking frente a híbrida tiene delta de nDCG@10=0,3426, IC95% [0,2321; 0,4627] y p Holm=0,00146 entre los seis pares. Es un análisis exploratorio posterior, no una hipótesis preregistrada ni validación en test independiente.

4. **Jueces LLM.** La sensibilidad al orden medida en el criterio 2 no reemplaza 3–5 repeticiones de todo el conjunto. RAGAS y DeepEval usaron ambos gpt-4o-mini: son dos frameworks, no dos modelos distintos. Faltan repeticiones sistemáticas, validación contra afirmaciones anotadas por personas, referencias de respuesta revisadas y comparación con otro modelo juez. Las métricas sin referencia evalúan respaldo o relevancia, pero no garantizan corrección y cobertura de una respuesta de oro.

5. **Sistema real.** Existen pruebas de abstención de un turno, pero no conversaciones ejecutadas con historial. La muestra de citas semánticas sigue pendiente de revisión humana. Deben evaluarse seguimientos, cambios de versión y de API, fuentes del turno actual y abstención dentro de conversaciones.

Se documentaron amenazas internas, externas y de constructo, junto con sus mitigaciones. No afirmamos que el criterio esté cerrado: se completó parte de la evidencia automatizable y se dejó separado lo que requiere datos nuevos y participación real de anotadores.

## Alcance y limitaciones

Este documento conserva el alcance y la fecha de su estudio de origen. Las instrucciones, propuestas y plantillas no prueban que la tarea haya sido realizada. Los resultados históricos no sustituyen el test prospectivo pendiente ni una revisión humana independiente.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
