## 1. Búsqueda de información técnica<br>sobre APIs <em>CAMARA</em>

45 segundos. Presentar una solución de recuperación para desarrolladores que consultan contratos de APIs. Entrada: pregunta técnica y filtros opcionales. Salida: chunks con puntajes, versión y fuentes; opcionalmente una respuesta citada.

Se implementaron ocho APIs, 41 combinaciones API-versión y 589 chunks. El experimento del 29 de noviembre usa 20 consultas y cuatro estrategias; los promedios corresponden a las 16 respondibles. Reranking obtuvo mejores promedios, sin demostrar superioridad general. El criterio de éxito es recuperar evidencia pertinente y compatible con la versión, con trazabilidad y métricas compartidas.

El corpus está fijado al snapshot del 25 de noviembre. La generación se evalúa aparte. Diferenciar implementación, evaluación exploratoria y resultados generales. El uso de IA y el alcance de la revisión del usuario se documentan en el informe.

## 2. Respuestas con respaldo

1 minuto. CAMARA publica contratos de capacidades de redes
              de telecomunicaciones. El asistente consulta documentación; no
              ejecuta APIs de operadoras. El caso motivador fue una pregunta
              sobre cambio de SIM cuya respuesta se centró en Device Swap. La
              depuración identificó filtros y problemas de representación: no
              atribuir todo al generador.

Lewis et al. (2020) estudian la combinación de memoria documental
              externa y generación. Nuestro proyecto aplica el principio
              mediante recuperación y prompting; no reproduce el entrenamiento
              conjunto del artículo original. Las citas permiten auditar, pero
              no certifican por sí mismas respaldo de las afirmaciones.

No hay una comparación controlada con un LLM sin RAG. La
              complementariedad léxico-semántica es una hipótesis, no un
              resultado establecido.
              Lewis et al., 2020, RAG.

Cómo se manifestó el problema en los resultados

La consulta evaluada exige una versión exacta. Sin filtros, los
              buscadores pueden encontrar chunks semánticamente cercanos de
              otra versión o de otra API. En la medición, el primer resultado
              BM25 pertenecía a KYC Fill-in y la búsqueda semántica encontró el
              primer chunk relevante de SIM Swap 2.2.0 recién sexto. La
              similitud temática no garantiza cumplimiento contractual.

Explicación oral: «Resolver la intención y respetar la versión son
              dos requisitos diferentes. Por eso evaluamos evidencia concreta y
              no solo que aparezca el nombre de la API».

## 3. El corpus seleccionado

1 minuto y 15 segundos. Son 41 contratos API-versión, no 41
              APIs distintas. Las cantidades suman 41. La versión mayor incluida
              no necesariamente coincide con el último release existente en
              Internet.

La política de estabilidad implementada exige versión numérica sin
              sufijos de prerelease y banderas experimental/prerelease
              desactivadas. Por eso incluye releases 0.x sin marca experimental;
              estable aquí no significa major mayor o igual a uno. La licencia
              registrada es Apache-2.0.

La selección cubre fraude, identidad y localización. KYC Tenure se
              refiere a la continuidad de la suscripción y su identificador, no
              simplemente a la edad de la cuenta. Algunos repositorios cambiaron
              de nombre: el catálogo preserva aliases y releases históricos.

Existe un manifiesto global histórico de 735 documentos, pero no
              es el corpus activo de la presentación. Fuentes:
              corpus/selected-manifest.json, selected-versions.json y sus cachés
              oficiales.
              CAMARA Project.

Control del diagnóstico histórico de SIM Swap

En el diagnóstico histórico, los cuatro métodos utilizaron el
              mismo snapshot y una sola pregunta. La condición sin filtros buscó
              entre los 589 chunks sin
              filtrar API o versión; solo se consideró relevante evidencia de
              SIM Swap 2.2.0. Como control, se repitió la búsqueda filtrando esa
              API y versión: quedaron 18 candidatos y todos alcanzaron Recall@5
              = 1.

El nombre de la versión dentro de la pregunta es texto para el
              buscador; no activa el filtro estructurado de la interfaz. Las
              cifras de un experimento filtrado y uno sin filtros no deben
              mezclarse.

Procedencia técnica

La trazabilidad conserva release, SHA del commit, ruta, hash y URL inmutable por documento. El parser también soporta Markdown, pero ese formato no integra el snapshot actual. El diagnóstico histórico de una pregunta y su control filtrado son antecedentes; la comparación histórica del 29 de noviembre usó 20 consultas, con promedios sobre las 16 respondibles. La diapositiva 14 presenta el dev prospectivo de 32 respondibles con fallback.

## 4. Preparación y búsqueda

1 minuto y 20 segundos. Ingesta y consulta tienen ciclos de
              vida distintos. La ingesta comprueba hashes, resuelve referencias,
              calcula embeddings en lotes de 32 y construye postings. COPY y una
              transacción publican el snapshot completo; la caché reutiliza
              embeddings idénticos.

Next.js media entre navegador y proveedores. Verifica sesión,
              membresía y cuota; Supabase aplica RLS. La recuperación combina
              BM25 y similitud coseno en paralelo. OpenCode prepara la consulta,
              reordena y genera. OpenAI calcula también el embedding de la
              consulta online; el diagrama agrupa ese acceso con el proveedor de
              embeddings.

FastAPI es local para la evaluación; no se despliega
              automáticamente con Vercel. Si se eligen ambos motores reciben una
              sola respuesta generada y los mismos chunks. El código actual no
              usa FAISS, Sentence Transformers, Ollama ni Cohere: son
              alternativas de documentos históricos. Las versiones web provienen
              de package-lock.json.

Dónde se hicieron las mejoras y las mediciones

