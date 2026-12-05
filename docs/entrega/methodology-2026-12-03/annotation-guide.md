# Guía de anotación de relevancia y respaldo

Versión editorial en español. [Original preservado](../../../evaluation/methodology-2026-12-03/annotation-guide.md) · [Índice de entrega](../README.md).
Estado: **Evidencia histórica o auxiliar del 3 de diciembre de 2026**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

Versión 1, 2026-12-03. Aplicable a la evaluación futura y al piloto de doble anotación. No cambia los juicios históricos.

### Relevancia de un chunk para una pregunta

Leer la pregunta, identificar API, versión y componentes pedidos. Leer el chunk completo y su procedencia. No inferir hechos técnicos desde conocimiento externo ni desde resultados de otros métodos. El documento fuente puede consultarse para aclarar contexto, registrando esa consulta; no atribuir al chunk hechos que solamente aparecen fuera de él.

| Grado          | Regla                                                                                                       | Ejemplo                                                                                                          |
| -------------- | ----------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| 0, irrelevante | No aporta evidencia solicitada, tiene API/versión incompatible o contiene solamente metadatos sin respuesta | Pregunta sobre maxAge de SIM Swap 2.2.0 y chunk de otra versión, aunque la definición coincida                   |
| 1, parcial     | Ejemplo, indicio o evidencia útil que requiere inferir una regla no declarada                               | Un ejemplo muestra tenureDate con diez caracteres, pero no declara su obligatoriedad, formato o longitud exigida |
| 2, directa     | Declara explícitamente al menos un componente técnico pedido, en el alcance correcto                        | El esquema requerido declara tenureDate, format=date y minLength=maxLength=10                                    |

El grado 2 no significa que un solo chunk responda todos los componentes de una pregunta compleja. Varios chunks pueden recibir 2 por respaldar partes diferentes. Los ejemplos no se convierten automáticamente en restricciones del contrato.

Si una pregunta compara dos versiones, cada una puede aportar un chunk de grado 2. Una tercera versión no nombrada no sirve para sustituirlas. Si no se pidió versión, registrar la política fijada para esa consulta antes de anotar; no inventar una preferencia por la versión que recuperó un método.

`null` significa **no juzgado**, no grado 0. Si falta contexto o el chunk es ilegible, dejarlo pendiente e indicar por qué. No completar automáticamente todos los desconocidos con cero.

Para marcar una consulta como fuera de alcance, revisar si pide información ausente del corpus, como datos reales de un abonado o tarifas. Un top-k vacío no basta para demostrar ausencia global. Conservar una justificación del alcance revisado.

### Procedimiento ciego e independiente

1. Preparar un pool común sin duplicados por consulta y snapshot. Conservar la procedencia de método y posición en un archivo de auditoría que los anotadores no vean.
2. Presentar solo pregunta, metadatos necesarios, fuente y contenido. No mostrar método, score, ranking, etiqueta previa, respuesta del sistema ni juicios del otro anotador. Orden reproducible por semilla, independiente del ranking.
3. Cada anotador trabaja por separado con esta guía. Registrar ID real o seudónimo estable del anotador, fecha, grado, motivo y una evidencia textual breve.
4. Sellar por separado las rondas A y B antes de comparar. En el estudio futuro, seleccionar al menos 24 de 120 consultas para doble anotación, por API, tipo y partición. Los 24 pools completos se juzgan por ambos: el 20% se refiere a consultas, no a 24 chunks.
5. Reportar cantidad de consultas y pares de juicios, distribución de grados y tabla de confusión. Calcular kappa de Cohen con pesos cuadráticos sobre los grados originales, antes de adjudicar.
6. Calcular IC remuestreando consultas completas, no cada par consulta–chunk como si fuera independiente. Informar también acuerdo exacto y sensibilidad con pesos lineales. La abundancia de ceros puede ocultar desacuerdos sobre relevantes; reportar esa distribución.

La confirmación de etiquetas positivas ya propuestas no equivale a una segunda anotación independiente. Dos modelos tampoco son dos anotadores humanos.

### Kappa y desacuerdos

Para grados 0,1,2 se usan pesos de desacuerdo w(i,j)=(i−j)²/4. Kappa ponderado es 1 menos el desacuerdo observado dividido por el esperado según las marginales. Si el desacuerdo esperado es cero, kappa es indefinido: se informa N/A con las distribuciones, no 1 por conveniencia.

Tras calcular acuerdo, revisar desacuerdos mediante discusión fundada en el contrato o con un tercer adjudicador. Registrar grado final, responsable, fecha y motivo. No sobrescribir los grados iniciales: sirven para medir acuerdo. Las métricas finales utilizan los qrels adjudicados y el reporte distingue esa versión de los originales.

### Respuestas de referencia y afirmaciones

En una muestra estratificada, una persona redacta una respuesta de referencia contra las especificaciones y otra la revisa. Conservar afirmaciones atómicas, unidades, condiciones, campos, versión y fuentes. El borrador producido por un asistente no se declara respuesta de oro humana sin esa revisión.

Para calibrar jueces, congelar las respuestas del sistema y dividirlas en afirmaciones técnicas. Dos anotadores evalúan cada afirmación como respaldada, parcial, no respaldada o incierta frente a los chunks concretos. No asumir que una respuesta fluida o una cita numéricamente válida es correcta.

Calcular la proporción humana de afirmaciones respaldadas por respuesta y compararla con faithfulness sobre esas mismas respuestas. Reportar Spearman con IC por consulta; si hay decisiones binarias a nivel de afirmación, reportar también confusión, precisión, recall y acuerdo. Una correlación alta no implica ausencia de sesgo de escala ni calibración perfecta.

La precisión de citas evalúa la relación entre afirmación y fuente citada. Cuando varias fuentes respaldan partes de una afirmación compuesta, separar afirmaciones atómicas o declarar explícitamente si se juzga respaldo conjunto. No penalizar arbitrariamente cada fuente individual por no contener la comparación completa de versiones.

### Archivos de este directorio

`expanded-pilot-pool-blind.json` presenta contenido sin métodos ni etiquetas históricas. Los archivos `annotator-A-template.json` y `annotator-B-template.json` son **plantillas vacías**, no juicios obtenidos. El piloto usa consultas históricas; no es el test futuro ni acredita el 20% de ese conjunto aún no construido.

## Alcance y limitaciones

Este documento conserva el alcance y la fecha de su estudio de origen. Las instrucciones, propuestas y plantillas no prueban que la tarea haya sido realizada. Los resultados históricos no sustituyen el test prospectivo pendiente ni una revisión humana independiente.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
