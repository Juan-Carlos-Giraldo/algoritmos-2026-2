from __future__ import annotations

import argparse
import csv
import json
import platform
import random
import statistics
import sys
import time
from pathlib import Path
from typing import Callable, Dict, List, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from subproyecto3.cadena_dp import CadenaDP, brute_force_best
from subproyecto3.cobertura import resolver_cobertura_exacta, voraz_cobertura
from subproyecto3.dag import resolver_dag_exacta, resolver_dag_heuristica
from subproyecto3.conjunto import (
    mejorar_conjunto_local,
    resolver_conjunto_exacta,
    resolver_conjunto_heuristica,
    resolver_conjunto_recocido,
)
from subproyecto3.models import Entrada, Etapa, Interaccion


def _harmonic(number: int) -> float:
    return sum(1 / divisor for divisor in range(1, number + 1))


def _measure(action: Callable[[], object], repetitions: int) -> Dict[str, object]:
    samples = []
    for _ in range(repetitions):
        start = time.perf_counter()
        action()
        samples.append(time.perf_counter() - start)
    return {
        "seconds_median": statistics.median(samples),
        "seconds_min": min(samples),
        "seconds_max": max(samples),
        "samples_seconds": samples,
    }


def _record(
    rows: List[dict],
    subsystem: str,
    algorithm: str,
    n: int,
    risks: int,
    candidates: int,
    budget: int,
    measurement: Dict[str, object],
    expected: str,
    edges: int = 0,
) -> None:
    rows.append(
        {
            "subsystem": subsystem,
            "algorithm": algorithm,
            "n": n,
            "r": risks,
            "candidates": candidates,
            "budget": budget,
            "edges": edges,
            **measurement,
            "expected_growth": expected,
        }
    )


def _chain_instance(number: int, budget: int | None = None) -> Entrada:
    stages = [
        Etapa(
            id=f"S{index:04}",
            tiempo_ejecucion=40 + index % 17,
            costo_aceleracion=1 + (index * 7) % 9,
            duracion_acelerada=30 + index % 17,
        )
        for index in range(number)
    ]
    actual_budget = budget if budget is not None else max(1, number * 3)
    return Entrada(
        presupuesto=actual_budget,
        etapas=stages,
        precedencias=[
            (stages[index].id, stages[index + 1].id)
            for index in range(number - 1)
        ],
        formato="legado",
    )


def _set_cover_instance(
    number_of_risks: int,
    number_of_candidates: int,
    generator: random.Random,
) -> Entrada:
    risk_ids = {f"R{index:03}" for index in range(number_of_risks)}
    ordered_risks = sorted(risk_ids)
    covers = []
    for _ in range(number_of_candidates):
        covered = {
            risk
            for risk in ordered_risks
            if generator.random() < 0.32
        }
        covers.append(covered)
    for risk in ordered_risks:
        if not any(risk in covered for covered in covers):
            covers[generator.randrange(number_of_candidates)].add(risk)
    return Entrada(
        presupuesto=0,
        etapas=[],
        categorias=risk_ids,
        interacciones=[
            Interaccion(
                id=f"C{index:04}",
                categorias=frozenset(covered),
            )
            for index, covered in enumerate(covers)
        ],
        formato="set_cover_sin_exclusividad",
    )


def _singleton_cover_instance(number_of_risks: int) -> Entrada:
    risk_ids = [f"R{index:04}" for index in range(number_of_risks)]
    return Entrada(
        presupuesto=0,
        etapas=[],
        categorias=set(risk_ids),
        interacciones=[
            Interaccion(
                id=f"C{index:04}",
                categorias=frozenset({risk}),
            )
            for index, risk in enumerate(risk_ids)
        ],
        formato="set_cover_sin_exclusividad",
    )


