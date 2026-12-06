import json
import subprocess
import sys
from itertools import product
from pathlib import Path

import pytest

from subproyecto3.conjunto import (
    SinSolucionConjuntaError,
    comparar_conjunto,
    mejorar_conjunto_local,
    resolver_conjunto_exacta,
    resolver_conjunto_heuristica,
    resolver_conjunto_recocido,
)
from subproyecto3.dag import (
    LimiteDagExactoError,
    comparar_dag,
    duracion_ruta_critica,
    resolver_dag_exacta,
    resolver_dag_heuristica,
)
from subproyecto3.models import Entrada, Etapa, Interaccion

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


def _entrada_conjunta(presupuesto=4):
    return Entrada(
        presupuesto=4,
        etapas=[
            Etapa("A", 5, 2, 3),
            Etapa("B", 6, 2, 2),
        ],
        precedencias=[("A", "B")],
        categorias={"R1", "R2"},
        interacciones=[
            Interaccion("A:parcial", frozenset({"R1"}), 1, "A"),
            Interaccion("A:completa", frozenset({"R1", "R2"}), 4, "A"),
            Interaccion("B:parcial", frozenset({"R2"}), 1, "B"),
            Interaccion("B:completa", frozenset({"R1", "R2"}), 4, "B"),
        ],
        presupuesto_conjunto=presupuesto,
        formato="G3",
    )


def _entrada_dag():
    return Entrada(
        presupuesto=6,
        etapas=[
            Etapa("A", 5, 2, 1),
            Etapa("B", 6, 3, 1),
            Etapa("C", 6, 3, 1),
        ],
        precedencias=[("A", "B"), ("B", "C")],
    )


def test_conjunto_exacto_combina_cobertura_y_aceleracion_bajo_un_presupuesto():
    entrada = _entrada_conjunta()
    resultado = resolver_conjunto_exacta(entrada)
    mejor_reduccion = -1
    candidatas_por_etapa = {
        "A": [None, entrada.interacciones[0], entrada.interacciones[1]],
        "B": [None, entrada.interacciones[2], entrada.interacciones[3]],
    }
    for auditorias in product(
        candidatas_por_etapa["A"],
        candidatas_por_etapa["B"],
    ):
        riesgos = set().union(
            *(auditoria.categorias for auditoria in auditorias if auditoria)
        )
        costo_auditoria = sum(
            auditoria.costo_auditoria or 0
            for auditoria in auditorias
            if auditoria
        )
        for aceleraciones in product((False, True), repeat=2):
            costo_aceleracion = sum(
                etapa.costo_aceleracion
                for etapa, elegida in zip(entrada.etapas, aceleraciones)
                if elegida
            )
            reduccion = sum(
                etapa.reduccion
                for etapa, elegida in zip(entrada.etapas, aceleraciones)
                if elegida
            )
            if (
                riesgos == entrada.categorias
                and costo_auditoria + costo_aceleracion <= entrada.presupuesto_conjunto
            ):
                mejor_reduccion = max(mejor_reduccion, reduccion)

    assert resultado["factible"]
    assert resultado["reduccion_total"] == mejor_reduccion
    assert resultado["costo_total"] == 4
    assert resultado["costo_auditoria"] == 2
    assert resultado["costo_aceleracion"] == 2
    assert resultado["variantes_auditadas"] == ["A:parcial", "B:parcial"]
    assert resultado["etapas_aceleradas"] == ["B"]
    assert resultado["reduccion_total"] == 4


def test_conjunto_informa_si_no_hay_cobertura_factible():
    with pytest.raises(SinSolucionConjuntaError, match="No existe"):
        resolver_conjunto_exacta(_entrada_conjunta(presupuesto=1))


def test_heuristica_mejora_y_recocido_son_factibles_y_reproducibles():
    entrada = _entrada_conjunta()
    inicial = resolver_conjunto_heuristica(entrada)
    local = mejorar_conjunto_local(entrada, iteraciones=10)
    recocido_a = resolver_conjunto_recocido(entrada, semilla=9, iteraciones=25)
    recocido_b = resolver_conjunto_recocido(entrada, semilla=9, iteraciones=25)

    assert local["factible"]
    assert local["reduccion_total"] >= inicial["reduccion_total"]
    assert recocido_a["factible"]
    assert recocido_a["reduccion_total"] >= inicial["reduccion_total"]
    assert recocido_a["variantes_auditadas"] == recocido_b["variantes_auditadas"]
    assert recocido_a["etapas_aceleradas"] == recocido_b["etapas_aceleradas"]
    assert recocido_a["reduccion_total"] == recocido_b["reduccion_total"]