La corrección de chunks se realizó en la ingesta Python, antes de
              crear embeddings y postings. Cambió la evidencia disponible para
              los cuatro métodos por igual; no fue un ajuste exclusivo del
              reranker. Cada transformación de ingesta tiene versión y produjo
              un snapshot nuevo.

El experimento histórico de 20 consultas utilizó el recolector Python
              scripts.camara.retrieval.retrieve_all y los RPC reales de Supabase,
              con embeddings OpenAI y reranking OpenCode. La tabla de la
              diapositiva 14 suma las etapas de recuperación medidas
              secuencialmente; se procesaron dos consultas concurrentes. Esos
              tiempos excluyen resolución de snapshot, navegador, autenticación
              y generación. La web, en cambio, ejecuta BM25 y búsqueda densa en
              paralelo: su tiempo de pared no es directamente comparable.

Componentes y versiones

Web: Next.js 16.4.6, React 19.3.1 y TypeScript 5.9.3. Ingesta Python con PyYAML y psycopg. PostgreSQL conserva chunks, metadatos, postings y estadísticas BM25; pgvector almacena embeddings e índice HNSW. Supabase Auth, RLS y cuotas controlan acceso. Next.js orquesta RPC, reranking y streaming SSE. El servicio FastAPI local ejecuta RAGAS y DeepEval. La consulta online también calcula un embedding en OpenAI.

Implementación publicada y pruebas

El código publicado separa catálogo, chat/historial y comparación en hooks y componentes. Los contratos de tokenización, RRF y texto del reranker comparten configuración y pruebas de paridad. La persistencia de respuestas usa una RPC exclusiva del servidor que verifica propietario e invitación; los clientes no pueden insertar assistant ni actualizar mensajes. Las migraciones están versionadas: su publicación no demuestra su aplicación a una instancia remota.

Verificación de software antes de publicar: 103 tests TypeScript, 65 tests Python de producto y 22 tests de navegador; además, 19 tests de investigación y recálculo de 320 pares consulta–método para la publicación de evidencia. Estas pruebas no son nuevas consultas del benchmark.

## 5. De documentos a chunks

Guion breve para explicar la mejora

1 minuto y 20 segundos. «Convertimos cada especificación
              en chunks que el buscador puede recuperar por separado.
              Incorporamos las definiciones referenciadas y separamos qué hace
              la operación, qué recibe y qué devuelve. Si una sección es grande,
              la dividimos conservando campos y restricciones. Evitamos duplicar
              definiciones ya incluidas y mantenemos la procedencia de cada
              chunk. El corpus resultante tiene 589 chunks, de hasta 6000
              caracteres. No usamos un LLM para decidir los cortes».

Diagnóstico del problema original

Se indexaba la operación con modelos expandidos y también los
              mismos schemas por separado. Los fragmentos breves duplicados
              podían ocupar los primeros puestos y dejar fuera la explicación
              del endpoint. Los bloques grandes se cortaban por longitud sobre
              YAML serializado, con hasta 200 caracteres de overlap; esos cortes
              podían dividir estructuras. El resolvedor de referencias tenía
              además un límite de profundidad de 14 que recortaba partes válidas
              de modelos de ubicación, incluidas restricciones required.

Qué se cambió, paso por paso

Resolver referencias: expandir $ref locales y a otros
                archivos del repositorio, detectar ciclos y conservar
                referencias no resolubles. Se elevó el límite de profundidad a
                64 para cubrir los modelos anidados observados.
              
              
                Deduplicar evidencia: omitir como chunk independiente un
                schema solo cuando ya quedó expandido completamente dentro de
                una operación. Se conservaron los no referenciados, cíclicos o
                incompletamente resueltos.
              
              
                Separar por función: producir overview de operación,
                requestBody y una sección por cada código de response. Evitar
                mezclar éxito con errores o entrada con salida en un mismo
                bloque.
              
              
                Acotar sin cortar el YAML: agrupar campos completos hasta
                6000 caracteres; si no caben, descender por objetos o elementos
                de listas. Repetir contexto y restricciones cercanas cuando
                caben, conservando las originales como evidencia. Un texto
                individual demasiado largo se continúa en text_part numeradas;
                en el corpus activo no fue necesario.
              
              
                Conservar procedencia: incluir API, versión, kind y
                section_path; en operaciones, método, ruta y operationId. Cada
                registro conserva URL al SHA fuente. No hay overlap fijo entre
                chunks OpenAPI.
              
              
                Reindexar de forma versionada: cambiar PIPELINE_VERSION a
                structural-openai-v4-semantic-sections, regenerar embeddings y
                postings afectados y publicar un snapshot completo en una
                transacción. El anterior queda disponible para comparación.

Ejemplo concreto

SIM Swap 2.2.0, POST /check, genera un overview que explica la
              comprobación, un request que define maxAge en horas y una
              respuesta 200 que define swapped. La consulta de las últimas 24
              horas requiere unir evidencia del request y de la respuesta. El
              metadato de endpoint se conserva aunque el chunk solo contenga
              una de esas secciones.

Evolución y verificación

Los tres snapshots tienen las mismas 8 APIs y 41 versiones:
              original v2, 578 chunks; operaciones v3, 322; secciones v4, 589.
              v3 eliminó duplicados y v4 separó unidades más específicas y
              amplió la resolución de modelos. El aumento final es granularidad,
              no incorporación de nuevas APIs.

En v4 hay 55 overview, 71 request, 413 response y 50 schema. Se verificó YAML válido, máximo de 6000 caracteres y conservación de campos de las operaciones de las 41 especificaciones. Mediana de 1420 caracteres, media de 1701 y máximo de 5985. La suite de producto registrada en esa etapa pasó 65 tests Python, con referencias, restricciones, límites y reconstrucción de textos largos. Los 55 tests mencionados en la auditoría anterior correspondían a esa etapa histórica.

