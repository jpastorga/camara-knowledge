# Evaluación de recuperación

Las 100 preguntas de `queries.json` son **candidatas sin revisión humana**. No constituyen un benchmark validado ni resultados. Se reservan 20 consultas para ajuste y 80 para evaluación, manteniendo juntas las traducciones de cada pregunta. Antes de experimentar, confirmar en el snapshot cuáles son respondibles y corregir `answerable`; no ajustar la recuperación con las preguntas de test.

## Procedimiento

1. Fijar un snapshot completo y registrar sus modelos, dimensiones, segmentación, manifiesto y versiones del código. Las actualizaciones crean un snapshot nuevo.
2. Crear el pool de ajuste: `python -m scripts.evaluate pool --snapshot UUID --split adjust --output artifacts/evaluation/adjust-pool.json`.
3. Un revisor humano ejecuta `python -m scripts.evaluate annotate --pool artifacts/evaluation/adjust-pool.json --annotator NOMBRE --qrels artifacts/evaluation/qrels.json`. Los grados son 0 (irrelevante), 1 (parcial) y 2 (directo); cada juicio conserva autor y fecha. Revisar también documentación fuera del pool para encontrar pasajes relevantes omitidos y agregarlos a los juicios.
4. Ajustar solo con ese conjunto y congelar configuración. Crear el pool de test con `--split test` y una ruta diferente, y anotarlo con el mismo procedimiento.
5. Ejecutar `python -m scripts.evaluate run --pool artifacts/evaluation/test-pool.json --qrels artifacts/evaluation/qrels.json --split test --output artifacts/evaluation/results`.

Los rankings utilizan exactamente los RPC SQL de producción, BM25 k1=1.5/b=0.75, 50 candidatos por índice, RRF=60 con desempate por ID, 30 candidatos para Cohere y 10 resultados. Query embeddings: texto original, RETRIEVAL_QUERY; documentos: texto y título en el campo `title`, RETRIEVAL_DOCUMENT; vectores 768 normalizados. La evaluación no traduce automáticamente consultas.

El pool conserva fragmentos, scores, ranks híbridos, uso del proveedor y tiempos. Fallos de Cohere quedan excluidos de la variante rerank; se informa además la comparación híbrida/rerank sobre las mismas consultas exitosas. Queries sin pasajes relevantes confirmados no reciben métricas de ranking. Las preguntas sin respuesta se informan por separado con confirmación humana, y la fidelidad/abstención del chat requiere una evaluación adicional.

`Recall@5` usa el total de pasajes relevantes conocidos, no solo los cinco recuperados. El pooling puede omitir pasajes relevantes: documentar esa limitación. MRR se calcula sobre los diez resultados disponibles (MRR@10). Los valores monetarios permanecen `null` hasta contar con facturación medida: las unidades de Cohere no equivalen por sí solas a dólares. Exportar la facturación real de proveedores y reportar costo de ingesta separado de consulta.

Los archivos de `artifacts/` son ignorados por Git. Compartir solo resultados y fuentes públicas auditados; los mensajes o datos de usuarios no se incluyen en los experimentos.