def test_comparacion_conjunta_incluye_metricas_de_calidad_y_tiempo():
    resultado = comparar_conjunto(_entrada_conjunta(), iteraciones=10)

    assert {fila["metodo"] for fila in resultado["tabla_comparativa"]} == {
        "exacto",
        "heuristico",
        "mejora_local",
        "recocido_simulado",
    }
    assert all(fila["tiempo_segundos"] >= 0 for fila in resultado["tabla_comparativa"])
    assert all(
        fila["perdida_reduccion_vs_exacto"] >= 0
        for fila in resultado["tabla_comparativa"]
    )


def test_ruta_critica_y_heuristica_dag():
    entrada = _entrada_dag()
    ruta = duracion_ruta_critica(entrada)
    exacta = resolver_dag_exacta(entrada)
    heuristica = resolver_dag_heuristica(entrada)

    assert ruta == {
        "duracion_ruta_critica": 17,
        "ruta_critica": ["A", "B", "C"],
    }
    assert exacta["duracion_ruta_critica"] == 7
    assert exacta["etapas_aceleradas"] == ["B", "C"]
    assert heuristica["duracion_ruta_critica"] == 8
    assert heuristica["factible"]


def test_dag_comparacion_aplica_limite_de_enumeracion():
    # Una cadena se resuelve con la mochila (sin límite); el límite aplica a DAG generales.
    entrada = _entrada_dag()
    entrada.precedencias.append(("A", "C"))
    with pytest.raises(LimiteDagExactoError, match="hasta 2 etapas"):
        resolver_dag_exacta(entrada, max_etapas=2)
    resultado = comparar_dag(_entrada_dag())
    assert len(resultado["tabla_comparativa"]) == 2


def test_cli_exporta_resultados_de_conjunto_y_dag(tmp_path):
    entrada_conjunta = tmp_path / "conjunto.json"
    entrada_conjunta.write_text(
        json.dumps(
            {
                "parametros": {
                    "presupuesto_aceleracion_B": 4,
                    "presupuesto_conjunto_aceleracion_y_auditoria": 4,
                    "numero_etapas": 2,
                    "numero_categorias_riesgo": 2,
                },
                "categorias_riesgo": [
                    {"id": "R1", "categoria": "Riesgo 1", "importancia": 1},
                    {"id": "R2", "categoria": "Riesgo 2", "importancia": 1},
                ],
                "etapas": [
                    {
                        "id": "A",
                        "duracion_normal": 5,
                        "costo_aceleracion": 2,
                        "reduccion_tiempo_si_acelera": 2,
                        "riesgos_cubiertos_auditoria_completa": ["R1"],
                        "variaciones_auditoria": [
                            {
                                "id": "completa",
                                "costo": 1,
                                "riesgos_cubiertos": ["R1"],
                            }
                        ],
                    },
                    {
                        "id": "B",
                        "duracion_normal": 6,
                        "costo_aceleracion": 2,
                        "reduccion_tiempo_si_acelera": 2,
                        "riesgos_cubiertos_auditoria_completa": ["R2"],
                        "variaciones_auditoria": [
                            {
                                "id": "completa",
                                "costo": 1,
                                "riesgos_cubiertos": ["R2"],
                            }
                        ],
                    },
                ],
                "flujo": [{"origen": "A", "destino": "B"}],
            }
        ),
        encoding="utf-8",
    )
    salida = tmp_path / "salidas"

    conjunto = subprocess.run(
        [
            PYTHON,
            "-m",
            "subproyecto3",
            "conjunto",
            str(entrada_conjunta),
            "--metodo",
            "exacto",
            "--salida",
            str(salida),
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(conjunto.stdout)["factible"]
    assert (salida / "conjunto_conjunto_exacto.json").exists()

    dag = subprocess.run(
        [
            PYTHON,
            "-m",
            "subproyecto3",
            "dag",
            str(entrada_conjunta),
            "--metodo",
            "exacto",
            "--max-etapas",
            "2",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(dag.stdout)["factible"]