El parser Markdown histórico mantiene hasta 200 caracteres de
              overlap para bloques largos; el snapshot activo contiene OpenAPI y
              usa la nueva estrategia. La auditoría no certifica toda extensión
              ni todo archivo externo de los repositorios.

Límite de la conclusión

La corrección histórica cambió conjuntamente deduplicación, referencias y segmentación; no permite atribuirle una mejora causal a un solo factor. El estudio posterior de tamaños sí compara subdivisiones estructurales de las unidades actuales, manteniendo las consultas y la configuración de recuperación. Esa comparación tiene sus propios límites y juicios asistidos.

Comparación posterior: 1500, 3000 y 6000 caracteres

Con las mismas 16 consultas respondibles en inglés, BM25 k1=1,5/b=0,75, 768 dimensiones y RRF=60, se obtuvieron 1163, 763 y 589 chunks. nDCG@10 de híbrida: 0,5767 / 0,6309 / 0,6304; faithfulness de tres respuestas híbridas: 0,9333 / 0,9333 / 1,0000. El salto entre 3000 y 6000 en nDCG es solo 0,000521. Esto respalda conservar 6000 como candidato del pipeline híbrido, sin declarar un óptimo universal.

Se subdividieron los chunks existentes; no se reingestaron documentos agrupándolos de cero. Para hijos de chunks positivos se generaron juicios asistidos limitados por el grado del padre; no son anotaciones humanas independientes. Cambiar la granularidad también cambia el ideal de nDCG. La generación cubre solo s02, s03 y s07 y no se repitió reranking para cada tamaño.

Tabla publicada de tamaños, recuperación y faithfulness.

## 6. De texto a vectores

Guion breve

1 minuto. «Un embedding representa el texto mediante números. Usamos el mismo modelo para chunks y consultas, de modo que podamos compararlos en el mismo espacio. Cada vector tiene 768 valores. Para los chunks enviamos título y contenido; para la consulta, el texto de búsqueda. Ordenamos los resultados por similitud coseno y conservamos los textos y las fuentes en PostgreSQL con pgvector».

Qué significa normalización L2

Ajustamos la escala de los vectores sin cambiar su dirección. Para un vector no nulo, dividimos cada componente por su longitud: norma L2 = raíz de la suma de los cuadrados de sus componentes. El resultado tiene longitud 1.

Ejemplo didáctico, no un embedding real: [3, 4] tiene longitud raíz(3² + 4²) = 5. Al dividir por 5 queda [0,6; 0,8], cuya longitud es 1. El código comprueba componentes finitos y norma no nula antes de normalizar.

Como la similitud coseno ya divide por las longitudes, normalizar ambos vectores no cambia esa similitud, salvo pequeñas diferencias numéricas. Con vectores de longitud 1, el coseno coincide con su producto escalar. No se presenta la normalización como una mejora de calidad medida.

Cómo se calcula la similitud

sim(q,d) = [e(q) · e(d)] / [‖e(q)‖ × ‖e(d)‖]. El rango matemático es de −1 a 1. Un valor mayor indica mayor cercanía vectorial; no expresa probabilidad de que el chunk responda correctamente ni de que respete la versión solicitada.

El SQL devuelve 1 menos la distancia coseno de pgvector y ordena por esa distancia. El código rechaza snapshots cuyo modelo o dimensión no coincidan con la configuración de consulta.

Almacenamiento e índice

Los vectores se guardan como vector(768), junto al texto y sus metadatos. Existe un índice HNSW con vector_cosine_ops. En el estudio SQL de solo lectura, el cuerpo de ck_search_dense eligió filtrado por metadatos y ordenación exacta en los 59 casos y coincidió con la referencia exacta. No se verificó el plan interno de cada petición HTTP autenticada; el plan puede cambiar con permisos, volumen y estadísticas.

Usamos la base existente para mantener filtros, recuperación y permisos juntos y evitar sincronizar otro almacén vectorial. Es una decisión de implementación, no una superioridad demostrada frente a otras arquitecturas.

Qué se midió y qué queda abierto

Se compararon posteriormente 768 y 1536 dimensiones a partir de los mismos embeddings nuevos de 1536 y normalización L2 en cada variante. nDCG@10 semántico: 0,4975 frente a 0,4726; híbrido: 0,6304 frente a 0,6099. 1536 duplica las coordenadas y no mejoró nDCG en esta muestra; otras métricas cambian, por ejemplo Recall@5 híbrido sube con 1536. La aplicación solicita dimensions=768 al proveedor; no recorta un vector recibido. No se declara superioridad universal ni reducción del costo por tokens.

Al mejorar los chunks se mantuvieron modelo, dimensiones, normalización y similitud coseno. Los cambios de recuperación no demuestran una mejora del modelo de embeddings ni del índice.

Ejemplo s07 del conjunto histórico de 20 consultas: al pedir emailMatchScore de KYC Match 1.0.0, la búsqueda semántica priorizó otras versiones y ubicó la definición correcta séptima. Esto ilustra que cercanía de significado y compatibilidad de versión son criterios diferentes.

Documentación: OpenAI, embeddings. Implementación y resultados: src/lib/providers.ts, scripts/camara/retrieval.py, migración ck_search_dense y evaluation/selected-2026-11-29/rankings.json.

HNSW: qué se midió

pgvector 0.8.2; ef_search=40 e iterative_scan=off. El índice abarcaba 1489 chunks de tres snapshots; el snapshot estudiado tenía 589. Se midieron 20 casos con snapshot, 19 con API y 20 con API+versión, usando embeddings congelados y transacciones REPEATABLE READ READ ONLY. Los ajustes fueron SET LOCAL y no persistieron.

