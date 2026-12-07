import json
from pathlib import Path

import pytest

from subproyecto3.cadena_dp import CadenaDP
from subproyecto3.cargador_validador import EntradaInvalidaError, cargar_entrada
from subproyecto3.demo import generar_ejemplos

ROOT = Path(__file__).resolve().parents[1]
ENTRADA_G3 = ROOT / "entrada_G3_mochila_20_nodos_ejemplo.json"


def test_carga_entrada_g3_conserva_presupuestos_riesgos_y_variantes():
    entrada = cargar_entrada(str(ENTRADA_G3))
    assert entrada.formato == "G3"
    assert entrada.presupuesto == 72
    assert entrada.presupuesto_conjunto == 100
    assert len(entrada.etapas) == 20
    assert len(entrada.precedencias) == 19
    assert len(entrada.categorias_riesgo) == 12
    assert len(entrada.interacciones) == 35
    assert entrada.categorias == {f"R{i:02}" for i in range(1, 13)}


def test_g3_deriva_reduccion_directa_y_resuelve_dp():
    entrada = cargar_entrada(str(ENTRADA_G3))
    assert entrada.etapas[0].reduccion == 5
    assert entrada.etapas[0].duracion_acelerada == 13

    solver = CadenaDP(entrada)
    tabla = solver.tabla_dp()
    aceleradas, reduccion, fila_final = solver.reconstruir(tabla)
    costo = sum(
        etapa.costo_aceleracion
        for etapa in entrada.etapas
        if etapa.id in aceleradas
    )
    assert reduccion == 55
    assert costo <= entrada.presupuesto
    assert solver.duracion_total(aceleradas) == 446
    assert fila_final[-1] == reduccion
    assert len(tabla) == 21


def test_dp_resuelve_instancia_pequena_y_reconstruye_seleccion(tmp_path):
    payload = {
        "presupuesto": 5,
        "etapas": [
            {"id": "A", "tiempo_ejecucion": 5, "costo_aceleracion": 2, "duracion_acelerada": 1},
            {"id": "B", "tiempo_ejecucion": 3, "costo_aceleracion": 3, "duracion_acelerada": 2},
            {"id": "C", "tiempo_ejecucion": 4, "costo_aceleracion": 1, "duracion_acelerada": 2},
        ],
    }
    ruta = tmp_path / "legado.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")
    entrada = cargar_entrada(str(ruta))

    assert entrada.formato == "legado"
    solver = CadenaDP(entrada)
    tabla = solver.tabla_dp()
    seleccionadas, reduccion, _ = solver.reconstruir(tabla)

    assert reduccion == 6
    assert set(seleccionadas) == {"A", "C"}
    assert sum(
        etapa.costo_aceleracion
        for etapa in entrada.etapas
        if etapa.id in seleccionadas
    ) <= entrada.presupuesto


def test_rechaza_reduccion_mayor_que_duracion_en_g3(tmp_path):
    payload = json.loads(ENTRADA_G3.read_text(encoding="utf-8"))
    payload["etapas"][0]["reduccion_tiempo_si_acelera"] = (
        payload["etapas"][0]["duracion_normal"] + 1
    )
    ruta = tmp_path / "reduccion_invalida.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(EntradaInvalidaError, match="reduccion_tiempo_si_acelera"):
        cargar_entrada(str(ruta))


def test_rechaza_flujo_que_no_corresponde_a_la_cadena(tmp_path):
    payload = json.loads(ENTRADA_G3.read_text(encoding="utf-8"))
    payload["flujo"][0]["destino"] = "E20"
    ruta = tmp_path / "flujo_invalido.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")

    entrada = cargar_entrada(str(ruta))
    with pytest.raises(EntradaInvalidaError, match="flujo"):
        CadenaDP(entrada)


def test_rechaza_ciclo_en_flujo_g3(tmp_path):
    payload = json.loads(ENTRADA_G3.read_text(encoding="utf-8"))
    payload["flujo"].append({"origen": "E20", "destino": "E01"})
    ruta = tmp_path / "flujo_con_ciclo.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(EntradaInvalidaError, match="ciclo"):
        cargar_entrada(str(ruta))


def test_rechaza_riesgo_no_declarado_en_variante(tmp_path):
    payload = json.loads(ENTRADA_G3.read_text(encoding="utf-8"))
    payload["etapas"][0]["variaciones_auditoria"][0]["riesgos_cubiertos"] = ["R99"]
    ruta = tmp_path / "riesgo_invalido.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(EntradaInvalidaError, match="riesgos no declarados"):
        cargar_entrada(str(ruta))


