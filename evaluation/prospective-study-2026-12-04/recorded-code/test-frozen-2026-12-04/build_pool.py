"""Export ungraded test annotation packets; hide methods, scores and reference answers."""

from __future__ import annotations
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import zipfile

OUT = Path(__file__).resolve().parent
STUDY = OUT.parent


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def sample_second_annotator(queries):
    rng = random.Random(20261204)
    selected = []
    for i, api in enumerate(sorted({q["api"] for q in queries})):
        members = sorted([q for q in queries if q["api"] == api], key=lambda q: q["id"])
        negatives = [q for q in members if q["answerability_proposal"] is False]
        positives = [q for q in members if q["answerability_proposal"] is True]
        # Two per API: four negative and twelve answerable needs in total.
        selected.extend(
            [rng.choice(negatives)["id"], rng.choice(positives)["id"]]
            if i % 2 == 0
            else [q["id"] for q in rng.sample(positives, 2)]
        )
    if len(set(selected)) != 16:
        raise ValueError("Duplicate questions in second-annotator sample")
    return selected


def main():
    from collect_test import load_frozen

    config, queries = load_frozen()
    runs = json.loads((OUT / "test-runs.json").read_text())
    if set(runs["records"]) != {q["id"] for q in queries}:
        raise ValueError("Test runs incomplete")
    if (
        runs["identity"]["config_sha256"]
        != hashlib.sha256((OUT / "selected-config.json").read_bytes()).hexdigest()
    ):
        raise ValueError("Runs do not match frozen configuration")
    by = {c["id"]: c for c in json.loads((STUDY / "corpus.json").read_text())}
    anchors = json.loads((STUDY / "source-candidates.json").read_text())["candidates"]
    for slot in ["A", "B"]:
        if (OUT / f"anotador-{slot}").exists():
            raise ValueError("Refusing to overwrite an existing annotator packet")
    selected = sample_second_annotator(queries)
    save(
        OUT / "double-annotation-sample.json",
        {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "seed": 20261204,
            "query_ids": selected,
            "questions": 16,
            "fraction_of_test": 16 / 72,
            "proposed_answerable": 12,
            "proposed_negative": 4,
            "sampling": "Two needs per API, labels and retrieval quality unused; selected before annotations.",
        },
    )
    pool = []
    forms = []
    provenance = []
    all_question_text = {}
    fields = [
        "query_id",
        "question_es",
        "chunk_id",
        "source_api",
        "source_version",
        "source_title",
        "source_url",
        "chunk_file",
        "grade",
        "annotator",
        "reviewed_at",
        "comment",
    ]
    for q in queries:
        record = runs["records"][q["id"]]
        unique = set()

        def add(name, ranking, k):
            for rank, r in enumerate(ranking[:k], 1):
                unique.add(r["id"])
                provenance.append(
                    {
                        "query_id": q["id"],
                        "chunk_id": r["id"],
                        "method": name,
                        "rank": rank,
                        "score": r["score"],
                    }
                )

        for method in ["bm25", "semantic", "hybrid"]:
            add(method, record[method], 20)
        if record["rerank"]["applied"]:
            add("rerank", record["rerank"]["ranking"], 10)
        add("bm25_original_es", record["bm25_original_es"], 20)
        for a in anchors:
            if a["query_id"] == q["id"]:
                unique.add(a["chunk_id"])
        candidates = []
        markdown = [
            "# " + q["query_es"],
            "",
            "Completá el grado de cada chunk en la planilla: 0 irrelevante, 1 parcial, 2 directo. El orden por ID no indica relevancia. No consultar las etiquetas de la otra persona.",
            "",
        ]
        for cid in sorted(unique):
            c = by[cid]
            forms.append(
                {
                    "query_id": q["id"],
                    "question_es": q["query_es"],
                    "chunk_id": cid,
                    "source_api": c["api"],
                    "source_version": c["version"],
                    "source_title": c["title"],
                    "source_url": c["source_url"],
                    "chunk_file": "chunks/" + cid + ".yaml",
                    "grade": "",
                    "annotator": "",
                    "reviewed_at": "",
                    "comment": "",
                }
            )
            candidates.append(
                {
                    "chunk_id": cid,
                    "api": c["api"],
                    "version": c["version"],
                    "title": c["title"],
                    "source_url": c["source_url"],
                    "content": c["content"],
                }
            )
            markdown.extend(
                [
                    "## " + cid,
                    "",
                    c["title"],
                    "",
                    c["source_url"],
                    "",
                    "```yaml",
                    c["content"].rstrip(),
                    "```",
                    "",
                ]
            )
        all_question_text[q["id"]] = "\n".join(markdown)
        pool.append(
            {
                "query_id": q["id"],
                "question_es": q["query_es"],
                "candidates": candidates,
            }
        )
    if len({(x["query_id"], x["chunk_id"]) for x in forms}) != len(forms):
        raise ValueError("Duplicate pool pairs")
    templates = OUT / "templates"
    templates.mkdir(exist_ok=True)
    for slot in ["A", "B"]:
        members = (
            forms if slot == "A" else [r for r in forms if r["query_id"] in selected]
        )
        target = OUT / f"anotador-{slot}"
        (target / "chunks").mkdir(parents=True)
        (target / "questions").mkdir()
        filename = f"anotaciones-{slot}-test.csv"
        with (templates / filename).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(members)
        (target / filename).write_bytes((templates / filename).read_bytes())
        for cid in sorted({x["chunk_id"] for x in members}):
            (target / "chunks" / (cid + ".yaml")).write_text(by[cid]["content"])
        for qid in sorted({x["query_id"] for x in members}):
            (target / "questions" / (qid + ".md")).write_text(all_question_text[qid])
        instructions = f"""# Anotación del test — persona {slot}

Este es el test reservado, diferente de las planillas de desarrollo ya completadas. Contiene {len({x["query_id"] for x in members})} preguntas y {len(members)} pares pregunta–chunk.

1. Abrí {filename} en Excel/LibreOffice. Podés editar esa copia; el formulario vacío de referencia se conserva aparte.
2. En questions/ está la pregunta y el texto completo de cada chunk. También se puede abrir el YAML indicado por chunk_file.
3. Completá grade: 0 si no ayuda a responder, 1 si es evidencia parcial útil, 2 si responde directamente a al menos un componente pedido. API/versión incorrecta es 0; metadatos repetidos sin evidencia no bastan. Vacío significa pendiente, no cero.
4. Completá annotator con tu nombre o un seudónimo estable y reviewed_at con fecha/hora ISO con zona, por ejemplo 2026-12-04T18:00:00-03:00. Usá comment para incertidumbres.
5. Trabajá sin ver la planilla de la otra persona, rankings, puntajes, respuestas propuestas o notas anteriores. No entregar las carpetas superiores del estudio a quien anota.
6. Si no hay evidencia en el pool, anotarlo; no inventar un positivo. Los negativos y cualquier ausencia requieren revisión más allá del pool para confirmar que no existe respuesta en el corpus. Se pueden proponer chunks adicionales indicando ID/fuente, en un archivo separado.
7. Guardar las etiquetas originales antes de discutir discrepancias; el acuerdo se calcula primero. La ausencia de desacuerdo no demuestra que todo el corpus fue juzgado.

Esta carpeta no contiene el método, posición ni puntaje que trajo cada chunk. El orden es por ID. La persona A cubre todo el test y la B una muestra de 16 preguntas (al menos 20%). La pertinencia del chunk se decide con respecto a la pregunta, no al método de recuperación.
"""
        (target / "LEEME.md").write_text(instructions)
        with zipfile.ZipFile(
            OUT / f"anotador-{slot}-test.zip", "w", zipfile.ZIP_DEFLATED
        ) as z:
            for f in sorted(target.rglob("*")):
                if f.is_file():
                    z.write(f, str(f.relative_to(target)))
    save(
        OUT / "pool-blind.json",
        {
            "snapshot": config["snapshot"],
            "split": "test",
            "status": "ungraded",
            "pool": pool,
        },
    )
    save(OUT / "pool-provenance.private.json", {"records": provenance})
    counts = Counter(r["query_id"] for r in forms)
    summary = {
        "questions": 72,
        "query_chunk_pairs": len(forms),
        "unique_chunks": len({r["chunk_id"] for r in forms}),
        "B_questions": 16,
        "B_pairs": sum(r["query_id"] in selected for r in forms),
        "B_fraction": 16 / 72,
        "grades_filled": 0,
        "retrieval_pool_depths": {
            "bm25": 20,
            "semantic": 20,
            "hybrid": 20,
            "successful_rerank": 10,
            "bm25_original_es": 20,
        },
        "source_candidates_included": True,
        "min_pairs_per_question": min(counts.values()),
        "max_pairs_per_question": max(counts.values()),
        "no_test_parameter_variants_collected": True,
    }
    save(OUT / "pool-summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