Recall ANN@50 compara la intersección de vecinos aproximados y exactos, dividiendo por min(50, chunks elegibles). Es fidelidad del índice, no Recall de relevancia frente a qrels. Al forzar HNSW con ef=40 fue 0,5510 / 0,5874 / 0,4396 para snapshot / API / API+versión. Con ef=100 e iterative_scan=strict_order fue 0,9850 / 1,0000 / 1,0000. Completar 50 resultados u ordenarlos estrictamente no convierte ANN en búsqueda exacta.

Se justifica conservar la búsqueda exacta para el corpus filtrado actual. La función publicada no fuerza permanentemente ese plan ni modifica ef_search; hay que repetir la comparación al crecer los datos. Las medianas del cuerpo SQL fueron 4,7835 ms / 0,791 ms / 0,2115 ms, una ejecución por caso con carga y calentamiento no controlados. No son latencias web ni una comparación estadística de rendimiento.

Resumen ANN · Planes de la función real · Comparación de dimensiones.

## 7. Cuatro estrategias de búsqueda

1 minuto y 20 segundos. La aplicación conserva el tokenizador ASCII en minúsculas [a-z0-9_]+: phoneNumber se convierte en phonenumber y check_sim_swap permanece completo. No separa identificadores ni aplica stemming. Sí existe un flag de stopwords para la consulta BM25, apagado por defecto; utiliza una lista conservadora de once palabras. Los identificadores exactos siguen siendo útiles, pero «phone number» no coincide léxicamente con phoneNumber.

En la fórmula tf es frecuencia del término en el chunk, |d| su
              longitud, avgdl la media, k1 la saturación y b la normalización de
              longitud. IDF(t)=ln(1+(N−df+0,5)/(df+0,5)). Los términos de
              consulta se deduplican. N y df se calculan por snapshot; los
              filtros seleccionan por API y versión.

La búsqueda semántica puede confundir SIM Swap y Device Swap
              porque representan conceptos relacionados. Híbrida y rerank buscan
              mejorar selección, pero deben compararse con iguales consultas,
              filtros y juicios. En la web las búsquedas corren en paralelo; el
              recolector offline mide sus etapas secuencialmente.
              Robertson y Zaragoza, 2009.

Lectura por método del diagnóstico previo

BM25: encontró primero un chunk ajeno de KYC y el overview
              pertinente en posición 2; recuperó 1 de los 3 relevantes en el top
              5. Semántica: el primer relevante apareció en posición 6 y
              quedó fuera de Recall@5. Híbrida: situó el overview
              pertinente cuarto y una respuesta directa octava.
              Híbrida + reranking: llevó los tres relevantes a las
              primeras tres posiciones.

Los puntajes de BM25, coseno, RRF y rerank tienen escalas
              diferentes. Las métricas se calculan a partir de la relevancia y
              posición, no comparando directamente esos scores. Los grados
              de ese diagnóstico histórico eran provisionales de IA.

Cómo interpretar los puntajes del laboratorio

BM25: puntaje no negativo, sin máximo universal ni umbral
              fijo de corrección. Depende de las coincidencias, la frecuencia y
              rareza de los términos y la longitud del chunk. Un valor como
              21,2344 solo sirve para compararlo con otros resultados de la misma
              consulta y corpus; no significa 21 % de acierto.

Semántica: similitud coseno entre −1 y 1. Cuanto más cerca
              de 1, mayor similitud entre consulta y chunk. No indica la
              probabilidad de que la respuesta sea correcta.

Híbrida: suma los aportes RRF de BM25 y semántica:
              1 / (60 + posición) por ranking. Con dos listas, el
              máximo es 2 / 61 ≈ 0,03279, cuando el chunk aparece
              primero en ambas. Si aparece en una sola, recibe un solo aporte.
              No es un porcentaje ni una similitud coseno.

Híbrida + reranking: el modelo elige el orden final y la
              aplicación asigna 1 / posición: 1; 0,5; 0,333; …;
              0,1 para los diez puestos. El primero siempre recibe 1, aunque
              pueda ser irrelevante. Es un puntaje derivado de la posición, no
              confianza del modelo.

Comparación entre estrategias: los puntajes brutos tienen
              escalas distintas. Recall@5, MRR@10 y nDCG@10 evalúan los rankings
              contra los mismos juicios de relevancia y permiten compararlos.

Fórmula y parámetros de BM25

BM25=∑t∈qIDF(t)tf·(k1+1)tf+k1·(1−b+b·|d|avgdl)
                k₁ = 1,5 · b = 0,75 · TF, DF y longitud por chunk

Ejemplo de consulta: «¿Cómo puedo saber si un dispositivo cambió la SIM card?». BM25 encuentra términos como SIM y card; la búsqueda semántica agrega comparación por significado. Ninguna señal garantiza por sí sola API, versión o cobertura correctas. BM25 no traduce ni resuelve sinónimos; la búsqueda semántica puede confundir contratos cercanos; la híbrida puede combinar ruido y el reranking añade latencia y costo.

Ablación del análisis léxico

Se cruzaron tokenizador original/expandido, stemming apagado/encendido y stopwords apagadas/encendidas. La expansión separa camelCase y snake_case antes de convertir a minúsculas y conserva el identificador completo. El stemming Snowball inglés 3.0.1 se aplica a palabras y partes; el identificador compuesto completo se conserva sin stemming. Documentos y consultas reciben el mismo análisis; se recalculan frecuencias y longitudes de BM25. La eliminación de stopwords se limita a la consulta, reproduciendo el flag implementado.