def test_rechaza_cantidad_de_etapas_inconsistente(tmp_path):
    payload = json.loads(ENTRADA_G3.read_text(encoding="utf-8"))
    payload["parametros"]["numero_etapas"] -= 1
    ruta = tmp_path / "cantidad_invalida.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(EntradaInvalidaError, match="numero_etapas"):
        cargar_entrada(str(ruta))


@pytest.mark.parametrize("presupuesto", [-1, True, 2.5])
def test_rechaza_presupuesto_g3_negativo_o_no_entero(tmp_path, presupuesto):
    payload = json.loads(ENTRADA_G3.read_text(encoding="utf-8"))
    payload["parametros"]["presupuesto_aceleracion_B"] = presupuesto
    ruta = tmp_path / "presupuesto_invalido.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(EntradaInvalidaError, match="presupuesto_aceleracion_B"):
        cargar_entrada(str(ruta))


def test_rechaza_ids_de_riesgo_duplicados(tmp_path):
    payload = json.loads(ENTRADA_G3.read_text(encoding="utf-8"))
    payload["categorias_riesgo"][1]["id"] = payload["categorias_riesgo"][0]["id"]
    ruta = tmp_path / "riesgos_duplicados.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(EntradaInvalidaError, match="duplicado"):
        cargar_entrada(str(ruta))


def test_rechaza_cobertura_completa_inconsistente(tmp_path):
    payload = json.loads(ENTRADA_G3.read_text(encoding="utf-8"))
    payload["etapas"][0]["variaciones_auditoria"][-1]["riesgos_cubiertos"].remove("R01")
    ruta = tmp_path / "cobertura_inconsistente.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(EntradaInvalidaError, match="debe coincidir"):
        cargar_entrada(str(ruta))


def test_rechaza_riesgos_sin_cobertura_completa(tmp_path):
    payload = json.loads(ENTRADA_G3.read_text(encoding="utf-8"))
    for etapa in payload["etapas"]:
        etapa["riesgos_cubiertos_auditoria_completa"] = [
            riesgo
            for riesgo in etapa["riesgos_cubiertos_auditoria_completa"]
            if riesgo != "R12"
        ]
        for variante in etapa["variaciones_auditoria"]:
            variante["riesgos_cubiertos"] = [
                riesgo
                for riesgo in variante["riesgos_cubiertos"]
                if riesgo != "R12"
            ]
    ruta = tmp_path / "riesgo_sin_cobertura.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(EntradaInvalidaError, match="riesgos sin cobertura"):
        cargar_entrada(str(ruta))


def test_generador_usa_esquema_g3_y_genera_informe(tmp_path):
    archivos = generar_ejemplos(tmp_path)
    assert len(archivos) == 7
    assert {path.name for path in tmp_path.iterdir()} == {
        "ejemplo_03_etapas.json",
        "ejemplo_10_etapas.json",
        "ejemplo_25_etapas.json",
        "resultado_03_etapas.json",
        "resultado_10_etapas.json",
        "resultado_25_etapas.json",
        "informe.html",
    }

    ejemplo = json.loads((tmp_path / "ejemplo_25_etapas.json").read_text(encoding="utf-8"))
    resultado = json.loads((tmp_path / "resultado_25_etapas.json").read_text(encoding="utf-8"))
    assert set(ejemplo) == {"parametros", "flujo", "categorias_riesgo", "etapas"}
    assert resultado["formato_entrada"] == "G3"
    assert resultado["numero_etapas"] == 25
    assert resultado["presupuesto_aceleracion"] == ejemplo["parametros"][
        "presupuesto_aceleracion_B"
    ]
    assert resultado["presupuesto_conjunto"] == ejemplo["parametros"][
        "presupuesto_conjunto_aceleracion_y_auditoria"
    ]
    assert len(resultado["tabla_dp"]) == 26
    assert len(resultado["recorrido_dp"]) == 26
    assert {
        paso["etapa"]
        for paso in resultado["recorrido_dp"]
        if paso["decision"] == "acelerar"
    } == set(resultado["etapas_aceleradas"])

    informe = (tmp_path / "informe.html").read_text(encoding="utf-8")
    assert "25 etapas" in informe
    assert "Presupuesto conjunto" in informe
    assert "path-accelerate" in informe
    assert "Cobertura de riesgos: ponderación y programación dinámica" in informe
    assert "DP exacta por máscaras" in informe
    assert "path-audit" in informe
    assert "H(d)" in informe
