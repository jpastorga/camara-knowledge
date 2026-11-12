# CAMARA Knowledge — decisiones de implementación

Repositorio público jpastorga/camara-knowledge. Aplicación Next.js/TypeScript en Vercel, Supabase y pgvector existentes. Acceso por invitación y registro público cerrado. OpenCode Console GPT-6-Luna para generación, Gemini embedding-001 de 768 dimensiones para embeddings multilingües y Cohere rerank-v5.0-pro para reranking.

Descubrir toda la organización CAMARA; última release por API y APIs sin release como experimentales fijadas por commit. Incluir convenciones y autenticación de Commonalities e IdentityAndConsentManagement, conservar compatibilidad declarada sin inventarla. Snapshots inmutables con manifiesto, hashes, licencias, versiones y URLs por commit. Ingesta reanudable e idempotente fuera de Vercel, ejecución manual en GitHub Actions.

Comparar BM25 real, búsqueda semántica, híbrida RRF (constante 60) e híbrida con reranking. 50 candidatos por recuperador, top30 de la fusión para Cohere, top10 para chat. Si Cohere falla, advertir y utilizar híbrida; no contar ese fallback como experimento con reranking. Citas verificadas contra las fuentes actuales. Sin evidencia suficiente, abstenerse. Preguntas en español e inglés, historial privado y filtros de API/versión/snapshot.

Evaluación: aproximadamente 100 consultas, juicios humanos, ajuste separado de evaluación, Recall@5, MRR y nDCG@10; latencia/costo y al menos cinco errores analizados. No fabricar juicios ni resultados. La generación se evalúa por separado de la recuperación.

Verificación: extracción y referencias OpenAPI, deduplicación, aislamiento de versiones, reanudación, ranking estable, reranking correcto y fallos, acceso anónimo, RLS por usuario, cuotas y flujo completo desplegado. Cuotas 100 consultas por día/usuario, preguntas 2000 caracteres y respuestas 1500 tokens, configurables.

Entrega: código público, README, manifiestos reproducibles, scripts, demo en Vercel y evaluación/informe con limitaciones reales. Publicar el código y configurar variables no acredita cobertura completa ni resultados experimentales sin ejecutar la ingesta y revisión humana.