La tabla mantiene k1=1,5 y b=0,75: nDCG 0,5797 original, 0,5329 con stopwords, 0,5359 con expansión sola y 0,5910 con expansión+stemming. Esta última aumenta Recall@10 de 0,7104 a 0,7917. El resultado negativo de expansión sola también debe informarse.

Como sensibilidad, con la pareja k1=0,9 y b=0,5 fija, original logra nDCG=0,6099 y expansión+stemming 0,6789, con Recall@10 de 0,7604 a 0,8333. No se debe atribuir al tokenizador una comparación que cambie también k1 y b. No se barrió de nuevo toda la grilla para cada tokenizador ni se ejecutó reranking nuevo. Dejar apagadas las stopwords tiene evidencia para la condición original, no una regla universal.

Estos resultados pertenecen al índice experimental local, no a la implementación publicada. Integrarlo exige alinear TypeScript, Python y SQL, reingestar y validar con consultas nuevas.

Peso por campos, alternativa pendiente

BM25F permitiría ponderar título, path y descripción por separado, con estadísticas y normalización por campo. Otra ablación sería quitar solo las claves del envoltorio api/kind/data del texto indexable, conservando intacto el YAML mostrado como evidencia. No se deben borrar indiscriminadamente phoneNumber, required, minimum o format: expresan el contrato. No se implementó ni se midió BM25F.

Factorial completo de tokenización · Interpretación y límites.

## 8. Combinar y reordenar resultados

1 minuto y 20 segundos. RRF suma posiciones recíprocas
              desplazadas por la constante. No promedia ni normaliza scores
              originales. Si el chunk no aparece en una lista no recibe aporte
              de ella. En el ejemplo A supera a B por su mejor posición
              conjunta; C recibe un solo aporte. La constante 60 suaviza las
              diferencias. Es la configuración implementada, no un óptimo
              calibrado.

El reranker es un LLM invocado mediante API Responses de OpenCode;
              no es un cross-encoder entrenado en el proyecto. Recibe la
              pregunta y los candidatos y devuelve min(10,n) índices únicos. Se
              validan tipo entero, rango y unicidad; los textos e IDs originales
              se preservan. Su score 1/posición expresa orden, no confianza ni
              probabilidad.

Ante fallo se devuelve híbrida con advertencia y la variante
              rerank se excluye del experimento. Diferenciar fusión de ranking,
              refinamiento de ranking y generación.
              Cormack, Clarke y Büttcher, SIGIR 2009.

Diagnóstico previo de RRF y reranking

Ese diagnóstico histórico usó grados [1, 2, 2] para overview,
              request y respuesta. El conjunto histórico de 20 consultas usa [2, 2, 2], según la
              rúbrica de respaldo directo de cada componente. Sus nDCG no son
              comparables directamente. En el diagnóstico previo sin filtros,
              híbrida obtuvo nDCG@10 = 0,255 frente a 0,117 de BM25
              y 0,198 de semántica: mejoró el orden graduado en este caso,
              aunque su Recall@5 siguió siendo 1/3. El reranker recibió hasta 30
              candidatos, encontró allí los chunks que faltaban en el top 10 y
              los promovió al comienzo.

Rerank logró Recall@5 = 1 y nDCG@10 medio = 0,876. No fue 1 en
              todas las repeticiones: en dos colocó un overview de grado 1 antes
              de los chunks directos de grado 2. RRF combina listas; el
              reranker relee el contenido, pero ninguno puede agregar evidencia
              que no recibió.

Fórmula de RRF y validación

RRF(d)=∑s1c+ranks(d),c=60
                  
                    d: chunk · s: buscador · rank: posición
                    desde 1

Un mismo ID acumula aportes y aparece una sola vez; los empates se resuelven por ID. El reranker recibe hasta 30 candidatos con su texto, pregunta y metadatos; devuelve hasta diez índices en JSON. Se validan tipo, unicidad y rango para conservar el contenido y los IDs originales.

Por qué RRF y no sumar puntajes

BM25 no tiene un máximo universal y el coseno está entre −1 y 1: una suma de los puntajes originales impone una ponderación dependiente de sus escalas. RRF usa posiciones y evita calibrarlas. Esto no invalida una combinación lineal normalizada, que sí es una alternativa válida; RRF también descarta información sobre la magnitud de los puntajes.

Se comparó min-max por consulta y lista de 50 candidatos, con α en {0; 0,25; 0,5; 0,75; 1}. La mejor combinación conjunta lineal en inglés dio nDCG@10=0,6794, frente a 0,6869 de RRF; en español ganó la lineal, con 0,7014 frente a 0,6726. Incluso en inglés el resultado depende de si se fija la pareja óptima de BM25 o se ajusta toda la fusión. No se afirma que RRF gane siempre.

Barrido y elección de la constante

Se probaron 12 parejas BM25: k1 en {0,9; 1,2; 1,5; 2,0}, b en {0,3; 0,5; 0,75}; y 36 combinaciones híbridas al añadir k_RRF en {10; 30; 60}. Se seleccionó por nDCG@10 sobre las 16 consultas respondibles reutilizadas para desarrollo. Los embeddings y candidatos semánticos quedaron congelados.

La candidata híbrida conjunta es k1=0,9, b=0,3 y k_RRF=30. Con esa pareja, k=10/30/60 obtuvo nDCG=0,640625/0,686851/0,686213. La diferencia entre 30 y 60 es solo 0,000639: evidencia débil para preferir 30 y ninguna superioridad general demostrada. El ejemplo visible y la aplicación mantienen k=60; las candidatas no se aplicaron.

Barrido, explicación de parámetros y comparación lineal.

## 9. Cómo responde el asistente

