# Política de anotación

Versión editorial en español. [Original preservado](../../../evaluation/prospective-study-2026-12-04/ANNOTATION.md).
Estado: guía del estudio prospectivo; los juicios del test siguen pendientes.

## Criterios

La pregunta determina el alcance. Respetar las restricciones explícitas de API y
versión. Una versión incompatible recibe 0 aunque el texto sea parecido.

- **0:** sin evidencia útil para un componente pedido; los metadatos repetidos no bastan.
- **1:** evidencia parcial útil, incluido un ejemplo que confirma solo parte de una regla.
- **2:** evidencia directa de al menos un componente solicitado; una pregunta compuesta puede tener varios chunks de grado 2.

Una celda vacía significa no juzgado y no se convierte en 0. Conservar ID estable
de anotador y fechas con zona horaria. Registrar dudas en comentarios. Pueden
proponerse chunks adicionales por ID/fuente: incorporarlos para ambos anotadores
sin revelar grados previos.

## Procedimiento

A revisa el pool completo. B revisa de forma independiente todos los candidatos
de la muestra predefinida. Trabajar por separado, sin métodos, posiciones,
scores, respuestas de referencia, notas del modelo ni etiquetas ajenas.
Conservar los originales, calcular kappa ponderado y confusión antes de discutir
y registrar adjudicador, fecha y razón de cada resolución.

La unidad de muestreo es la necesidad informativa. Mantener dependencias de
paráfrasis/versiones en los intervalos por familias. Compartir tema o un chunk
grande no demuestra por sí solo que dos necesidades sean iguales.

Una propuesta respondible sin positivos juzgados, o una negativa con positivos,
requiere revisión documentada de respondibilidad. No retirar silenciosamente
esos casos para mejorar la media.

## Alcance y limitaciones

Un pool recuperado no demuestra ausencia global de respuesta. Los relevantes
conocidos son juicios incompletos del corpus: informar cobertura sin juzgar,
límites del pool y convenciones N/A. Las métricas negativas de recuperación
no miden abstención del generador. Revisión del banco, anotación de relevancia,
corrección de respuestas, respaldo de citas y calibración de jueces son tareas
distintas. Ver [procedencia de la anotación](README.md#procedencia-de-la-anotación).
