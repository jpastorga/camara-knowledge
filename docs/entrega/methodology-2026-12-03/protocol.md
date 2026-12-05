# Protocolo del análisis metodológico

Versión editorial en español. [Original preservado](../../../evaluation/methodology-2026-12-03/protocol.md) · [Índice de entrega](../README.md).
Estado: **Evidencia histórica o auxiliar del 3 de diciembre de 2026**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

Definido antes de calcular los intervalos y tests de este directorio, 2026-12-03.

### Análisis histórico: exclusivamente exploratorio

- Entradas: rankings originales en español y preparados al inglés, con parámetros originales, corpus y qrels congelados de 2026-11-29. No usar los máximos seleccionados por los barridos como si fueran evaluaciones independientes.
- Unidad: consulta. Las dos parejas de paráfrasis conocidas se agrupan por familia; las restantes consultas forman familias individuales. Se espera n=16 consultas respondibles y 14 familias. Las cuatro sin respuesta quedan fuera de las métricas de ranking, no del reporte de abstención.
- Métricas: P@5, Recall@5, HitRate@5, MRR@10, MAP@10, nDCG@10 y Recall@10. MAP es media de AP entre consultas.
- IC 95% percentil: 20.000 remuestreos con semilla 20261203. Primario: bootstrap por familia, manteniendo juntas las paráfrasis y calculando la media por consulta. Sensibilidad: bootstrap ordinario por consulta. No interpretar estas consultas como muestra aleatoria de todas las preguntas CAMARA.
- Comparación: los seis pares de métodos, diferencia B−A y test pareado bilateral exacto por intercambio de etiquetas dentro de familias (todos los 2^14 signos). Reportar delta media, IC, mediana y victorias/empates/derrotas. Los tests dependen del supuesto de intercambiabilidad bajo la nula.
- Multiplicidad: Holm sobre los seis pares dentro de cada idioma y métrica. Añadir, como sensibilidad conservadora, Holm sobre las 84 comparaciones de ambos idiomas y las siete métricas.
- No formular H1 como preregistrada para estos datos ya observados. No concluir validación confirmatoria ni generalización a APIs no evaluadas.
- No convertir ausencia de segundo anotador en kappa=0 ni en kappa=1; el resultado es no medido.

### Estudio futuro: propuesta que todavía no fue ejecutada

- 120 intenciones: 8 APIs × 5 tipos × 3 preguntas por celda. Tipos: dato puntual, esquema, comparación de versiones, varios pasos y fuera de alcance.
- Por celda: una intención dev y dos test; total dev=40, test=80. Cada intención tiene redacción española e inglesa: 240 textos, no 240 observaciones independientes. Las 20 consultas históricas se conservan como desarrollo heredado y no se convierten en test por cambiarles la etiqueta.
- Partición por familia de necesidad informativa, agrupando paráfrasis, traducciones y seguimientos. Revisar fuga conceptual entre particiones antes de sellarlas. No generar el test como meras paráfrasis de las 20 preguntas usadas para ajustar.
- Conjunto y corpus versionados con hashes; anotación y referencias revisadas antes de ver rankings de test. Seleccionar configuración en dev, congelar código, prompts, modelos, parámetros y política de fallos, y abrir test una vez.
- H1 futura: el reranking aumenta nDCG@10 frente a híbrida. Contraste principal bilateral con delta esperado positivo, α=.05. Declarar antes de ejecutar test si es la única hipótesis primaria o parte de la familia de seis pares con Holm; no cambiar después. Las demás métricas y pares son secundarios.
- Repeticiones: 5 por intención para generación y reranking; orden de métodos y repeticiones alternado. Mantener los candidatos constantes cuando se aísle el reranker, y separar de la repetición extremo a extremo que incluye reescritura y búsqueda.
- Doble anotación independiente en al menos 24 consultas (20%), seleccionadas por API, tipo y partición antes de calcular acuerdo. Juicios iniciales separados; kappa cuadrático antes de adjudicar.
- Referencias de respuesta y unidades de afirmación humanas en una muestra estratificada. Calibrar RAGAS y DeepEval contra esos juicios, y comparar al menos dos modelos evaluadores sobre las mismas respuestas congeladas.
- Conversaciones: casos separados, con hasta seis mensajes previos reales. Evaluar tanto resolución de seguimiento como recuperación, citas y abstención en el turno final; no sumar turnos correlacionados como consultas independientes.

El tamaño 120 busca cobertura y un test mayor, pero no garantiza potencia. La diferencia mínima de interés y la variabilidad pareada deben fijarse en dev para evaluar la precisión/potencia esperada antes de abrir test.

## Alcance y limitaciones

Este documento conserva el alcance y la fecha de su estudio de origen. Las instrucciones, propuestas y plantillas no prueban que la tarea haya sido realizada. Los resultados históricos no sustituyen el test prospectivo pendiente ni una revisión humana independiente.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