1 minuto. Este flujo describe el chat con reranking; otros
              métodos omiten etapas. Se validan origen, sesión, membresía,
              esquema y cuota antes de consultar. La preparación usa contexto de
              hasta tres preguntas anteriores dentro de 2000 caracteres, traduce
              a inglés y conserva identificadores. Si falla usa la consulta
              original con advertencia.

El esquema agrupa retornos y concurrencia por legibilidad: BM25
              corre en paralelo con embedding más búsqueda densa. La generación
              recibe pregunta original, hasta diez fuentes e historial acotado.
              El streaming SSE permite entregar texto incremental.
              CitationFilter valida el rango de los números de cita, incluso si
              se dividen entre paquetes, pero no valida entailment.

Se persiste la respuesta completa con fuentes y uso. El
              laboratorio prepara una única búsqueda en inglés para los cuatro
              métodos, sin historial: sus condiciones difieren del chat. Los logs full
              permiten seguir cada etapa, pero incluyen preguntas e historial;
              no deben compartirse indiscriminadamente.

Condiciones del diagnóstico y lectura de trazas

Para comparar recuperación se midieron dos condiciones sin
              historial: la pregunta original en español y la misma pregunta
              traducida al inglés y congelada antes de recuperar. Una respuesta
              buena del chat no reemplaza las métricas obtenidas bajo esas
              condiciones de laboratorio.

La pregunta tiene tres componentes: endpoint, período de 24 horas
              y campo del resultado. La evidencia necesaria es POST /check,
              maxAge: 24 expresado en horas y swapped como booleano. Recuperar
              solo un overview no cubre toda la pregunta. En la rúbrica del
              conjunto actual recibe grado 2 porque respalda directamente uno
              de sus componentes: identificar la operación. Request y respuesta
              200 también reciben grado 2 y aportan los otros componentes.
              Grado 2 por chunk no significa respuesta completa. El diagnóstico
              histórico usó grado 1 para el overview; sus valores de nDCG
              corresponden a otros juicios y no deben mezclarse con los de otros conjuntos.

Historial, trazas y flujo técnico

El historial para generación usa hasta seis mensajes y un presupuesto de 12000 caracteres. La preparación de búsqueda utiliza hasta tres preguntas previas, dentro de 2000 caracteres. Cada request tiene trace_id; se registran prompts, rankings y respuesta según el nivel de logging. Secuencia de servicios: Next.js prepara con OpenCode, calcula embedding de consulta en OpenAI, llama los RPC de Supabase, fusiona resultados, reordena con OpenCode y genera streaming SSE. Los proveedores y controles se describen en la arquitectura.

## 10. El modelo y sus instrucciones

1 minuto. Se envía gpt-6-luna al endpoint
              opencode.ai/inference/openai/v1/responses. La traza confirma el
              alias. No se atribuyen número de parámetros, arquitectura interna,
              entrenamiento o ventana máxima: no fueron acreditados. El alias y
              defaults pueden cambiar; una réplica rigurosa requiere registrar
              revisión si el proveedor la ofrece.

No hay fine-tuning ni evidencia de que esta elección sea óptima.
              Sus ventajas prácticas son integración existente, streaming y
              registro de uso. El modelo también prepara y reordena. OpenCode es
              proveedor de acceso, distinto del modelo y del productor de
              embeddings.

El prompt prohíbe inventar endpoints, parámetros y fuentes, trata
              la documentación como datos no confiables y evita ejecutar APIs.
              El historial es contexto, no evidencia actual. No se fijan
              temperatura, seed ni reasoning_effort, por lo que no se promete
              determinismo. Los límites de salida son máximos del request, no
              longitud garantizada de la respuesta.

Separar generación y recuperación en la exposición

La consulta reciente guardada en el chat respondió correctamente
              con POST /check, maxAge: 24 y swapped, respaldándose en los chunks
              request y response 200 de SIM Swap 2.2.0. En la condición de
              laboratorio sin filtros, esos mismos chunks no necesariamente
              quedaron arriba para cada método.

Las métricas de la diapositiva 14 evalúan rankings, no esa
              respuesta del chat. La tabla actual no incluye los tiempos históricos. La traza de
              tokens y costos mostrada en esta diapositiva es un caso previo
              registrado; no debe sumarse al costo de otro diagnóstico como si
              fuera la misma ejecución.

Costos del experimento histórico, 29/11: OpenCode informó USD 0,04503642 para los veinte rerankings y USD 0,01356718 para las dieciséis generaciones. Total conocido: USD 0,05860360. Es parcial: excluye embeddings, jueces, base de datos y hosting. No sumar la traza histórica de esta diapositiva, que corresponde a otra ejecución. Fuente: evaluation/selected-2026-11-29/costs.json.

Configuración y traza de respaldo

Generación
                      streaming · máx. 1.500 tokens
                    
                    
                      Preparación
                      máx. 1.000 tokens · timeout 20 s
                    
                    
                      Reranking
                      máx. 1.500 tokens · timeout 60 s
                    
                    
                      Respuesta
                      timeout 90 s · sin temperatura explícita

Traza histórica (n = 1): generación 3,880 s · 3.526 tokens de
              entrada / 331 de salida.USD 0,00294390 informados por
              OpenCode para preparación + rerank + generación;
              costo parcial, sin embeddings ni jueces.

Se eligió el modelo ya configurado; no se comparó su calidad contra otros LLM. Las instrucciones tratan los chunks como datos no confiables, limitan contexto y piden abstención si falta información. CitationFilter comprueba el rango de las citas, no su respaldo semántico.

## 11. Desarrollo actual y test reservado

