from __future__ import annotations

import argparse
import csv
import gc
import json
import math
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
from subproyecto3.cobertura import (
    resolver_cobertura_exacta,
    voraz_cobertura,
    voraz_cobertura_referencia,
)
from subproyecto3.dag import _Grafo, resolver_dag_exacta, resolver_dag_heuristica
from subproyecto3.presupuesto_unico import resolver_presupuesto_unico
from subproyecto3.conjunto import (
    mejorar_conjunto_local,
    resolver_conjunto_exacta,
    resolver_conjunto_heuristica,
    resolver_conjunto_recocido,
)
from subproyecto3.models import Entrada, Etapa, Interaccion


def _harmonic(number: int) -> float:
    return sum(1 / divisor for divisor in range(1, number + 1))


# Las operaciones muy cortas (microsegundos) son sensibles al ruido del
# planificador. Para ellas se toman más muestras, cada una de UNA sola llamada
# (sin bucles internos, que dejarían la caché más caliente en los tamaños
# pequeños y sesgarían la pendiente), y se reporta la mediana de todas.
MIN_TOTAL_SECONDS = 0.05
MAX_SAMPLES = 301
SAMPLES_SAVED = 15  # muestras que se guardan en CSV/JSON (la mediana usa todas)


def _measure(action: Callable[[], object], repetitions: int) -> Dict[str, object]:
    samples = []
    gc.collect()
    gc.disable()  # evita pausas del recolector dentro de la medición
    try:
        start = time.perf_counter()
        action()  # calentamiento y estimación de la duración de una llamada
        probe = time.perf_counter() - start
        count = max(
            repetitions,
            min(MAX_SAMPLES, int(MIN_TOTAL_SECONDS / max(probe, 1e-9)) + 1),
        )
        for _ in range(count):
            start = time.perf_counter()
            action()
            samples.append(time.perf_counter() - start)
    finally:
        gc.enable()
    return {
        "seconds_median": statistics.median(samples),
        "seconds_min": min(samples),
        "seconds_max": max(samples),
        "sample_count": len(samples),
        "samples_seconds": samples[:SAMPLES_SAVED],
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


def _nested_sets(risks: int, candidates: int) -> List[List[str]]:
    """Familia de peor caso para el análisis O(n r^2) del voraz de libro.

    El bloque H tiene r/2 riesgos y x_1..x_{r/2} son los demás. Las candidatas
    "reales" son H + {x_i} (tamaño r/2 + 1): la primera cubre H y cada ronda
    posterior cubre exactamente un x_i, de modo que hay r/2 = Theta(r) rondas,
    cada una recorre las n candidatas y cada |S| = Theta(r). Los señuelos
    hasta completar n candidatas son copias de H (ganancia 0 tras la
    primera ronda, pero igualmente recorridas, con |S| = r/2).
    """
    half = risks // 2
    block = [f"H{i:04}" for i in range(half)]
    sets = [block + [f"X{i:04}"] for i in range(half)]
    while len(sets) < candidates:
        sets.append(list(block))
    return sets


def _nested_universe(risks: int) -> List[str]:
    half = risks // 2
    return [f"H{i:04}" for i in range(half)] + [f"X{i:04}" for i in range(half)]


def _nested_entrada(risks: int, candidates: int) -> Entrada:
    sets = _nested_sets(risks, candidates)
    return Entrada(
        presupuesto=0,
        etapas=[],
        categorias=set(_nested_universe(risks)),
        interacciones=[
            Interaccion(id=f"C{i:05}", categorias=frozenset(c))
            for i, c in enumerate(sets)
        ],
        formato="set_cover_sin_exclusividad",
    )


def _weighted_cover_instance(
    number_of_risks: int,
    number_of_candidates: int,
    generator: random.Random,
) -> Entrada:
    base = _set_cover_instance(number_of_risks, number_of_candidates, generator)
    return Entrada(
        presupuesto=0,
        etapas=[],
        categorias=base.categorias,
        interacciones=[
            Interaccion(
                id=item.id,
                categorias=item.categorias,
                costo_auditoria=generator.randint(1, 20),
            )
            for item in base.interacciones
        ],
        formato="set_cover_sin_exclusividad",
    )


def _adversarial_sets(k: int):
    """Peor caso clásico: óptimo = 2 filas; el voraz elige k columnas (razón k/2)."""
    row_size = 2**k - 1
    rows = [[f"a{i}" for i in range(row_size)], [f"b{i}" for i in range(row_size)]]
    columns, start = [], 0
    for j in range(1, k + 1):
        width = 2 ** (j - 1)
        columns.append(rows[0][start : start + width] + rows[1][start : start + width])
        start += width
    return rows[0] + rows[1], rows + columns[::-1]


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
    # (a) n variable con r fijo: T = O(n r^2) es lineal en n.
    fixed_risks = 128
    for number in (64, 128, 256, 512, 1024):
        sets = _nested_sets(fixed_risks, number)
        universe = _nested_universe(fixed_risks)
        instance = _nested_entrada(fixed_risks, number)
        for algorithm, action in (
            ("voraz_referencia_conjuntos", lambda: voraz_cobertura_referencia(universe, sets)),
            ("voraz_mascaras_bits", lambda: voraz_cobertura(instance)),
        ):
            _record(
                rows, "parte2", algorithm, number, fixed_risks, number, 0,
                _measure(action, repetitions), "n * r^2 (r fijo => lineal en n)",
            )
    # (b) n y r crecen juntos (n = r/2): T = O(n r^2) = O(r^3).
    for risks in (32, 64, 128, 256, 512):
        number = risks // 2
        sets = _nested_sets(risks, number)
        universe = _nested_universe(risks)
        instance = _nested_entrada(risks, number)
        for algorithm, action in (
            ("voraz_referencia_n_r", lambda: voraz_cobertura_referencia(universe, sets)),
            ("voraz_mascaras_n_r", lambda: voraz_cobertura(instance)),
        ):
            _record(
                rows, "parte2", algorithm, number, risks, number, 0,
                _measure(action, repetitions), "n * r^2, con n=r/2",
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


def _record_segunda_entrega(rows: List[dict], repetitions: int) -> None:
    """Piezas nuevas de G3: auditoría ponderada, presupuesto único y DAG."""
    fixed_risks = 6
    for number in (8, 16, 32, 64, 128, 256):
        instance = _joint_instance(number, fixed_risks)
        candidates = len(instance.interacciones)
        _record(
            rows, "segunda_entrega", "auditoria_ponderada_voraz_con_traza",
            number, fixed_risks, candidates, 0,
            _measure(lambda: voraz_cobertura(instance, ponderado=True), repetitions),
            "min(g,r) (m+g) r  (r fijo => lineal en n)",
        )
    for number in (8, 16, 32, 64, 128):
        instance = _joint_instance(number, fixed_risks)
        candidates = len(instance.interacciones)
        _record(
            rows, "segunda_entrega", "presupuesto_unico",
            number, fixed_risks, candidates, instance.presupuesto_conjunto or 0,
            _measure(lambda: resolver_presupuesto_unico(instance), repetitions),
            "2^r m + n B",
        )
    # Evaluación de la ruta crítica (con el grafo ya preparado): O(n + m).
    for number in (256, 512, 1024, 2048, 4096, 8192):
        instance = _dag_instance(number)
        grafo = _Grafo(instance)
        _record(
            rows, "segunda_entrega", "dag_ruta_critica",
            number, 0, 0, 0,
            _measure(lambda: grafo.ruta_critica(), repetitions),
            "n + m",
            edges=len(instance.precedencias),
        )
    for number in (16, 32, 64, 128, 256, 512, 1024):
        instance = _chain_instance(number)
        _record(
            rows, "segunda_entrega", "dag_exacto_cadena_mochila",
            number, 0, 0, instance.presupuesto,
            _measure(lambda: resolver_dag_exacta(instance), repetitions),
            "n * B",
            edges=len(instance.precedencias),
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
    for number in (4, 6, 8, 10, 12, 14):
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
    """Razón voraz/óptimo en Set Cover estándar (sin exclusividad) frente a H_r."""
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
            d_max = max(len(candidate.categorias) for candidate in instance.interacciones)
            passed = ratio <= harmonic_r + 1e-12
            record = {
                "r": risks,
                "n": maximum_candidates,
                "trial": trial,
                "greedy": greedy["objetivo"],
                "optimum": optimum,
                "ratio": ratio,
                "H_r": harmonic_r,
                "d_max": d_max,
                "H_d": _harmonic(d_max),
                "no_exclusivity": all(
                    candidate.grupo_exclusivo is None
                    for candidate in instance.interacciones
                ),
                "within_H_r": passed,
            }
            ratios_for_r.append(ratio)
            d_values.append(d_max)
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


def _verify_weighted_bound(seed: int, trials_per_r: int) -> dict:
    """Cobertura ponderada: voraz costo/riesgos-nuevos <= H(d) * óptimo (Chvátal, 1979)."""
    by_risk_count = []
    violations = []
    total = 0
    worst = 0.0
    for risks in range(4, 13):
        candidates = max(8, risks * 2)
        ratios, margins = [], []
        for trial in range(trials_per_r):
            generator = random.Random(seed + 7 * risks * 100_003 + trial)
            instance = _weighted_cover_instance(risks, candidates, generator)
            optimum = resolver_cobertura_exacta(instance, ponderado=True)["objetivo"]
            greedy = voraz_cobertura(instance, ponderado=True)["objetivo"]
            d_max = max(len(c.categorias) for c in instance.interacciones)
            ratio = greedy / optimum
            bound = _harmonic(d_max)
            ratios.append(ratio)
            margins.append(ratio / bound)
            total += 1
            if ratio > bound + 1e-12:
                violations.append({"r": risks, "trial": trial, "ratio": ratio, "H_d": bound})
        worst = max(worst, max(margins))
        by_risk_count.append(
            {
                "r": risks,
                "trials": trials_per_r,
                "maximum_ratio": max(ratios),
                "mean_ratio": statistics.mean(ratios),
                "maximum_ratio_over_H_d": max(margins),
            }
        )
    return {
        "seed": seed,
        "trials_per_r": trials_per_r,
        "total_trials": total,
        "bound": "H(d), d = tamaño máximo de una candidata (Chvátal, 1979)",
        "maximum_ratio_over_bound": worst,
        "violations": violations,
        "all_trials_within_bound": not violations,
        "by_risk_count": by_risk_count,
    }


def _adversarial_family() -> dict:
    """Peor caso clásico del voraz: la razón crece con r (~ log r / 2) sin pasar de H_r."""
    points = []
    for k in range(2, 8):
        universe, sets = _adversarial_sets(k)
        risks = len(universe)
        greedy_reference = len(voraz_cobertura_referencia(universe, sets))
        instance = Entrada(
            presupuesto=0, etapas=[], categorias=set(universe),
            interacciones=[
                Interaccion(id=f"C{i:03}", categorias=frozenset(c))
                for i, c in enumerate(sets)
            ],
            formato="set_cover_sin_exclusividad",
        )
        greedy_bitmask = voraz_cobertura(instance)["objetivo"]
        # Óptimo = 2 (las dos filas cubren todo y ninguna candidata sola lo hace).
        optimum_proved = 2
        optimum_dp = (
            resolver_cobertura_exacta(instance)["objetivo"] if risks <= 14 else None
        )
        points.append(
            {
                "k": k,
                "r": risks,
                "greedy_reference": greedy_reference,
                "greedy_bitmask": greedy_bitmask,
                "optimum": optimum_proved,
                "optimum_verified_by_dp": optimum_dp,
                "ratio": greedy_reference / optimum_proved,
                "H_r": _harmonic(risks),
                "within_H_r": greedy_reference / optimum_proved <= _harmonic(risks),
            }
        )
    return {
        "construction": "dos filas (óptimo=2) y k columnas de tamaño 2^j; el voraz elige las k columnas",
        "points": points,
        "all_within_H_r": all(point["within_H_r"] for point in points),
    }


def _log_fit_scale(values: Sequence[float], theory: Sequence[float]) -> float:
    """Constante a que minimiza el error cuadrático de log(valor) - log(a * teoría)."""
    logs = [math.log(v) - math.log(t) for v, t in zip(values, theory) if v > 0 and t > 0]
    return math.exp(sum(logs) / len(logs))


def _fitted_curve(values: Sequence[float], theory: Sequence[float]) -> List[float]:
    scale = _log_fit_scale(values, theory)
    return [scale * point for point in theory]


def _fit_two_terms(values, first, second):
    """Mínimos cuadrados relativos de T = a*first + b*second con a, b >= 0."""
    weights = [1.0 / (v * v) for v in values]
    s11 = sum(w * x * x for w, x in zip(weights, first))
    s12 = sum(w * x * y for w, x, y in zip(weights, first, second))
    s22 = sum(w * y * y for w, y in zip(weights, second))
    b1 = sum(w * x * v for w, x, v in zip(weights, first, values))
    b2 = sum(w * y * v for w, y, v in zip(weights, second, values))
    det = s11 * s22 - s12 * s12
    a = (b1 * s22 - b2 * s12) / det if det else 0.0
    b = (s11 * b2 - s12 * b1) / det if det else 0.0
    if a < 0 or b < 0:
        a, b = (b1 / s11, 0.0) if a < 0 else (0.0, b2 / s22)
    return a, b


def _exponent(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Pendiente de la regresión lineal de log(y) sobre log(x)."""
    lx = [math.log(x) for x in xs]
    ly = [math.log(y) for y in ys]
    mx, my = statistics.mean(lx), statistics.mean(ly)
    return sum((a - mx) * (b - my) for a, b in zip(lx, ly)) / sum((a - mx) ** 2 for a in lx)


def _series(rows: List[dict], algorithm: str, key: str = "n") -> List[dict]:
    return sorted((r for r in rows if r["algorithm"] == algorithm), key=lambda r: r[key])


def _empirical_exponents(rows: List[dict]) -> List[dict]:
    """Exponente medido vs exponente teórico para las cotas polinomiales."""
    spec = [
        ("dp_aceleracion", "n", 2.0, "n*B con B=3n"),
        ("voraz_referencia_conjuntos", "n", 1.0, "n*r^2 con r fijo"),
        ("voraz_referencia_n_r", "r", 3.0, "n*r^2 con n=r/2"),
        ("voraz_mascaras_bits", "n", 1.0, "n*r*ceil(r/w), r fijo"),
        ("voraz_mascaras_n_r", "r", None, "n*r*ceil(r/w), entre 2 y 3"),
        ("auditoria_ponderada_voraz_con_traza", "n", 1.0, "min(g,r)(m+g)r con r fijo"),
        ("dag_ruta_critica", "n", 1.0, "n+m con m~4n/3"),
        ("dag_heuristico", "n", 2.0, "n(n+m) con m~4n/3"),
        ("dag_exacto_cadena_mochila", "n", 2.0, "n*B con B=3n"),
    ]
    out = []
    for algorithm, key, theory, note in spec:
        serie = _series(rows, algorithm, key)
        if len(serie) < 3:
            continue
        xs = [r[key] for r in serie]
        ys = [r["seconds_median"] for r in serie]
        # Se descartan los puntos de ruido por debajo de 50 µs para estimar la pendiente.
        pares = [(x, y) for x, y in zip(xs, ys) if y > 5e-5]
        if len(pares) < 3:
            pares = list(zip(xs, ys))
        measured = _exponent(*zip(*pares))
        # Pendiente entre tamaños consecutivos: su mediana no se deja engañar por
        # un cambio de régimen de memoria (el conjunto de trabajo deja de caber en
        # caché), que desplaza de golpe la pendiente global.
        locales = [
            math.log(y1 / y0) / math.log(x1 / x0)
            for (x0, y0), (x1, y1) in zip(pares, pares[1:])
        ]
        out.append(
            {
                "algorithm": algorithm,
                "x_axis": key,
                "points": len(pares),
                "measured_exponent": measured,
                "median_local_exponent": statistics.median(locales),
                "theoretical_exponent": theory,
                "model": note,
            }
        )
    return out


def _plot_results(
    rows: List[dict],
    bound_result: dict,
    weighted_result: dict,
    adversarial: dict,
    output: Path,
) -> None:
    def line(ax, serie, xkey, label, style="o-", **kwargs):
        ax.plot(
            [r[xkey] for r in serie],
            [r["seconds_median"] for r in serie],
            style,
            label=label,
            **kwargs,
        )

    def overlay(ax, serie, xkey, theory, label):
        values = [r["seconds_median"] for r in serie]
        ax.plot(
            [r[xkey] for r in serie],
            _fitted_curve(values, [theory(r) for r in serie]),
            "k--",
            linewidth=1.2,
            label=label,
        )

    # ---------------------------------------------------------------- panel general
    fig, axes = plt.subplots(3, 2, figsize=(13, 13), constrained_layout=True)

    ax = axes[0][0]
    serie = _series(rows, "dp_aceleracion")
    line(ax, serie, "n", "Mediana observada")
    overlay(ax, serie, "n", lambda r: r["n"] * (r["budget"] + 1), r"$c\cdot n(B+1)$ (T teórica)")
    ax.set(title="Parte 1: DP de aceleración (B = 3n)", xlabel="n: etapas", ylabel="Tiempo (s)")
    ax.legend()

    ax = axes[0][1]
    serie = _series(rows, "fuerza_bruta_mochila")
    line(ax, serie, "n", "Mediana observada")
    overlay(ax, serie, "n", lambda r: r["n"] * 2 ** r["n"], r"$c\cdot n2^n$ (T teórica)")
    ax.set(title="Parte 1: fuerza bruta", xlabel="n: etapas", ylabel="Tiempo (s)", yscale="log")
    ax.legend()

    ax = axes[1][0]
    serie = _series(rows, "voraz_referencia_conjuntos")
    line(ax, serie, "n", "Voraz de libro (conjuntos)")
    line(ax, _series(rows, "voraz_mascaras_bits"), "n", "Voraz entregado (máscaras)", "s-")
    overlay(ax, serie, "n", lambda r: r["n"] * r["r"] ** 2, r"$c\cdot nr^2$ (T teórica)")
    ax.set(
        title="Voraz Set Cover, r = 128 fijo",
        xlabel="n: candidatas",
        ylabel="Tiempo (s)",
        xscale="log",
        yscale="log",
    )
    ax.legend()

    ax = axes[1][1]
    serie = _series(rows, "dp_mascara_riesgos", "r")
    line(ax, serie, "r", "Mediana observada")
    overlay(ax, serie, "r", lambda r: r["candidates"] * 2 ** r["r"], r"$c\cdot n2^r$ (T teórica)")
    ax.set(title="DP por máscaras (n = 2r)", xlabel="r: riesgos", ylabel="Tiempo (s)", yscale="log")
    ax.legend()

    ax = axes[2][0]
    for algorithm, label in (
        ("dp_conjunta_exacta", "DP conjunta exacta"),
        ("voraz_mas_dp", "Voraz + DP"),
        ("busqueda_local_10", "Búsqueda local (10)"),
        ("recocido_10", "Recocido (10)"),
    ):
        line(ax, _series(rows, algorithm), "n", label)
    exacta = _series(rows, "dp_conjunta_exacta")
    overlay(
        ax, exacta, "n",
        lambda r: (r["budget"] + 1) * 2 ** r["r"] * math.log2(r["budget"] + 2)
        * (r["candidates"] + r["n"]),
        r"$c\cdot(B{+}1)2^r\log(B{+}2)\sum(q_i{+}1)$",
    )
    voraz = _series(rows, "voraz_mas_dp")
    overlay(ax, voraz, "n", lambda r: r["n"] * (r["budget"] + 1), r"$c\cdot nB$ (voraz+DP)")
    ax.set(
        title="Parte 3: optimización conjunta (r = 6, B = 2n)",
        xlabel="n: etapas", ylabel="Tiempo (s)", yscale="log",
    )
    ax.legend(fontsize="x-small")

    ax = axes[2][1]
    exacto = _series(rows, "dag_exacto")
    heur = _series(rows, "dag_heuristico")
    line(ax, exacto, "n", "Exacto")
    line(ax, heur, "n", "Heurístico")
    overlay(ax, exacto, "n", lambda r: 2 ** r["n"] * (r["n"] + r["edges"]), r"$c\cdot2^n(n{+}m)$")
    overlay(ax, heur, "n", lambda r: r["n"] * (r["n"] + r["edges"]), r"$c\cdot n(n{+}m)$")
    ax.set(title="Parte 3: optimización DAG", xlabel="n: etapas", ylabel="Tiempo (s)", yscale="log")
    ax.legend(fontsize="small")
    fig.suptitle("Validación experimental de complejidad (curvas punteadas: T(n) teórica ajustada)", fontsize=15)
    fig.savefig(output / "tiempo_vs_n.png", dpi=150)
    plt.close(fig)

    # ---------------------------------------------------------------- voraz n = r/2
    fig, ax = plt.subplots(figsize=(8, 5.5), constrained_layout=True)
    ref = _series(rows, "voraz_referencia_n_r", "r")
    msk = _series(rows, "voraz_mascaras_n_r", "r")
    e_ref = _exponent([r["r"] for r in ref], [r["seconds_median"] for r in ref])
    e_msk = _exponent([r["r"] for r in msk], [r["seconds_median"] for r in msk])
    line(ax, ref, "r", f"Voraz de libro: pendiente medida {e_ref:.2f}")
    line(ax, msk, "r", f"Voraz entregado (máscaras): pendiente {e_msk:.2f}", "s-")
    overlay(ax, ref, "r", lambda r: r["n"] * r["r"] ** 2, r"$c\cdot nr^2\;(=r^3/2)$: pendiente 3")
    ax.set(
        title="Voraz: n y r crecen juntos (n = r/2, peor caso anidado)",
        xlabel="r: riesgos", ylabel="Tiempo (s)", xscale="log", yscale="log",
    )
    ax.legend()
    fig.savefig(output / "voraz_complejidad_nr2.png", dpi=150)
    plt.close(fig)

    # ---------------------------------------------------------------- razón vs H_r
    by_r = bound_result["by_risk_count"]
    fig, ax = plt.subplots(figsize=(8.5, 5.5), constrained_layout=True)
    ax.plot([i["r"] for i in by_r], [i["maximum_ratio"] for i in by_r], "o-",
            label="Máx. razón, 900 instancias aleatorias")
    weighted = weighted_result["by_risk_count"]
    ax.plot([i["r"] for i in weighted], [i["maximum_ratio"] for i in weighted], "^-",
            label="Máx. razón ponderada, 900 instancias")
    points = adversarial["points"]
    ax.plot([p["r"] for p in points], [p["ratio"] for p in points], "d-",
            label="Familia de peor caso (óptimo = 2)")
    grid = list(range(2, 130))
    ax.plot(grid, [_harmonic(r) for r in grid], "k--", label=r"Cota $H_r$")
    ax.set(
        title="Verificación empírica de la cota armónica del voraz",
        xlabel="r: número de riesgos", ylabel="Razón voraz / óptimo", xscale="log",
    )
    ax.legend()
    fig.savefig(output / "razon_voraz_vs_Hr.png", dpi=150)
    plt.close(fig)

    # ---------------------------------------------------------------- segunda entrega
    fig, axes = plt.subplots(2, 3, figsize=(17, 9), constrained_layout=True)
    ax = axes[0][0]
    serie = _series(rows, "auditoria_ponderada_voraz_con_traza")
    line(ax, serie, "n", "Mediana observada")
    overlay(ax, serie, "n", lambda r: min(r["n"], r["r"]) * (2 * r["candidates"]) * r["r"],
            r"$c\cdot\min(g,r)(m{+}g)r$")
    ax.set(title="G3 · V1: auditoría ponderada (voraz + traza), r = 6",
           xlabel="n: etapas (g = n)", ylabel="Tiempo (s)", xscale="log", yscale="log")
    ax.legend()

    ax = axes[0][1]
    serie = _series(rows, "presupuesto_unico")
    line(ax, serie, "n", "Mediana observada")
    first = [2 ** r["r"] * r["candidates"] for r in serie]
    second = [r["n"] * (r["budget"] + 1) for r in serie]
    a, b = _fit_two_terms([r["seconds_median"] for r in serie], first, second)
    ax.plot([r["n"] for r in serie], [a * x + b * y for x, y in zip(first, second)], "k--",
            label=r"$a\,2^r m+b\,n(B{+}1)$ (T teórica)")
    ax.set(title="G3 · V2: presupuesto único (r = 6, B = 2n)",
           xlabel="n: etapas", ylabel="Tiempo (s)", xscale="log", yscale="log")
    ax.legend()

    ax = axes[1][0]
    exacto = _series(rows, "dag_exacto")
    heur = _series(rows, "dag_heuristico")
    line(ax, exacto, "n", "Exacto (enumeración)")
    line(ax, heur, "n", "Heurístico")
    overlay(ax, exacto, "n", lambda r: 2 ** r["n"] * (r["n"] + r["edges"]), r"$c\cdot2^n(n{+}m)$")
    overlay(ax, heur, "n", lambda r: r["n"] * (r["n"] + r["edges"]), r"$c\cdot n(n{+}m)$")
    ax.set(title="G3 · V3: paralelo sin cruce (DAG)", xlabel="n: etapas",
           ylabel="Tiempo (s)", yscale="log")
    ax.legend(fontsize="small")

    ax = axes[1][1]
    serie = _series(rows, "dag_exacto_cadena_mochila")
    line(ax, serie, "n", "Mediana observada")
    overlay(ax, serie, "n", lambda r: r["n"] * (r["budget"] + 1), r"$c\cdot n(B{+}1)$")
    ax.set(title="G3 · V3: en cadena el exacto es la mochila (B = 3n)",
           xlabel="n: etapas", ylabel="Tiempo (s)")
    ax.legend()
    ax = axes[0][2]
    serie = _series(rows, "dag_ruta_critica")
    line(ax, serie, "n", "Mediana observada")
    overlay(ax, serie, "n", lambda r: r["n"] + r["edges"], r"$c\cdot(n{+}m)$")
    ax.set(title="G3 · V3: ruta crítica en O(n + m)", xlabel="n: etapas",
           ylabel="Tiempo (s)", xscale="log", yscale="log")
    ax.minorticks_off()
    ax.set_xticks([r["n"] for r in serie])
    ax.set_xticklabels([str(r["n"]) for r in serie])
    ax.legend()

    axes[1][2].axis("off")
    fig.suptitle("Segunda entrega (G3): tiempo medido frente a T(n) teórica", fontsize=14)
    fig.savefig(output / "segunda_entrega_tiempos.png", dpi=150)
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
    _record_segunda_entrega(rows, repetitions)
    bound_result = _verify_harmonic_bound(seed, trials_per_r)
    weighted_result = _verify_weighted_bound(seed, trials_per_r)
    adversarial = _adversarial_family()
    exponents = _empirical_exponents(rows)

    summary = {
        "seed": seed,
        "repetitions_per_measurement": repetitions,
        "set_cover_bound_experiments_per_r": trials_per_r,
        "python_version": sys.version,
        "platform": platform.platform(),
        "time_source": "time.perf_counter",
        "measurements": rows,
        "empirical_exponents": exponents,
        "set_cover_harmonic_bound": bound_result,
        "weighted_set_cover_bound": weighted_result,
        "adversarial_family": adversarial,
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
    (output / "verificacion_cota_ponderada.json").write_text(
        json.dumps(weighted_result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output / "familia_adversaria_voraz.json").write_text(
        json.dumps(adversarial, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    _plot_results(rows, bound_result, weighted_result, adversarial, output)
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
                "weighted_instances": summary["weighted_set_cover_bound"]["total_trials"],
                "weighted_within_H_d": summary["weighted_set_cover_bound"]["all_trials_within_bound"],
                "adversarial_within_H_r": summary["adversarial_family"]["all_within_H_r"],
                "empirical_exponents": {
                    e["algorithm"]: [round(e["measured_exponent"], 2), e["theoretical_exponent"]]
                    for e in summary["empirical_exponents"]
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
