# CAMARA Knowledge

CAMARA Knowledge estudia la recuperación de información sobre ocho APIs de
telecomunicaciones. En **32 consultas respondibles de desarrollo**, la búsqueda
híbrida con reranking LLM y fallback híbrido obtuvo **nDCG@10 de 0,9101**, frente a
**0,6104** de la búsqueda híbrida (+0,2997). El test congelado de **72 consultas
sigue pendiente de anotación**.

El proyecto incluye un asistente sobre especificaciones oficiales de
[CAMARA](https://github.com/camaraproject), con citas a commits inmutables,
acceso por invitación y un laboratorio para comparar recuperadores.

## Resultado y estado vigente

La comparación incluye un fallo del reranker, resuelto con el ranking híbrido.
Los cinco métodos se comparan con el pool ampliado de 1.740 pares juzgados.
Es un resultado exploratorio de recuperación en desarrollo; los intervalos y
contrastes para las 32 consultas están pendientes de recálculo.

| Método                               | nDCG@10 |
| ------------------------------------ | ------: |
| BM25                                 |  0,5386 |
| Semántica                            |  0,4383 |
| Híbrida                              |  0,6104 |
| Híbrida + reranking LLM con fallback |  0,9101 |
| Híbrida + Cross-Encoder              |  0,8304 |

El [informe vigente](docs/estudio.md) reúne el método, las seis métricas,
los experimentos complementarios y las limitaciones.

| Material                                                                                     | Estado                                             |
| -------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| [Comparación de recuperación](docs/estudio.md#resultado-principal-32-consultas-con-fallback) | Resultados de desarrollo                           |
| [Test de 72 consultas](docs/estudio.md#calibración-y-test-pendiente)                         | Congelado, pendiente de juicios                    |
| [Experimentos complementarios](docs/estudio.md#experimentos-complementarios)                 | Pool, repeticiones, contexto largo y diálogos      |
| [Cross-Encoder](docs/estudio.md#cross-encoder-en-el-banco-de-desarrollo)                     | Evaluado en las 32 respondibles, con pool ampliado |

El corpus contiene **8 APIs, 41 combinaciones estables API–versión y 589 chunks**:
SIM Swap, Device Swap, KYC Match, KYC Fill-in, KYC Tenure, Location Retrieval,
Location Verification y Number Verification. Las fuentes están en el
[manifiesto seleccionado](corpus/selected-manifest.json) y el
[catálogo de versiones](corpus/selected-versions.json).

## Instalación mínima

Para el chat: Node 22.14–24, un proyecto Supabase con corpus publicado,
una cuenta autorizada y claves de OpenAI y OpenCode.

```sh
npm ci
cp .env.example .env.local
# Completar las variables según la guía de configuración.
npm run dev
```

La [guía de configuración](docs/guias/configuracion.md) explica el entorno,
el acceso y la preparación de consultas. El
[laboratorio local](docs/guias/laboratorio.md) añade Python 3.12 y RAGAS/DeepEval.
Las búsquedas reales utilizan servicios externos.

## Datos y reproducción de métricas

El [corpus público de 589 chunks](artifacts/evaluation/selected-2026-11-29/corpus.json)
ya está incluido; procede de especificaciones CAMARA, no de registros de abonados.
Para obtener las especificaciones desde los commits fijados, con Python 3.12:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-lock.txt
.venv/bin/python -m scripts.scope_corpus prepare --manifest artifacts/camara-data/selected-manifest.json
```

Para reproducir las seis métricas vigentes desde rankings y juicios guardados,
sin claves ni llamadas a modelos:

```sh
.venv/bin/python -m scripts.analyze_cross_encoder_judgments --verify --output evaluation/cross-encoder-judged
```

El último bloque debe indicar `status: passed`, `answerable_queries: 32`,
`methods: 5` y `judged_pairs: 1740`. Los resultados están en
[JSON](evaluation/cross-encoder-judged/summary.json) y
[CSV por consulta](evaluation/cross-encoder-judged/per-query.csv).
La [guía de revisión](REVIEWING.md) añade las verificaciones históricas.

## Ejemplo de extremo a extremo

Para ejecutar el chat con servicios reales, primero
[preparar un proyecto Supabase propio, publicar el corpus y crear una cuenta](docs/guias/operacion.md#preparar-un-proyecto-propio).
Estas operaciones y el chat usan credenciales propias y pueden generar cargos.

1. Ejecutar `npm run dev`, abrir `http://localhost:3000` e iniciar sesión.
2. Seleccionar el corpus CAMARA y el método **Híbrida + LLM**.
3. Preguntar: «En Device Swap 1.1.0, ¿qué propiedad devuelve el instante del último cambio de dispositivo y qué formato utiliza?».
4. Comprobar que la respuesta identifica `latestDeviceChange`, tipo `string`, formato `date-time`, RFC 3339 y zona horaria; abrir su cita y verificar API y versión.
5. En el laboratorio, comparar métodos y exportar el JSON con fuentes y resultados.

Una [salida archivada](evaluation/followup-2026-12-04/records.json) contiene esta
pregunta (`aligned-v2-device-swap-point_fact-01`), sus fuentes y la respuesta:
«la propiedad es `latestDeviceChange`», con formato `date-time` y cita `[4]` en
la condición `api_hybrid`. Ese ejemplo usó un filtro de API del banco; el texto
y la numeración de citas de una ejecución nueva pueden variar.

## Documentación

- [Informe vigente](docs/estudio.md): resultados, método y limitaciones.
- [Evidencia y antecedentes](evaluation/README.md): datos, protocolos y estudios originales.
- [Guía de revisión](REVIEWING.md): verificaciones offline y anotación del test.
- [Configuración](docs/guias/configuracion.md): arquitectura, entorno y consultas.
- [Laboratorio](docs/guias/laboratorio.md): comparación, evaluación y exportación.
- [Operación](docs/guias/operacion.md): corpus, administración, logs, checks y despliegue.