El estudio vigente es el prospectivo del 4 de diciembre. El banco de 120 necesidades y referencias iniciales fue propuesto con asistencia de IA; el usuario revisó los textos españoles y referencias propuestas. La equivalencia inglesa no tiene validación humana independiente. Las traducciones no son preguntas adicionales.

Dev tiene 32 respondibles y ocho negativas, con 1.733 pares pregunta–chunk anotados por A. B cubre 377 pares de ocho necesidades. La procedencia humana y la independencia ciega fueron declaradas por el responsable; no se auditaron identidades. Kappa ponderado 1,00 en esa muestra no demuestra etiquetas perfectas ni exhaustividad.

El pool reúne candidatos de varios métodos; los paquetes ocultan rankings, métodos y referencias. La recuperación usa preguntas inglesas congeladas, BM25 1,5/0,75, RRF60 y coseno exacto local sobre 589 chunks. No reproduce la preparación dinámica ni las latencias de la web.

Un fallo de reranking en aligned-v2-location-verification-point_fact-01 se excluyó inicialmente de los cuatro métodos. Ahora se incluye con el resultado híbrido conservado, conforme al fallback implementado: 31 rerankings exitosos y un fallback entre 32 respondibles.

El test tiene 72 consultas después de excluir ocho propuestas por restricciones o nombres del YAML ausentes en el índice. Se congeló antes de recoger rankings, con parámetros elegidos en dev: BM25 0,9/0,5 e híbrida 0,9/0,3/RRF60. Sus juicios siguen pendientes. El banco histórico de 20 consultas se conserva como evidencia auxiliar y no se mezcla con estos promedios.

## 12. Cómo medimos la búsqueda

Las seis métricas se promedian sobre las mismas 32 consultas respondibles. En la única consulta con fallo se asigna al sistema con reranking el ranking híbrido guardado. Se recalculan las cuatro estrategias sobre ese denominador común; no se mezclan las medias de 31 y 32.

Precision divide los relevantes en top cinco por cinco. Recall divide por todos los positivos conocidos. Hit vale uno si aparece al menos un relevante. RR es el inverso de la primera posición relevante hasta diez. AP suma precisiones en posiciones relevantes hasta diez y divide por todos los relevantes conocidos; MAP promedia AP. Los grados 1 y 2 cuentan como relevantes para estas métricas; nDCG usa ganancia 2^grado−1 y descuento logarítmico.

El pool incompleto limita Recall y el ideal de nDCG. Las negativas no tienen denominador de relevancia válido y quedan N/A; no miden por sí mismas abstención generativa.

El análisis original de 31 respondibles, diez familias, obtuvo delta nDCG +0,3110, IC95% individual [0,2055; 0,3701], p Holm-seis 0,02344 y Holm-36 0,14063. Son estadísticas condicionadas al éxito. El análisis con fallback tiene delta +0,3013 y todavía no tiene intervalos ni contrastes recalculados.

El bootstrap remuestrea familias para conservar dependencias entre necesidades relacionadas; las medias siguen ponderadas por consulta. No convierte el banco en muestra representativa ni corrige sesgos de selección.

## 13. Respaldo y cobertura, por separado

1 minuto y 40 segundos. Se seleccionaron cuatro casos: s07, identificador exacto; s02, pregunta compuesta; s03, comparación de versiones; y s20, API ausente. Se generó una respuesta para cada estrategia a partir de sus diez chunks archivados. Los dos motores evaluaron exactamente la misma respuesta y contextos de cada caso.

La generación usa gpt-6-luna e instrucciones de src/lib/providers.ts, sin historial y con salida no streaming. El generador recibe la pregunta original; en la condición traducida solo cambian los chunks recuperados. Se verificaron los índices de cita.

La tabla muestra fidelidad por motor sobre los tres casos respondibles; el caso negativo se informa separado para no penalizar automáticamente una abstención correcta como falta de relevancia. RAGAS y DeepEval utilizan procedimientos distintos y sus valores no se promedian entre sí.

RAGAS Faithfulness: BM25 1, semántica 1, híbrida 1 y reranking 0,933. DeepEval: 0,852, 0,808, 0,722 y 0,739. Los jueces discrepan; estos puntajes no prueban exactitud total ni cobertura de todos los componentes.

La columna Completas es una revisión cualitativa del asistente, no una métrica de RAGAS o DeepEval ni un juicio independiente. Se consideró completa una respuesta que cubre todos los componentes de la respuesta esperada, respeta la versión y respalda sus afirmaciones en los chunks. Una abstención parcial cuenta como incompleta aunque sea fiel. Cada fracción usa los mismos tres casos respondibles; no son tres réplicas de la misma pregunta. La regla describe la revisión realizada después de generar y no se presenta como protocolo de puntuación preregistrado.

Con rankings traducidos, la revisión encontró diez completas de doce (en español, ocho): BM25 y semántica quedan incompletas en s07 y s02, respectivamente. La baja de fidelidad RAGAS no coincide con afirmaciones sin respaldo en la revisión cualitativa del asistente; esta no constituye validación humana del juez. En español, la revisión del asistente contra las fuentes encontró ocho respuestas completas de doce respondibles. s07: BM25 solo encuentra un ejemplo y se abstiene sobre condición/rango; las otras tres responden. s02: únicamente reranking reúne endpoint, maxAge=24 en horas y swapped. s03: las cuatro distinguen correctamente las dos versiones y sus límites.

En la evaluación generativa histórica se incluyó solo s20 como negativo: las cuatro estrategias reconocieron que Quality on Demand no estaba en el contexto. El estudio posterior completó s17–s19 por método. Ni ese caso inicial ni los cuatro negativos conocidos permiten afirmar una tasa general de abstención.