def _joint_instance(number_of_stages: int, number_of_risks: int) -> Entrada:
    risk_ids = [f"R{index:03}" for index in range(number_of_risks)]
    stages = [
        Etapa(
            id=f"E{index:04}",
            tiempo_ejecucion=30 + index % 11,
            costo_aceleracion=2 + index % 3,
            duracion_acelerada=25 + index % 11,
        )
        for index in range(number_of_stages)
    ]
    interactions = []
    for index, stage in enumerate(stages):
        covered = {risk_ids[index % number_of_risks]}
        interactions.append(
            Interaccion(
                id=f"{stage.id}:parcial",
                categorias=frozenset(covered),
                costo_auditoria=1 + index % 3,
                grupo_exclusivo=stage.id,
            )
        )
        if index % 3 == 0:
            pair = {
                risk_ids[index % number_of_risks],
                risk_ids[(index + 1) % number_of_risks],
            }
            interactions.append(
                Interaccion(
                    id=f"{stage.id}:alternativa",
                    categorias=frozenset(pair),
                    costo_auditoria=2 + index % 2,
                    grupo_exclusivo=stage.id,
                )
            )
    budget = max(number_of_risks, number_of_stages * 2)
    return Entrada(
        presupuesto=budget,
        etapas=stages,
        precedencias=[
            (stages[index].id, stages[index + 1].id)
            for index in range(number_of_stages - 1)
        ],
        categorias=set(risk_ids),
        interacciones=interactions,
        presupuesto_conjunto=budget,
        formato="G3",
    )


def _dag_instance(number_of_stages: int) -> Entrada:
    stages = [
        Etapa(
            id=f"D{index:04}",
            tiempo_ejecucion=20 + index % 13,
            costo_aceleracion=1 + index % 5,
            duracion_acelerada=15 + index % 13,
        )
        for index in range(number_of_stages)
    ]
    edges = [
        (stages[index].id, stages[index + 1].id)
        for index in range(number_of_stages - 1)
    ]
    edges.extend(
        (stages[index].id, stages[index + 2].id)
        for index in range(0, number_of_stages - 2, 3)
    )
    return Entrada(
        presupuesto=max(1, number_of_stages * 2),
        etapas=stages,
        precedencias=edges,
        formato="legado",
    )


def _record_chain(rows: List[dict], repetitions: int) -> None:
    for number in (8, 16, 32, 64, 128, 256):
        instance = _chain_instance(number)
        budget = instance.presupuesto
        _record(
            rows,
            "parte1",
            "dp_aceleracion",
            number,
            0,
            0,
            budget,
            _measure(lambda: CadenaDP(instance).tabla_dp(), repetitions),
            "n * B_acc",
        )
    for number in (4, 6, 8, 10, 12, 14, 16):
        instance = _chain_instance(number, budget=max(1, number * 3))
        _record(
            rows,
            "parte1",
            "fuerza_bruta_mochila",
            number,
            0,
            0,
            instance.presupuesto,
            _measure(lambda: brute_force_best(instance), repetitions),
            "2^n * n",
        )


def _record_cover(rows: List[dict], repetitions: int, seed: int) -> None:
    fixed_risks = 12
    for number in (8, 16, 32, 64, 128, 256):
        instance = _set_cover_instance(
            fixed_risks,
            number,
            random.Random(seed + number),
        )
        _record(
            rows,
            "parte2",
            "voraz_set_cover",
            number,
            fixed_risks,
            number,
            0,
            _measure(lambda: voraz_cobertura(instance), repetitions),
            "n * r^2",
        )
    for risks in (4, 8, 16, 32, 64, 128, 256):
        candidates = risks
        instance = _singleton_cover_instance(risks)
        _record(
            rows,
            "parte2",
            "voraz_set_cover_n_r_scaling",
            candidates,
            risks,
            candidates,
            0,
            _measure(lambda: voraz_cobertura(instance), repetitions),
            "n * r^2, con n=r",
        )

    for risks in range(4, 13):
        candidates = max(8, risks * 2)
        instance = _set_cover_instance(
            risks,
            candidates,
            random.Random(seed + risks * 100),
        )
        _record(
            rows,
            "parte2",
            "dp_mascara_riesgos",
            candidates,
            risks,
            candidates,
            0,
            _measure(
                lambda: resolver_cobertura_exacta(instance),
                repetitions,
            ),
            "n * 2^r",
        )


def _record_joint(rows: List[dict], repetitions: int, seed: int) -> None:
    fixed_risks = 6
    for number in (6, 8, 10, 12, 16, 20, 24):
        instance = _joint_instance(number, fixed_risks)
        _record(
            rows,
            "parte3_conjunto",
            "dp_conjunta_exacta",
            number,
            fixed_risks,
            len(instance.interacciones),
            instance.presupuesto_conjunto or 0,
            _measure(lambda: resolver_conjunto_exacta(instance), repetitions),
            "n * B_conjunto * 2^r * q",
        )
        _record(
            rows,
            "parte3_conjunto",
            "voraz_mas_dp",
            number,
            fixed_risks,
            len(instance.interacciones),
            instance.presupuesto_conjunto or 0,
            _measure(lambda: resolver_conjunto_heuristica(instance), repetitions),
            "voraz + n * B_restante",
        )
        _record(
            rows,
            "parte3_conjunto",
            "busqueda_local_10",
            number,
            fixed_risks,
            len(instance.interacciones),
            instance.presupuesto_conjunto or 0,
            _measure(
                lambda: mejorar_conjunto_local(instance, iteraciones=10),
                repetitions,
            ),
            "10 * vecindario * DP",
        )
        _record(
            rows,
            "parte3_conjunto",
            "recocido_10",
            number,
            fixed_risks,
            len(instance.interacciones),
            instance.presupuesto_conjunto or 0,
            _measure(
                lambda: resolver_conjunto_recocido(
                    instance,
                    semilla=seed,
                    iteraciones=10,
                ),
                repetitions,
            ),
            "10 * vecindario * DP",
        )


