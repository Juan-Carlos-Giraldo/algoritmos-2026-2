"""Casos de control de la segunda entrega (G3): resultado, tiempo y traza.

    python controles_segunda_entrega.py [--salida salidas/segunda_entrega]

Ejecuta, sin editar la lógica del paquete, un control por variante (V1, V2 y V3)
y guarda un JSON por control con el resultado, la traza y el tiempo (mediana de
varias repeticiones con ``time.perf_counter``). Termina con código 1 si algún
total, subconjunto o duración difiere de lo esperado. En V3 la guía fija el grafo,
B = 4 y los resultados (heurística {B} con 35, óptimo {C} con 28); los costos de
la instancia ``casos_control/paralelo_sin_cruce_B4.json`` los eligió el equipo.

Si existe ``data-segunda-entrega/g3`` (datos de prueba del monitor, sin
resultados), ejecuta además V1, V2 y V3 sobre ``variante_1/2/3.json`` y las
compara con un oráculo de fuerza bruta que solo lee el JSON.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from subproyecto3.cadena_dp import CadenaDP  # noqa: E402
from subproyecto3.cargador_validador import cargar_entrada  # noqa: E402
from subproyecto3.cobertura import comparar_cobertura  # noqa: E402
from subproyecto3.dag import (  # noqa: E402
    resolver_dag_exacta,
    resolver_dag_heuristica,
)
from subproyecto3.presupuesto_unico import resolver_presupuesto_unico  # noqa: E402

SEMILLA = 20261206  # los algoritmos son deterministas; se registra por trazabilidad
G3 = ROOT / "entrada_G3_mochila_20_nodos_ejemplo.json"
CONTROL_PARALELO = ROOT / "casos_control" / "paralelo_sin_cruce_B4.json"


def _tiempo(accion, repeticiones):
    muestras = []
    resultado = None
    for _ in range(repeticiones):
        inicio = time.perf_counter()
        resultado = accion()
        muestras.append(time.perf_counter() - inicio)
    return resultado, {
        "repeticiones": repeticiones,
        "mediana_s": statistics.median(muestras),
        "minimo_s": min(muestras),
        "maximo_s": max(muestras),
    }


def _verificar(nombre, condiciones, fallos):
    estado = []
    for descripcion, obtenido, esperado in condiciones:
        ok = obtenido == esperado
        estado.append(
            {"control": descripcion, "obtenido": obtenido, "esperado": esperado, "cumple": ok}
        )
        if not ok:
            fallos.append(f"{nombre}: {descripcion}: obtenido {obtenido!r}, esperado {esperado!r}")
    return estado


def control_auditoria_ponderada(repeticiones, fallos):
    entrada = cargar_entrada(str(G3))
    resultado, tiempo = _tiempo(
        lambda: comparar_cobertura(entrada, ponderado=True), repeticiones
    )
    voraz, exacta = resultado["voraz"], resultado["exacta"]
    pasos = [paso["elegida"] for paso in voraz["traza"]]
    return {
        "variante": "G3 V1: auditoría ponderada por costo",
        "entrada": G3.name,
        "semilla": SEMILLA,
        "tiempo": tiempo,
        "cota": {
            "d_max": resultado["d_max"],
            "H_d": resultado["cota_armonica_h_d"],
            "razon_observada": resultado["razon_aproximacion"],
            "cumple_H_d": resultado["cumple_cota_armonica_medida"],
            "garantia_teorica_aplicable": resultado["garantia_teorica_h_d_aplicable"],
            "referencia": "Chvátal (1979): el voraz costo/riesgos-nuevos usa a lo sumo H(d) veces el óptimo en Set Cover ponderado",
        },
        "exacta": {k: exacta[k] for k in ("variantes_auditadas", "costo_auditoria")},
        "voraz": {k: voraz[k] for k in ("variantes_auditadas", "costo_auditoria")},
        "traza_voraz": voraz["traza"],
        "verificaciones": _verificar(
            "V1",
            [
                ("costo mínimo (DP exacta)", exacta["costo_auditoria"], 24),
                ("costo del voraz ponderado", voraz["costo_auditoria"], 26),
                ("pasos trazados = variantes elegidas", len(pasos), len(voraz["variantes_auditadas"])),
                ("traza termina sin riesgos pendientes", voraz["traza"][-1]["riesgos_pendientes"], []),
            ],
            fallos,
        ),
    }


def control_presupuesto_unico(repeticiones, fallos):
    entrada = cargar_entrada(str(G3))
    resultado, tiempo = _tiempo(
        lambda: resolver_presupuesto_unico(entrada), repeticiones
    )
    return {
        "variante": "G3 V2: un solo presupuesto B para auditar y acelerar",
        "entrada": G3.name,
        "semilla": SEMILLA,
        "tiempo": tiempo,
        "resultado": resultado,
        "verificaciones": _verificar(
            "V2",
            [
                ("B", resultado["presupuesto_B"], 100),
                ("costo de la cobertura mínima", resultado["cobertura_exacta"]["costo_auditoria"], 24),
                ("costo de la cobertura voraz", resultado["cobertura_voraz"]["costo_auditoria"], 26),
                ("reducción con cobertura exacta = fila[B - C*]",
                 resultado["con_cobertura_exacta"]["reduccion_tiempo"],
                 resultado["ultima_fila_dp"][100 - 24]),
                ("reducción con cobertura voraz = fila[B - Cv]",
                 resultado["con_cobertura_voraz"]["reduccion_tiempo"],
                 resultado["ultima_fila_dp"][100 - 26]),
                ("reducción perdida por el voraz", resultado["perdida_reduccion_por_voraz"], 2),
            ],
            fallos,
        ),
    }


def control_paralelo_sin_cruce(repeticiones, fallos):
    entrada = cargar_entrada(str(CONTROL_PARALELO))
    heuristica, t_h = _tiempo(lambda: resolver_dag_heuristica(entrada), repeticiones)
    exacta, t_e = _tiempo(lambda: resolver_dag_exacta(entrada), repeticiones)

    # Sobre una cadena el exacto debe coincidir con la mochila de la primera entrega.
    cadena = cargar_entrada(str(G3))
    exacta_cadena = resolver_dag_exacta(cadena)
    mochila = CadenaDP(cadena)
    seleccion, reduccion, _ = mochila.reconstruir()

    return {
        "variante": "G3 V3: paralelo sin cruce (A->B, A->C, B->C, C->D), B = 4",
        "entrada": CONTROL_PARALELO.name,
        "origen_instancia": "construida por el equipo",
        "aviso": (
            "La guía fija el grafo, B = 4 y los resultados (heurística {B} con 35, "
            "óptimo {C} con 28), pero no publica tiempos ni costos. Esta instancia "
            "es una elección del equipo que reproduce esos resultados."
        ),
        "semilla": SEMILLA,
        "tiempo": {"heuristica": t_h, "exacta": t_e},
        "heuristica": heuristica,
        "exacta": exacta,
        "cadena": {
            "entrada": G3.name,
            "exacta_dag": {
                k: exacta_cadena[k]
                for k in ("metodo", "etapas_aceleradas", "reduccion_ruta_critica", "duracion_ruta_critica")
            },
            "mochila_etapa_1": {
                "etapas_aceleradas": sorted(seleccion),
                "reduccion_maxima": reduccion,
                "duracion_total": mochila.duracion_total(seleccion),
            },
        },
        "verificaciones": _verificar(
            "V3",
            [
                ("subconjunto de la heurística", heuristica["etapas_aceleradas"], ["B"]),
                ("duración de la heurística", heuristica["duracion_ruta_critica"], 35),
                ("subconjunto del óptimo", exacta["etapas_aceleradas"], ["C"]),
                ("duración del óptimo", exacta["duracion_ruta_critica"], 28),
                ("cadena: subconjunto = mochila", exacta_cadena["etapas_aceleradas"], sorted(seleccion)),
                ("cadena: reducción = mochila", exacta_cadena["reduccion_ruta_critica"], reduccion),
                ("cadena: duración = mochila", exacta_cadena["duracion_ruta_critica"], mochila.duracion_total(seleccion)),
            ],
            fallos,
        ),
    }


# ---------------------------------------------------------------------------
# Datos de prueba del monitor (data-segunda-entrega/g3). No traen resultado:
# cada control compara el paquete con un oráculo de fuerza bruta que solo lee
# el JSON (sin importar subproyecto3) y repite la traza del voraz.
# ---------------------------------------------------------------------------
DATOS_MONITOR = ROOT / "data-segunda-entrega" / "g3"
LIMITE_ORACULO = 16  # 2^16 subconjuntos como máximo en la fuerza bruta


def _leer(ruta):
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def _riesgos(etapa):
    return set(etapa["riesgos_cubiertos_auditoria_completa"])


def _oraculo_cobertura(payload):
    """Costo mínimo de cubrir todos los riesgos, por fuerza bruta."""
    etapas = payload["etapas"]
    universo = {c["id"] for c in payload["categorias_riesgo"]}
    assert len(etapas) <= LIMITE_ORACULO
    mejor = None
    for mascara in range(1 << len(etapas)):
        elegidas = [e for k, e in enumerate(etapas) if mascara >> k & 1]
        cubierto = set().union(*[_riesgos(e) for e in elegidas]) if elegidas else set()
        if cubierto >= universo:
            costo = sum(e["costo_auditoria"] for e in elegidas)
            if mejor is None or costo < mejor[0]:
                mejor = (costo, sorted(e["id"] for e in elegidas))
    return mejor


def _traza_es_voraz(payload, traza):
    """Cada paso elige una candidata que minimiza costo / riesgos nuevos."""
    from fractions import Fraction

    etapas = {e["id"]: e for e in payload["etapas"]}
    cubierto, usadas = set(), set()
    for paso in traza:
        etapa_id = paso["elegida"].split(":")[0]
        mejores = [
            Fraction(e["costo_auditoria"], len(_riesgos(e) - cubierto))
            for i, e in etapas.items()
            if i not in usadas and _riesgos(e) - cubierto
        ]
        elegida = etapas[etapa_id]
        if Fraction(elegida["costo_auditoria"], len(_riesgos(elegida) - cubierto)) != min(mejores):
            return False
        cubierto |= _riesgos(elegida)
        usadas.add(etapa_id)
    return cubierto >= {c["id"] for c in payload["categorias_riesgo"]}


def _costos_voraz_por_desempate(payload):
    """Costos que puede devolver el voraz ponderado según cómo se desempate.

    Explora, en cada ronda, todas las candidatas empatadas en la razón mínima
    costo / riesgos nuevos. Informativo: la guía no fija el desempate de la
    auditoría. Solo para datos con una interacción por etapa (monitor).
    """
    from fractions import Fraction

    etapas = payload["etapas"]
    assert len(etapas) <= LIMITE_ORACULO
    universo = {c["id"] for c in payload["categorias_riesgo"]}
    riesgos = [_riesgos(e) for e in etapas]
    costos = [e["costo_auditoria"] for e in etapas]
    posibles = set()

    def explorar(cubierto, usadas, costo):
        if cubierto >= universo:
            posibles.add(costo)
            return
        candidatas = [
            (Fraction(costos[i], len(riesgos[i] - cubierto)), i)
            for i in range(len(etapas))
            if i not in usadas and riesgos[i] - cubierto
        ]
        minimo = min(razon for razon, _ in candidatas)
        for razon, i in candidatas:
            if razon == minimo:
                explorar(cubierto | riesgos[i], usadas | {i}, costo + costos[i])

    explorar(set(), frozenset(), 0)
    return sorted(posibles)


def _fila_mochila(payload, capacidad):
    fila = [0] * (capacidad + 1)
    for e in payload["etapas"]:
        c, r = e["costo_aceleracion"], e["reduccion_tiempo_si_acelera"]
        for b in range(capacidad, c - 1, -1):
            fila[b] = max(fila[b], fila[b - c] + r)
    return fila


def _duracion_dag(payload, aceleradas):
    sucesores = {e["id"]: [] for e in payload["etapas"]}
    for arista in payload["flujo"]:
        sucesores[arista["origen"]].append(arista["destino"])
    duracion = {
        e["id"]: e["duracion_normal"]
        - (e["reduccion_tiempo_si_acelera"] if e["id"] in aceleradas else 0)
        for e in payload["etapas"]
    }
    memo = {}

    def larga(u):
        if u not in memo:
            memo[u] = duracion[u] + max((larga(v) for v in sucesores[u]), default=0)
        return memo[u]

    return max(larga(u) for u in sucesores)


def _oraculo_dag(payload):
    etapas = payload["etapas"]
    presupuesto = payload["parametros"]["presupuesto_aceleracion_B"]
    assert len(etapas) <= LIMITE_ORACULO
    mejor = None
    for mascara in range(1 << len(etapas)):
        elegidas = {e["id"] for k, e in enumerate(etapas) if mascara >> k & 1}
        costo = sum(e["costo_aceleracion"] for e in etapas if e["id"] in elegidas)
        if costo <= presupuesto:
            clave = (_duracion_dag(payload, elegidas), costo)
            if mejor is None or clave < mejor:
                mejor = clave
    return mejor


def control_monitor_v1(repeticiones, fallos):
    ruta = DATOS_MONITOR / "variante_1.json"
    payload = _leer(ruta)
    entrada = cargar_entrada(str(ruta))
    resultado, tiempo = _tiempo(lambda: comparar_cobertura(entrada, ponderado=True), repeticiones)
    voraz, exacta = resultado["voraz"], resultado["exacta"]
    minimo = _oraculo_cobertura(payload)
    posibles = _costos_voraz_por_desempate(payload)
    return {
        "variante": "Datos del monitor · G3 V1: auditoría ponderada (variante_1.json)",
        "entrada": f"data-segunda-entrega/g3/{ruta.name}",
        "semilla": SEMILLA,
        "tiempo": tiempo,
        "oraculo_fuerza_bruta": {"costo_minimo": minimo[0], "variantes": minimo[1]},
        "sensibilidad_al_desempate": {
            "regla_implementada": "razón costo/riesgos nuevos mínima; a igual razón, id de candidata lexicográficamente menor",
            "costos_posibles_del_voraz": posibles,
            "nota": "La guía no fija el desempate de la auditoría; el costo del voraz depende de él.",
        },
        "cota": {
            "d_max": resultado["d_max"],
            "H_d": resultado["cota_armonica_h_d"],
            "razon_observada": resultado["razon_aproximacion"],
            "cumple_H_d": resultado["cumple_cota_armonica_medida"],
        },
        "exacta": {k: exacta[k] for k in ("variantes_auditadas", "costo_auditoria")},
        "voraz": {k: voraz[k] for k in ("variantes_auditadas", "costo_auditoria")},
        "traza_voraz": voraz["traza"],
        "verificaciones": _verificar(
            "Monitor V1",
            [
                ("costo mínimo de la DP = fuerza bruta", exacta["costo_auditoria"], minimo[0]),
                ("el voraz repite su traza eligiendo costo/nuevos mínimo", _traza_es_voraz(payload, voraz["traza"]), True),
                ("el voraz cubre todos los riesgos", voraz["traza"][-1]["riesgos_pendientes"], []),
                ("costo del voraz >= óptimo", voraz["costo_auditoria"] >= minimo[0], True),
                ("el costo del voraz es alcanzable con algún desempate", voraz["costo_auditoria"] in posibles, True),
                ("costo del voraz <= H(d) · óptimo", resultado["cumple_cota_armonica_medida"], True),
            ],
            fallos,
        ),
    }


def control_monitor_v2(repeticiones, fallos):
    ruta = DATOS_MONITOR / "variante_2.json"
    payload = _leer(ruta)
    entrada = cargar_entrada(str(ruta))
    resultado, tiempo = _tiempo(lambda: resolver_presupuesto_unico(entrada), repeticiones)
    B = payload["parametros"]["presupuesto_conjunto_aceleracion_y_auditoria"]
    minimo = _oraculo_cobertura(payload)
    fila = _fila_mochila(payload, B)
    cv = resultado["cobertura_voraz"]["costo_auditoria"]
    posibles = _costos_voraz_por_desempate(payload)
    return {
        "variante": "Datos del monitor · G3 V2: un solo presupuesto B (variante_2.json)",
        "entrada": f"data-segunda-entrega/g3/{ruta.name}",
        "semilla": SEMILLA,
        "tiempo": tiempo,
        "sensibilidad_al_desempate": {"costos_posibles_del_voraz": posibles},
        "oraculo_fuerza_bruta": {
            "costo_cobertura_minima": minimo[0],
            "variantes": minimo[1],
            "ultima_fila_mochila": fila,
        },
        "resultado": resultado,
        "verificaciones": _verificar(
            "Monitor V2",
            [
                ("B leído del archivo", resultado["presupuesto_B"], B),
                ("costo de la cobertura mínima = fuerza bruta", resultado["cobertura_exacta"]["costo_auditoria"], minimo[0]),
                ("el voraz repite su traza eligiendo costo/nuevos mínimo", _traza_es_voraz(payload, resultado["cobertura_voraz"]["traza"]), True),
                ("el voraz cuesta más que la cobertura mínima (LEEME)", cv > minimo[0], True),
                ("el costo del voraz es alcanzable con algún desempate", cv in posibles, True),
                ("última fila de la DP = mochila independiente", resultado["ultima_fila_dp"], fila),
                ("reducción con cobertura exacta = fila[B - C*]", resultado["con_cobertura_exacta"]["reduccion_tiempo"], fila[B - minimo[0]]),
                ("reducción con cobertura voraz = fila[B - Cv]", resultado["con_cobertura_voraz"]["reduccion_tiempo"], fila[B - cv]),
                ("reducción perdida = fila[B - C*] - fila[B - Cv]", resultado["perdida_reduccion_por_voraz"], fila[B - minimo[0]] - fila[B - cv]),
            ],
            fallos,
        ),
    }


def control_monitor_v3(repeticiones, fallos):
    ruta = DATOS_MONITOR / "variante_3.json"
    payload = _leer(ruta)
    entrada = cargar_entrada(str(ruta))
    heuristica, t_h = _tiempo(lambda: resolver_dag_heuristica(entrada), repeticiones)
    exacta, t_e = _tiempo(lambda: resolver_dag_exacta(entrada), repeticiones)
    B = payload["parametros"]["presupuesto_aceleracion_B"]
    costos = {e["id"]: e["costo_aceleracion"] for e in payload["etapas"]}
    optimo = _oraculo_dag(payload)
    base = _duracion_dag(payload, set())
    return {
        "variante": "Datos del monitor · G3 V3: paralelo sin cruce (variante_3.json)",
        "entrada": f"data-segunda-entrega/g3/{ruta.name}",
        "semilla": SEMILLA,
        "tiempo": {"heuristica": t_h, "exacta": t_e},
        "oraculo_fuerza_bruta": {"duracion_optima": optimo[0], "costo": optimo[1], "duracion_base": base},
        "heuristica": heuristica,
        "exacta": exacta,
        "verificaciones": _verificar(
            "Monitor V3",
            [
                ("duración base = ruta más larga independiente", heuristica["duracion_base"], base),
                ("duración del óptimo = fuerza bruta", exacta["duracion_ruta_critica"], optimo[0]),
                ("costo del óptimo = fuerza bruta", exacta["costo_aceleracion"], optimo[1]),
                ("duración del subconjunto exacto, recalculada", _duracion_dag(payload, set(exacta["etapas_aceleradas"])), exacta["duracion_ruta_critica"]),
                ("duración del subconjunto heurístico, recalculada", _duracion_dag(payload, set(heuristica["etapas_aceleradas"])), heuristica["duracion_ruta_critica"]),
                ("la heurística respeta B", sum(costos[i] for i in heuristica["etapas_aceleradas"]) <= B, True),
                ("la heurística no mejora al óptimo", heuristica["duracion_ruta_critica"] >= exacta["duracion_ruta_critica"], True),
            ],
            fallos,
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--salida", default="salidas/segunda_entrega")
    parser.add_argument("--repeticiones", type=int, default=5)
    args = parser.parse_args()
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)

    fallos: list = []
    controles = {
        "control_v1_auditoria_ponderada.json": control_auditoria_ponderada(args.repeticiones, fallos),
        "control_v2_presupuesto_unico.json": control_presupuesto_unico(args.repeticiones, fallos),
        "control_v3_paralelo_sin_cruce.json": control_paralelo_sin_cruce(args.repeticiones, fallos),
    }
    if DATOS_MONITOR.is_dir():
        controles["monitor_v1_auditoria_ponderada.json"] = control_monitor_v1(args.repeticiones, fallos)
        controles["monitor_v2_presupuesto_unico.json"] = control_monitor_v2(args.repeticiones, fallos)
        controles["monitor_v3_paralelo_sin_cruce.json"] = control_monitor_v3(args.repeticiones, fallos)
    else:
        print(f"Aviso: no existe {DATOS_MONITOR}; se omiten los controles con datos del monitor.")
    resumen = []
    for nombre, contenido in controles.items():
        (salida / nombre).write_text(
            json.dumps(contenido, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        cumple = all(v["cumple"] for v in contenido["verificaciones"])
        resumen.append({"archivo": nombre, "variante": contenido["variante"], "cumple": cumple})
        print(f"[{'OK' if cumple else 'FALLA'}] {contenido['variante']} -> {salida / nombre}")
        for verificacion in contenido["verificaciones"]:
            marca = "ok " if verificacion["cumple"] else "ERR"
            print(f"      {marca} {verificacion['control']}: {verificacion['obtenido']}")
    (salida / "resumen_controles.json").write_text(
        json.dumps({"semilla": SEMILLA, "controles": resumen}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    if fallos:
        print("\nCONTROLES NO CUMPLIDOS:", *fallos, sep="\n  - ", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