Se midieron además Answer Relevancy y Context Utilization de RAGAS, y Answer Relevancy y Contextual Relevancy de DeepEval. Los 96 valores finales de cada condición (16 respuestas × 3 métricas × 2 motores) están en su generation-metrics.csv. Un timeout de Contextual Relevancy de DeepEval para s07/BM25 se conservó y se repitió solo esa métrica; el reintento devolvió 0,031496.

OpenCode informó USD 0,01356718 para las dieciséis generaciones. No incluye embeddings ni jueces, cuyos adaptadores no exponen costos internos. Los prompts, contextos, respuestas, modelos, fechas, razones y error original están en generation-evaluation.json; la revisión del asistente en generation-review.json.

Esta revisión de respuestas es del asistente y no se atribuye al usuario. El usuario confirmó antes los juicios positivos de recuperación y los casos sin respuesta. La muestra es exploratoria y no independiente del desarrollo.

Abstención ampliada y citas

La tabla original conserva s07, s02, s03 y s20 y sus métricas por idioma: 16 respuestas por condición, 32 entre español e inglés. El estudio posterior completó s17–s19 para cada método y reutilizó s20: cuatro negativos por método, todos clasificados como abstención correcta por gpt-4o-mini. Son preguntas conocidas; no se declara robustez general ni validación humana.

El gate experimental distingue evidencia suficiente, parcial o ausente. Exigir suficiencia corrige esos negativos, pero rechaza dos de tres controles respondibles de semántica. El gate no se integró al chat. El score 1/posición del reranker no se usa como probabilidad ni umbral calibrado.

CitationFilter valida el rango numérico de referencias, no la relación semántica entre una afirmación y su fuente. Se prepararon ocho pares para revisión humana; la precisión manual sigue pendiente. Sigue pendiente calibrar los jueces contra humanos. El seguimiento A–H posterior incluye tres diálogos controlados; no constituye validación conversacional desplegada.

Abstención por método · Muestra de citas pendiente de revisión.

## 14. Resultados con fallback híbrido

Tabla calculada desde dev/per-query.csv, sin nuevas llamadas ni cambios de juicios. Los cuatro métodos se promedian sobre 32 respondibles. En el sistema híbrida + reranking, la consulta fallida usa las métricas de híbrida para esa misma consulta. Los datos originales y el análisis de 31 permanecen intactos.

La comparación inicial excluyó de todos los métodos una consulta en la que falló el reranker. Esta selección condiciona el resultado al éxito del componente y sobreestima la ventaja operativa observada. Al incorporar el fallback híbrido previsto por la aplicación, nDCG@10 resulta 0,9117 para híbrida con reranking frente a 0,6104 para híbrida, sobre 32 consultas respondibles. La diferencia es +0,3013. El análisis de 31 consultas se conserva como resultado condicionado al reranking exitoso.

En la consulta fallida, híbrida tiene nDCG 0,8262346571. La diferencia entre los dos sistemas es cero en ese caso; al añadirlo a las 31 consultas se reduce la diferencia media de +0,3110379841 a +0,3013180471. No se imputa cero al sistema porque dispone de fallback.

Los intervalos y contrastes originales solo corresponden a las 31 exitosas. No se atribuye significación estadística al cálculo con fallback sin recalcular su incertidumbre. Esta sigue siendo evaluación de desarrollo, no un resultado final de test ni una medición de latencia desplegada.

Los parámetros ajustados del test se eligieron con dev: BM25 0,9/0,5 e híbrida 0,9/0,3/RRF60. La tabla usa baseline y no atribuye reranking ajustado no medido. Los óptimos históricos RRF30 y las cifras de 16 respondibles pertenecen a otro estudio.

## 15. Qué aprendimos y qué falta validar

Las 120 necesidades de información y sus referencias iniciales fueron propuestas con asistencia de IA. Aunque el reranker recibe únicamente la pregunta y los documentos candidatos, esta procedencia puede favorecer formulaciones y patrones de evidencia afines a los modelos de lenguaje. La revisión humana del banco y la anotación independiente declarada reducen la dependencia de las referencias propuestas, pero no garantizan representatividad respecto de consultas reales. Por ello, la ventaja observada se interpreta dentro de este banco. Evaluar su generalización requiere un conjunto adicional de necesidades formuladas de manera independiente.

La revisión del español y de referencias propuestas y los juicios humanos declarados reducen dependencia de propuestas iniciales, pero no convierten las preguntas en necesidades espontáneas de usuarios. El test reservado procede del mismo banco y conserva esa limitación. No se demostró que el reranker reconozca una selección previa ni que reciba respuestas de referencia.

Prioridad: completar la anotación del test sin cambiar su configuración. Para evaluar generalización, añadir un conjunto separado formulado por especialistas o usuarios sin consultar referencias propuestas ni rankings. Mantenerlo separado del test ya congelado. Cambiar de modelo o parafrasear preguntas puede aportar sensibilidad, pero no sustituye ese conjunto independiente.

El seguimiento A–H añade repeticiones del reranker, análisis de pooling, comparación de contexto largo y tres diálogos controlados. Sigue siendo complementario y exploratorio: no valida el chat desplegado ni la precisión humana de citas. La generación histórica de la diapositiva 13 usa una muestra distinta.

Contribuciones y uso de IA, incluida la referencia a Scientific Agent Skills aplicada a la revisión, se reúnen en docs/entrega/CONTRIBUCIONES.md. Las contribuciones personales no acreditadas siguen pendientes de confirmación. Los hashes prueban integridad, no autoría ni calidad científica.

Referencias técnicas y bibliografía se conservan en los informes: BM25, RRF, nDCG, RAG, especificaciones CAMARA y métricas de generación. La evidencia histórica sigue disponible con sus condiciones y fechas.