def _record_dag(rows: List[dict], repetitions: int) -> None:
    for number in (4, 6, 8, 10, 12):
        instance = _dag_instance(number)
        _record(
            rows,
            "parte3_dag",
            "dag_exacto",
            number,
            0,
            0,
            instance.presupuesto,
            _measure(lambda: resolver_dag_exacta(instance), repetitions),
            "2^n * (n + m)",
            edges=len(instance.precedencias),
        )
    for number in (8, 16, 32, 64, 128, 256):
        instance = _dag_instance(number)
        _record(
            rows,
            "parte3_dag",
            "dag_heuristico",
            number,
            0,
            0,
            instance.presupuesto,
            _measure(lambda: resolver_dag_heuristica(instance), repetitions),
            "n * (n + m)",
            edges=len(instance.precedencias),
        )


def _verify_harmonic_bound(seed: int, trials_per_r: int) -> dict:
    by_risk_count = []
    total_trials = 0
    violations = []
    ratios = []
    for risks in range(4, 13):
        maximum_candidates = max(8, risks * 2)
        ratios_for_r = []
        d_values = []
        for trial in range(trials_per_r):
            generator = random.Random(seed + risks * 100_003 + trial)
            instance = _set_cover_instance(risks, maximum_candidates, generator)
            exact = resolver_cobertura_exacta(instance)
            greedy = voraz_cobertura(instance)
            optimum = exact["objetivo"]
            ratio = greedy["objetivo"] / optimum if optimum else 1.0
            harmonic_r = _harmonic(risks)
            passed = ratio <= harmonic_r + 1e-12
            record = {
                "r": risks,
                "n": maximum_candidates,
                "trial": trial,
                "greedy": greedy["objetivo"],
                "optimum": optimum,
                "ratio": ratio,
                "H_r": harmonic_r,
                "d_max": max(
                    len(candidate.categorias)
                    for candidate in instance.interacciones
                ),
                "H_d": _harmonic(
                    max(
                        len(candidate.categorias)
                        for candidate in instance.interacciones
                    )
                ),
                "no_exclusivity": all(
                    candidate.grupo_exclusivo is None
                    for candidate in instance.interacciones
                ),
                "within_H_r": passed,
            }
            ratios_for_r.append(ratio)
            d_values.append(record["d_max"])
            ratios.append(ratio)
            total_trials += 1
            if not passed:
                violations.append(record)
        by_risk_count.append(
            {
                "r": risks,
                "trials": trials_per_r,
                "H_r": _harmonic(risks),
                "maximum_ratio": max(ratios_for_r),
                "mean_ratio": statistics.mean(ratios_for_r),
                "mean_d_max": statistics.mean(d_values),
                "violations": sum(
                    ratio > _harmonic(risks) + 1e-12
                    for ratio in ratios_for_r
                ),
            }
        )
    return {
        "seed": seed,
        "trials_per_r": trials_per_r,
        "total_trials": total_trials,
        "instances_have_exclusivity_groups": False,
        "maximum_observed_ratio": max(ratios),
        "maximum_ratio_over_H_r": max(
            item["maximum_ratio"] / item["H_r"] for item in by_risk_count
        ),
        "violations": violations,
        "all_trials_within_H_r": not violations,
        "by_risk_count": by_risk_count,
    }


def _normalized_curve(
    values: Sequence[float],
    theory: Sequence[float],
    anchor: int = 0,
):
    scale = values[anchor] / theory[anchor] if theory[anchor] else 1.0
    return [point * scale for point in theory]


