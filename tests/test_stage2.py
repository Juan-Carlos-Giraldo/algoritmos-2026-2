import json
import subprocess
import sys
from pathlib import Path

import pytest

from subproyecto3.cargador_validador import cargar_entrada
from subproyecto3.cobertura import (
    LimiteFuerzaBrutaError,
    comparar_cobertura,
    fuerza_bruta_cobertura,
    resolver_cobertura_exacta,
)
from subproyecto3.models import Entrada, Interaccion

ROOT = Path(__file__).resolve().parents[1]
ENTRADA_G3 = ROOT / "entrada_G3_mochila_20_nodos_ejemplo.json"
PYTHON = sys.executable


def _entrada_pequena():
    return Entrada(
        presupuesto=0,
        etapas=[],
        categorias={"R01", "R02", "R03"},
        interacciones=[
            Interaccion(
                "A:parcial",
                frozenset({"R01"}),
                costo_auditoria=1,
                grupo_exclusivo="A",
            ),
            Interaccion(
                "A:completa",
                frozenset({"R01", "R02"}),
                costo_auditoria=5,
                grupo_exclusivo="A",
            ),
            Interaccion("B", frozenset({"R02"}), costo_auditoria=1),
            Interaccion("C", frozenset({"R03"}), costo_auditoria=1),
        ],
    )


def test_exacta_ponderada_respeta_exclusividad_y_coincide_con_fuerza_bruta():
    entrada = _entrada_pequena()

    dp = resolver_cobertura_exacta(entrada, ponderado=True)
    exhaustiva = fuerza_bruta_cobertura(entrada, ponderado=True)

    assert dp["objetivo"] == exhaustiva["objetivo"] == 3
    assert dp["variantes_auditadas"] == exhaustiva["variantes_auditadas"]
    assert len(dp["variantes_auditadas"]) == len(set(dp["variantes_auditadas"]))
    assert "A:completa" not in dp["variantes_auditadas"]
    assert "A:parcial" in dp["variantes_auditadas"]


def test_voraces_cubren_el_universo_y_comparan_con_optimo():
    entrada = _entrada_pequena()

    no_ponderada = comparar_cobertura(entrada)
    ponderada = comparar_cobertura(entrada, ponderado=True)

    assert no_ponderada["voraz"]["riesgos_cubiertos"] == ["R01", "R02", "R03"]
    assert no_ponderada["razon_aproximacion"] == 1
    assert ponderada["voraz"]["costo_auditoria"] == 3
    assert ponderada["razon_aproximacion"] == 1


def test_g3_usa_dp_exacta_y_reporta_cota_sin_prometerla_con_exclusividad():
    entrada = cargar_entrada(str(ENTRADA_G3))

    resultado = comparar_cobertura(entrada)
    seleccionadas = resultado["exacta"]["variantes_auditadas"]

    assert len(entrada.interacciones) == 35
    assert all(
        interaccion.grupo_exclusivo == interaccion.id.split(":")[0]
        for interaccion in entrada.interacciones
    )
    assert resultado["exacta"]["cantidad_variantes"] == 4
    assert resultado["exacta"]["riesgos_cubiertos"] == sorted(entrada.categorias)
    assert resultado["razon_aproximacion"] <= resultado["cota_armonica_h_d"]
    assert resultado["garantia_teorica_h_d_aplicable"] is False
    assert len({candidata.split(":")[0] for candidata in seleccionadas}) == len(
        seleccionadas
    )
    with pytest.raises(LimiteFuerzaBrutaError, match="hasta 20 candidatas"):
        fuerza_bruta_cobertura(entrada)


def test_cli_guarda_comparacion_de_cobertura_en_json(tmp_path):
    carpeta_salida = tmp_path / "salidas"
    proceso = subprocess.run(
        [
            PYTHON,
            "-m",
            "subproyecto3",
            "cobertura",
            str(ENTRADA_G3),
            "--ponderado",
            "--salida",
            str(carpeta_salida),
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    resultado = json.loads(proceso.stdout)
    archivo = (
        carpeta_salida
        / "cobertura_entrada_G3_mochila_20_nodos_ejemplo_ponderada_dp.json"
    )
    guardado = json.loads(archivo.read_text(encoding="utf-8"))
    assert resultado["voraz"]["costo_auditoria"] == 26
    assert guardado["exacta"]["costo_auditoria"] == 24


def test_cli_genera_informe_html_con_cobertura_ponderada_y_dp(tmp_path):
    proceso = subprocess.run(
        [
            PYTHON,
            "-m",
            "subproyecto3",
            "generar-informe",
            str(ENTRADA_G3),
            "--salida",
            str(tmp_path),
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    informe = (tmp_path / "informe.html").read_text(encoding="utf-8")
    resultado = json.loads(
        (tmp_path / "resultado_entrada_G3_mochila_20_nodos_ejemplo.json").read_text(
            encoding="utf-8"
        )
    )
    assert "informe.html" in proceso.stdout
    assert "Cobertura de riesgos: ponderación y programación dinámica" in informe
    assert "camino de la solución ponderada por DP" in informe
    assert "E01:parcial" in informe
    assert len(resultado["cobertura_auditoria"]["ponderada"]["exacta"]["riesgos_cubiertos"]) == 12
