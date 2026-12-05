# Resumen ejecutivo

El reranking obtuvo el mayor nDCG@10 en desarrollo: **0,9145 frente a 0,6034 de
la búsqueda híbrida**, condicionado al éxito del reranker en 31 consultas.
Al incorporar el fallback híbrido en la consulta fallida, los valores sobre
32 consultas son **0,9117 frente a 0,6104**, diferencia **+0,3013**. El test de 72 consultas está congelado y sus juicios y
métricas finales siguen pendientes. El corpus comprende ocho APIs, 41
combinaciones estables API–versión y 589 chunks estructurales.

## Método y muestra

Se comparan cuatro métodos sobre las mismas **32 necesidades respondibles de
desarrollo**, agrupadas en **diez familias**, con BM25 k1=1,5/b=0,75 y RRF=60.
El sistema con reranking conserva el ranking híbrido ante un fallo. El análisis
original sobre 31 consultas queda como comparación secundaria condicionada al
éxito del reranker. Las ocho negativas son N/A para las medias de ranking.

## Resultados con fallback sobre 32 consultas

| Método                         |    P@5 |    R@5 |  Hit@5 | MRR@10 | MAP@10 | nDCG@10 |
| ------------------------------ | -----: | -----: | -----: | -----: | -----: | ------: |
| BM25                           | 0,2188 | 0,6234 | 0,8125 | 0,5672 | 0,4339 |  0,5386 |
| Semántica                      | 0,1562 | 0,4948 | 0,6250 | 0,3974 | 0,3431 |  0,4384 |
| Híbrida                        | 0,2313 | 0,6547 | 0,8750 | 0,6495 | 0,5018 |  0,6104 |
| Híbrida + reranking (fallback) | 0,3750 | 0,9172 | 1,0000 | 0,9844 | 0,8953 |  0,9117 |

En el análisis secundario condicionado a 31 rerankings exitosos,
reranking–híbrida: delta **+0,3110**, IC95% individual [0,2055; 0,3701],
p Holm-seis=0,02344 y Holm-36=0,14063. Híbrida–BM25: +0,0551,
IC95% [−0,0502; 0,2327], p Holm-seis=0,60547. Los deltas se calculan antes
de redondear. Son comparaciones exploratorias de desarrollo: no establecen
superioridad en test ni equivalencia. El techo macro P@5 según los positivos
conocidos es 0,43226 en estas 31 necesidades.
[Estadísticas originales](prospective-study-2026-12-04/dev/paired-comparisons.csv).

La exclusión del fallo amplía la ventaja observada. El
[análisis con fallback](../docs/entrega/prospective-study-2026-12-04/README.md#análisis-de-sensibilidad-con-fallback-híbrido)
reutiliza los rankings conservados. Sus intervalos y contrastes aún no se han
recalculado; los anteriores corresponden solo a las 31 consultas exitosas.

Dev contiene 1.733 pares juzgados y 69 positivos. La doble anotación cubre
377 pares de ocho de las 40 necesidades; kappa ponderado=1,00. El responsable
declaró dos anotadores humanos independientes. El acuerdo observado describe
esos archivos; no verifica por sí mismo independencia ni corrección.
[Procedencia y registro de corrección](../docs/entrega/prospective-study-2026-12-04/README.md).

## Estado y lectura de la evidencia

El test contiene **56 propuestas respondibles y 16 negativas**, con rankings
recogidos. Usa BM25 0,9/0,5 e híbrida 0,9/0,3/RRF60, consultas inglesas
congeladas y coseno exacto local. La aplicación mantiene 1,5/0,75/RRF60 y
preparación dinámica de consultas. Los 59 planes SQL medidos fueron exactos;
los planes de peticiones HTTP autenticadas no se inspeccionaron.

- [Estudio prospectivo](../docs/entrega/prospective-study-2026-12-04/README.md): evidencia actual de desarrollo y test pendiente.
- [Seguimiento A–H](../docs/entrega/followup-2026-12-04/README.md): pool ampliado, repeticiones y comparación con contexto largo.
- [Estudios históricos](README.md#estudios-anteriores): experimentos sobre 16 consultas respondibles; no se mezclan con dev actual.
- [Guía de revisión](../REVIEWING.md): comandos offline y ubicación de las fuentes.
- [Contribuciones y uso de IA](../docs/entrega/CONTRIBUCIONES.md): herramientas, procedencia y confirmaciones pendientes.

## Alcance y limitaciones

El banco de 120 necesidades y sus referencias iniciales se propusieron con
asistencia de IA. Esto puede favorecer formulaciones y patrones de evidencia
afines a los modelos de lenguaje. La revisión humana y la anotación independiente
declarada no garantizan representatividad de consultas reales. Se requiere
evaluación adicional con necesidades formuladas de manera independiente.

La afirmación principal corresponde a recuperación de chunks. La corrección del
chat, la precisión humana de citas y el funcionamiento conversacional desplegado
requieren validación independiente. Los jueces automáticos aún no tienen
calibración humana y la equivalencia de las traducciones no está validada.

El test pendiente permitiría evaluar preguntas nuevas dentro de este corpus;
no establece generalización a otras APIs o dominios. El pool de relevancia es
incompleto y los intervalos no incorporan todos los errores de anotación o
selección. El costo monetario total y la latencia desplegada tampoco están
establecidos por estas mediciones locales.