def _plot_results(rows: List[dict], bound_result: dict, output: Path) -> None:
    def selected(subsystem: str, algorithm: str) -> List[dict]:
        return sorted(
            (
                row
                for row in rows
                if row["subsystem"] == subsystem
                and row["algorithm"] == algorithm
            ),
            key=lambda row: row["n"],
        )

    fig, axes = plt.subplots(3, 2, figsize=(13, 13), constrained_layout=True)
    ax = axes[0][0]
    chain_dp = selected("parte1", "dp_aceleracion")
    xs = [row["n"] for row in chain_dp]
    ys = [row["seconds_median"] for row in chain_dp]
    theoretical = [row["n"] * row["budget"] for row in chain_dp]
    ax.plot(xs, ys, "o-", label="Mediana observada")
    ax.plot(
        xs,
        _normalized_curve(ys, theoretical),
        "--",
        label=r"$O(n B_{acc})$ normalizada",
    )
    ax.set(title="Parte 1: DP de aceleración", xlabel="n: etapas", ylabel="Tiempo (s)")
    ax.legend()

    ax = axes[0][1]
    brute_force = selected("parte1", "fuerza_bruta_mochila")
    xs = [row["n"] for row in brute_force]
    ys = [row["seconds_median"] for row in brute_force]
    theoretical = [row["n"] * 2**row["n"] for row in brute_force]
    ax.plot(xs, ys, "o-", label="Mediana observada")
    ax.plot(
        xs,
        _normalized_curve(ys, theoretical),
        "--",
        label=r"$O(n 2^n)$ normalizada",
    )
    ax.set(title="Parte 1: fuerza bruta", xlabel="n: etapas", ylabel="Tiempo (s)")
    ax.set_yscale("log")
    ax.legend()

    ax = axes[1][0]
    greedy = selected("parte2", "voraz_set_cover")
    xs = [row["n"] for row in greedy]
    ys = [row["seconds_median"] for row in greedy]
    theoretical = [row["n"] * row["r"] ** 2 for row in greedy]
    ax.plot(xs, ys, "o-", label="Mediana observada")
    ax.plot(
        xs,
        _normalized_curve(ys, theoretical),
        "--",
        label=r"$O(n r^2)$ normalizada",
    )
    ax.set(title="Voraz Set Cover", xlabel="n: candidatas", ylabel="Tiempo (s)")
    ax.legend()

    ax = axes[1][1]
    mask_dp = sorted(
        (
            row
            for row in rows
            if row["subsystem"] == "parte2"
            and row["algorithm"] == "dp_mascara_riesgos"
        ),
        key=lambda row: row["r"],
    )
    xs = [row["r"] for row in mask_dp]
    ys = [row["seconds_median"] for row in mask_dp]
    theoretical = [row["candidates"] * 2**row["r"] for row in mask_dp]
    ax.plot(xs, ys, "o-", label="Mediana observada")
    ax.plot(
        xs,
        _normalized_curve(ys, theoretical),
        "--",
        label=r"$O(n 2^r)$ normalizada",
    )
    ax.set(title="DP por máscaras", xlabel="r: riesgos", ylabel="Tiempo (s)")
    ax.set_yscale("log")
    ax.legend()

    ax = axes[2][0]
    for algorithm, label in (
        ("dp_conjunta_exacta", "DP conjunta exacta"),
        ("voraz_mas_dp", "Voraz + DP"),
        ("busqueda_local_10", "Búsqueda local (10)"),
        ("recocido_10", "Recocido (10)"),
    ):
        measurements = selected("parte3_conjunto", algorithm)
        ax.plot(
            [row["n"] for row in measurements],
            [row["seconds_median"] for row in measurements],
            "o-",
            label=label,
        )
    ax.set(title="Parte 3: optimización conjunta (r fijo = 6)", xlabel="n: etapas", ylabel="Tiempo (s)")
    ax.legend(fontsize="small")

    ax = axes[2][1]
    for algorithm, label in (
        ("dag_exacto", "Exacto"),
        ("dag_heuristico", "Heurístico"),
    ):
        measurements = selected("parte3_dag", algorithm)
        ax.plot(
            [row["n"] for row in measurements],
            [row["seconds_median"] for row in measurements],
            "o-",
            label=label,
        )
    ax.set(title="Parte 3: optimización DAG", xlabel="n: etapas", ylabel="Tiempo (s)")
    ax.set_yscale("log")
    ax.legend()
    fig.suptitle("Validación experimental de complejidad", fontsize=16)
    fig.savefig(output / "tiempo_vs_n.png", dpi=160)
    plt.close(fig)

    greedy_scaling = selected("parte2", "voraz_set_cover_n_r_scaling")
    scaling_xs = [row["n"] for row in greedy_scaling]
    scaling_ys = [row["seconds_median"] for row in greedy_scaling]
    scaling_theoretical = [
        row["n"] * row["r"] ** 2 for row in greedy_scaling
    ]
    fig, ax = plt.subplots(figsize=(8, 5), constrained_layout=True)
    ax.plot(scaling_xs, scaling_ys, "o-", label="Mediana observada (n=r; n rondas)")
    ax.plot(
        scaling_xs,
        _normalized_curve(scaling_ys, scaling_theoretical, anchor=-1),
        "--",
        label=r"$O(n r^2)$ normalizada al último dato",
    )
    ax.set(
        title="Voraz: escalamiento conjunto en n y r",
        xlabel="n = r: candidatas/riesgos",
        ylabel="Tiempo (s)",
        xscale="log",
        yscale="log",
    )
    ax.legend()
    fig.savefig(output / "voraz_complejidad_nr2.png", dpi=160)
    plt.close(fig)

    by_r = bound_result["by_risk_count"]
    fig, ax = plt.subplots(figsize=(8, 5), constrained_layout=True)
    ax.plot(
        [item["r"] for item in by_r],
        [item["maximum_ratio"] for item in by_r],
        "o-",
        label="Máxima razón observada (voraz/óptimo)",
    )
    ax.plot(
        [item["r"] for item in by_r],
        [item["H_r"] for item in by_r],
        "s--",
        label=r"$H_r$",
    )
    ax.set(
        title="Set Cover estándar: verificación empírica de la cota armónica",
        xlabel="r: número de riesgos",
        ylabel="Razón voraz / óptimo",
    )
    ax.legend()
    fig.savefig(output / "razon_voraz_vs_Hr.png", dpi=160)
    plt.close(fig)


