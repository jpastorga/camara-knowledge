# CAMARA Knowledge

CAMARA Knowledge compara cuatro métodos de recuperación sobre ocho APIs de
telecomunicaciones. En 32 consultas de desarrollo, el sistema con reranking y fallback híbrido
obtuvo nDCG@10 de **0,9117**, frente a **0,6104** de la búsqueda híbrida. El test congelado de
**72 consultas está pendiente de anotación**.

El proyecto incluye un asistente sobre especificaciones oficiales de
[CAMARA](https://github.com/camaraproject), con citas a commits inmutables,
acceso por invitación y un laboratorio de recuperación. La aplicación también
permite [reranking Cross-Encoder](docs/guias/laboratorio.md#cross-encoder-en-chat-y-laboratorio);
las cifras de este informe corresponden a los cuatro métodos ya evaluados.

## Resultado principal

La comparación usa las mismas 32 necesidades respondibles de desarrollo,
agrupadas en diez familias. Un fallo del reranker conserva el ranking híbrido;
los ocho casos negativos no integran las medias de ranking.

| Método              | nDCG@10 |
| ------------------- | ------: |
| BM25                |  0,5386 |
| Semántica           |  0,4384 |
| Híbrida             |  0,6104 |
| Híbrida + reranking |  0,9117 |

Es un resultado exploratorio de desarrollo. La diferencia con fallback es
+0,3013 antes del redondeo; sus intervalos y contrastes aún no se recalcularon.
El análisis original de 31 consultas se conserva condicionado al éxito del
reranker. La calidad del asistente desplegado requiere validación independiente.

Ver las seis métricas y sus condiciones en el
[resumen ejecutivo](evaluation/EXECUTIVE_SUMMARY.md).

## Estado vigente

| Material                                                                                                 | Estado                            |
| -------------------------------------------------------------------------------------------------------- | --------------------------------- |
| [Estudio prospectivo](docs/entrega/prospective-study-2026-12-04/README.md)                               | Resultados actuales de desarrollo |
| [Test de 72 consultas](docs/entrega/prospective-study-2026-12-04/README.md#calibración-y-test-congelado) | Congelado, pendiente de juicios   |
| [Seguimiento A–H](docs/entrega/followup-2026-12-04/README.md)                                            | Experimentos complementarios      |
| [Estudios anteriores](evaluation/README.md#estudios-anteriores)                                          | Evidencia histórica o auxiliar    |

El corpus contiene **8 APIs, 41 combinaciones estables API–versión y 589 chunks**:
SIM Swap, Device Swap, KYC Match, KYC Fill-in, KYC Tenure, Location Retrieval,
Location Verification y Number Verification. Las fuentes fijadas están en
[el manifiesto seleccionado](corpus/selected-manifest.json) y
[el catálogo de versiones](corpus/selected-versions.json).

## Instalación mínima

Para el chat: Node 22.14–24, un proyecto Supabase con corpus publicado,
una cuenta autorizada y claves de OpenAI y OpenCode.

```sh
npm ci
cp .env.example .env.local
# Completar las variables según la guía de configuración.
npm run dev
```

La [guía de configuración](docs/guias/configuracion.md) explica las variables,
el acceso y la preparación de consultas. El
[laboratorio local](docs/guias/laboratorio.md) añade Python 3.12 y RAGAS/DeepEval.
Las búsquedas reales utilizan servicios externos.

Para revisar la evidencia sin credenciales ni llamadas a modelos:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-lock.txt
.venv/bin/python -m scripts.verify_research
.venv/bin/python evaluation/prospective-study-2026-12-04/review.py verify
```

## Recorrido de lectura

1. [Resumen ejecutivo](evaluation/EXECUTIVE_SUMMARY.md): aporte y resultados.
2. [Índice de investigación](evaluation/README.md): estado y evidencia de cada estudio.
3. [Guía de revisión](REVIEWING.md): verificaciones offline y trazabilidad.
4. [Guía de defensa](docs/entrega/DEFENSA.md): BM25, bootstrap y chunking OpenAPI.

## Guías técnicas

- [Configuración](docs/guias/configuracion.md): arquitectura, entorno y consultas.
- [Laboratorio](docs/guias/laboratorio.md): comparación, evaluación y exportación.
- [Operación](docs/guias/operacion.md): corpus, administración, logs, checks y despliegue.

## Alcance y limitaciones

El resultado principal evalúa recuperación en este corpus. El banco asistido
por IA requiere validación con necesidades formuladas independientemente. Los experimentos de
generación y conversaciones son complementarios; la revisión humana de citas y
la calibración de jueces siguen pendientes. El detalle está en cada informe.
Las versiones editoriales en español enlazan los originales preservados;
los manifiestos, datos y configuraciones congeladas conservan sus hashes.
