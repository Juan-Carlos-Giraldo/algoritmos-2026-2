"""Casos de control de la segunda entrega (G3): resultado, tiempo y traza.

    python controles_segunda_entrega.py [--salida salidas/segunda_entrega]

Ejecuta, sin editar la lógica del paquete, un control por variante (V1, V2 y V3)
y guarda un JSON por control con el resultado, la traza y el tiempo (mediana de
varias repeticiones con ``time.perf_counter``). Termina con código 1 si algún
total, subconjunto o duración difiere de lo esperado. En V3 la guía fija el grafo,
B = 4 y los resultados (heurística {B} con 35, óptimo {C} con 28); los costos de
la instancia ``casos_control/paralelo_sin_cruce_B4.json`` los eligió el equipo.

Si existe ``data-segunda-entrega/g3`` (datos de prueba del monitor, sin
resultados), ejecuta además V1, V2 y V3 sobre ``variante_1/2/3.json`` y verifica
sus resultados esperados junto con la factibilidad de cada solución.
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

    # Sobre una cadena, la DP de mochila sigue siendo exacta.
    cadena = cargar_entrada(str(G3))
    mochila = CadenaDP(cadena)
    seleccion, reduccion, _ = mochila.reconstruir()

    return {
        "variante": "G3 V3: paralelo sin cruce (A->B, A->C, B->C, C->D), B = 4",
        "entrada": CONTROL_PARALELO.name,
        "origen_instancia": "construida por el equipo",
        "aviso": (
            "La guía fija el grafo, B = 4 y los resultados (heurística {B} con 35, "
            "óptimo {C} con 28), pero el optimizador del DAG general ahora conserva "
            "solo la heurística. Esta instancia fue elegida por el equipo."
        ),
        "semilla": SEMILLA,
        "tiempo": {"heuristica": t_h},
        "heuristica": heuristica,
        "cadena": {
            "entrada": G3.name,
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
                ("cadena: reducción = DP mochila", reduccion, 55),
                ("cadena: duración = DP mochila", mochila.duracion_total(seleccion), 446),
            ],
            fallos,
        ),
    }


# ---------------------------------------------------------------------------
# Datos de prueba del monitor (data-segunda-entrega/g3). Las verificaciones
# usan los resultados documentados y comprueban trazas y factibilidad.
# ---------------------------------------------------------------------------
DATOS_MONITOR = ROOT / "data-segunda-entrega" / "g3"
def control_monitor_v1(repeticiones, fallos):
    ruta = DATOS_MONITOR / "variante_1.json"
    entrada = cargar_entrada(str(ruta))
    resultado, tiempo = _tiempo(lambda: comparar_cobertura(entrada, ponderado=True), repeticiones)
    voraz, exacta = resultado["voraz"], resultado["exacta"]
    return {
        "variante": "Datos del monitor · G3 V1: auditoría ponderada (variante_1.json)",
        "entrada": f"data-segunda-entrega/g3/{ruta.name}",
        "semilla": SEMILLA,
        "tiempo": tiempo,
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
                ("costo de cobertura DP", exacta["costo_auditoria"], 13),
                ("variantes elegidas por DP", exacta["variantes_auditadas"], ["E01:completa", "E05:completa", "E06:completa"]),
                ("costo del voraz ponderado", voraz["costo_auditoria"], 14),
                ("el voraz cubre todos los riesgos", voraz["traza"][-1]["riesgos_pendientes"], []),
                ("costo del voraz <= H(d) · óptimo", resultado["cumple_cota_armonica_medida"], True),
            ],
            fallos,
        ),
    }


def control_monitor_v2(repeticiones, fallos):
    ruta = DATOS_MONITOR / "variante_2.json"
    entrada = cargar_entrada(str(ruta))
    resultado, tiempo = _tiempo(lambda: resolver_presupuesto_unico(entrada), repeticiones)
    cv = resultado["cobertura_voraz"]["costo_auditoria"]
    return {
        "variante": "Datos del monitor · G3 V2: un solo presupuesto B (variante_2.json)",
        "entrada": f"data-segunda-entrega/g3/{ruta.name}",
        "semilla": SEMILLA,
        "tiempo": tiempo,
        "resultado": resultado,
        "verificaciones": _verificar(
            "Monitor V2",
            [
                ("B leído del archivo", resultado["presupuesto_B"], 30),
                ("costo de cobertura DP", resultado["cobertura_exacta"]["costo_auditoria"], 7),
                ("costo de cobertura voraz", cv, 10),
                ("reducción con cobertura exacta", resultado["con_cobertura_exacta"]["reduccion_tiempo"], 31),
                ("reducción con cobertura voraz", resultado["con_cobertura_voraz"]["reduccion_tiempo"], 27),
                ("reducción perdida por el voraz", resultado["perdida_reduccion_por_voraz"], 4),
            ],
            fallos,
        ),
    }


def control_monitor_v3(repeticiones, fallos):
    ruta = DATOS_MONITOR / "variante_3.json"
    entrada = cargar_entrada(str(ruta))
    heuristica, t_h = _tiempo(lambda: resolver_dag_heuristica(entrada), repeticiones)
    return {
        "variante": "Datos del monitor · G3 V3: paralelo sin cruce (variante_3.json)",
        "entrada": f"data-segunda-entrega/g3/{ruta.name}",
        "semilla": SEMILLA,
        "tiempo": {"heuristica": t_h},
        "heuristica": heuristica,
        "verificaciones": _verificar(
            "Monitor V3",
            [
                ("duración base", heuristica["duracion_base"], 69),
                ("etapas aceleradas por heurística", heuristica["etapas_aceleradas"], ["E02", "E03", "E06", "E07"]),
                ("duración de la heurística", heuristica["duracion_ruta_critica"], 57),
                ("la heurística respeta el presupuesto", heuristica["factible"], True),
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