def run_experiments(
    output: Path,
    seed: int = 20261206,
    repetitions: int = 5,
    trials_per_r: int = 100,
) -> dict:
    if repetitions < 1:
        raise ValueError("repetitions debe ser al menos 1")
    if trials_per_r < 1:
        raise ValueError("trials_per_r debe ser al menos 1")
    output.mkdir(parents=True, exist_ok=True)

    rows: List[dict] = []
    _record_chain(rows, repetitions)
    _record_cover(rows, repetitions, seed)
    _record_joint(rows, repetitions, seed)
    _record_dag(rows, repetitions)
    bound_result = _verify_harmonic_bound(seed, trials_per_r)

    summary = {
        "seed": seed,
        "repetitions_per_measurement": repetitions,
        "set_cover_bound_experiments_per_r": trials_per_r,
        "python_version": sys.version,
        "platform": platform.platform(),
        "time_source": "time.perf_counter",
        "measurements": rows,
        "set_cover_harmonic_bound": bound_result,
    }
    (output / "resultados_complejidad.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    with (output / "mediciones_complejidad.csv").open(
        "w",
        newline="",
        encoding="utf-8",
    ) as csv_file:
        fieldnames = list(rows[0])
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            csv_row = dict(row)
            csv_row["samples_seconds"] = json.dumps(row["samples_seconds"])
            writer.writerow(csv_row)
    (output / "verificacion_cota_Hr.json").write_text(
        json.dumps(bound_result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    _plot_results(rows, bound_result, output)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Mide las partes 1, 2 y 3; genera CSV, JSON y gráficas PNG."
    )
    parser.add_argument(
        "--salida",
        default="salidas/validacion_experimental",
        help="Directorio de resultados (por defecto: salidas/validacion_experimental)",
    )
    parser.add_argument("--semilla", type=int, default=20261206)
    parser.add_argument("--repeticiones", type=int, default=5)
    parser.add_argument("--instancias-cota", type=int, default=100)
    args = parser.parse_args()
    summary = run_experiments(
        Path(args.salida),
        seed=args.semilla,
        repetitions=args.repeticiones,
        trials_per_r=args.instancias_cota,
    )
    bound = summary["set_cover_harmonic_bound"]
    print(
        json.dumps(
            {
                "output_directory": str(Path(args.salida).resolve()),
                "measurement_rows": len(summary["measurements"]),
                "set_cover_instances": bound["total_trials"],
                "maximum_observed_ratio": bound["maximum_observed_ratio"],
                "maximum_ratio_over_H_r": bound["maximum_ratio_over_H_r"],
                "all_trials_within_H_r": bound["all_trials_within_H_r"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
