# Contribuciones y uso de IA

[Índice de entrega](README.md) · [Investigación](../../evaluation/README.md)

Declaración documental del 4 de diciembre de 2026. Los registros citados permiten
describir tareas y procedencia; las contribuciones personales no documentadas
quedan **pendientes de confirmación del alumno**. Esta página no es una firma
del alumno ni de quienes anotaron.

## Herramientas y tareas registradas

| Herramienta o recurso                                                           | Tarea documentada                                                                                                          | Evidencia y revisión                                                                                                                                                                                                        |
| ------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| OpenAI `text-embedding-3-small`, 768 dimensiones                                | Embeddings de documentos y consultas                                                                                       | [Configuración original](../../evaluation/prospective-study-2026-12-04/baseline-config.json); verificación de artefactos y métricas, sin repetir llamadas                                                                   |
| OpenCode / `gpt-6-luna`                                                         | Preparación de consultas, reranking y generación de respuestas experimentales                                              | [Informe prospectivo original](../../evaluation/prospective-study-2026-12-04/README.md), [registros A–H](../../evaluation/followup-2026-12-04/records.json)                                                                 |
| RAGAS y DeepEval con `gpt-4o-mini` en las ejecuciones históricas inspeccionadas | Evaluación automática de respaldo y relevancia                                                                             | [Informe metodológico original](../../evaluation/methodology-2026-12-03/README.md); son dos frameworks con el mismo modelo juez                                                                                             |
| Codex, según la declaración histórica                                           | Colaboración en implementación, selección de consultas, anotaciones preliminares, análisis, documentación y presentación   | [Declaración original, sección 11](../../evaluation/legacy/informe-2026-11-29.txt); no identifica archivos concretos ni una versión estable del modelo                                                                      |
| Claude Code, según la declaración histórica                                     | Script, ejecución y revisión de traducciones y respuestas de la condición inglesa; reutilización de qrels sin modificarlos | [Misma declaración original, sección 11](../../evaluation/legacy/informe-2026-11-29.txt); la revisión generativa se atribuye al asistente                                                                                   |
| Asistencia de IA en datos adicionales                                           | Propuesta del banco de 120 necesidades y referencias; juicios de subchunks                                                 | [Entrega histórica](../../evaluation/research-delivery-2026-12-03/README.md), [pipeline histórico](../../evaluation/rag-pipeline-2026-12-03/README.md); herramienta y revisión humana de cada tarea pendientes de confirmar |
| Codex en esta revisión editorial                                                | Lectura local, redacción y traducción de documentación, reorganización y verificaciones offline                            | Cambios documentales del repositorio; revisión y aprobación personal del alumno pendientes                                                                                                                                  |

La atribución de faithfulness del seguimiento a `gpt-4o-mini` deriva de la
configuración por defecto y de una revisión posterior del entorno. No se guardó
una autenticación del modelo por respuesta ni los juicios crudos por afirmación.
[Registro de entorno](../../evaluation/followup-2026-12-04/collection-environment-review.json).

## Código generado y revisión

El repositorio conserva código de aplicación, colectores, analizadores y tests;
el estudio prospectivo incluye [código registrado](../../evaluation/prospective-study-2026-12-04/recorded-code/)
y hashes de los archivos usados. Esos hashes establecen integridad y versión,
pero no quién escribió cada línea ni qué proporción generó una IA.

| Dato de contribución personal                                                                | Estado                                                                                     |
| -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| Alcance personal del uso histórico de Codex/Claude Code y modelos exactos utilizados         | Pendiente de confirmación del alumno; se conserva la declaración histórica de herramientas |
| Archivos o módulos escritos por el alumno y código generado, adaptado o aceptado de IA       | Pendiente de confirmación del alumno                                                       |
| Decisiones de diseño y análisis realizadas personalmente                                     | Pendiente de confirmación del alumno                                                       |
| Revisión de código, correcciones y pruebas ejecutadas personalmente                          | Pendiente de confirmación del alumno                                                       |
| Revisión del banco, traducciones, referencias y etiquetas históricas efectivamente realizada | Pendiente de confirmación del alumno; no inferirla de commits o nombres de autor           |
| Aprobación de esta declaración y de las versiones editoriales                                | Pendiente de confirmación del alumno                                                       |

Al completar cada fila, indicar tarea concreta, archivos o casos revisados,
corrección realizada y evidencia de la comprobación. No atribuir al alumno los
checks ejecutados por Codex en esta sesión. Esta revisión cambia documentación;
no añade código de aplicación ni etiquetas de relevancia.

## Datos y anotación

Los qrels históricos se originaron en el asistente. El registro de revisión del
usuario confirma posteriormente 32 positivos y cuatro casos sin respuesta;
no acredita una segunda anotación independiente de todos los pares.

En el estudio prospectivo, el responsable declaró dos humanos independientes,
representados por `humano-A` y `humano-B`. Se conservan la
[corrección de autoría](../../evaluation/prospective-study-2026-12-04/annotation-authorship-correction.json),
la [confirmación posterior](../../evaluation/prospective-study-2026-12-04/annotation-independence-confirmation.json)
y el [estado actual](../../evaluation/prospective-study-2026-12-04/dev/current-annotation-status.json).
Dev registra 1.733 pares para A y 377 para B sobre ocho necesidades.
Kappa=1,00 es una medida de acuerdo de esos archivos.

La descripción directa de fechas, materiales vistos, guía empleada y eventual
asistencia de IA de cada anotador sigue pendiente en el
[formulario de proceso](followup-2026-12-04/ANNOTATION_PROCESS.md). Las declaraciones
existentes se conservan sin ampliarlas. El test de 72 consultas no tiene juicios
finales y la revisión humana de citas tampoco está completa.

## Scientific Agent Skills

Los informes históricos declaran el uso de `scientific-critical-thinking` para
la revisión metodológica. Esta revisión editorial utilizó `scientific-writing`
para preservar procedencia, denominadores, incertidumbre y atribuciones. Estas
guías aportan procedimientos; no son autores, anotadores ni validadores humanos.

Referencia: Kassis, T., Agarwal, V., He, Y., Patel, D., y Brueckner, A. M. (2026).
[Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents](https://doi.org/10.48550/arXiv.2609.00065).
Los metadatos se contrastaron con [arXiv](https://arxiv.org/abs/2609.00065)
el 4 de diciembre de 2026; el registro consultado indica revisión del 2 de septiembre.

## Alcance y limitaciones

No se dispone de una contabilidad completa de uso histórico de IA ni de una
asignación comprobada de autoría por módulo. Los pendientes son información
desconocida, no ausencia de contribución o uso. Las verificaciones automáticas
comprueban consistencia e integridad; no prueban corrección de etiquetas,
independencia de personas ni revisión humana del código o de la entrega.
