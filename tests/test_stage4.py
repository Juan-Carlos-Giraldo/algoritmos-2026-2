"""Segunda entrega (G3): auditoría ponderada con traza, presupuesto único y DAG."""

import json
import random
import subprocess
import sys
from itertools import combinations, product
from pathlib import Path

import pytest

from subproyecto3.cadena_dp import CadenaDP
from subproyecto3.cargador_validador import cargar_entrada
from subproyecto3.cobertura import (
    resolver_cobertura_exacta,
    voraz_cobertura,
    voraz_cobertura_referencia,
)
from subproyecto3.dag import (
    duracion_ruta_critica,
    es_cadena,
    resolver_dag_exacta,
    resolver_dag_heuristica,
)
from subproyecto3.models import Entrada, Etapa, Interaccion
from subproyecto3.presupuesto_unico import (
    PresupuestoUnicoInvalidoError,
    resolver_presupuesto_unico,
)

ROOT = Path(__file__).resolve().parents[1]
G3 = ROOT / "entrada_G3_mochila_20_nodos_ejemplo.json"
CONTROL = ROOT / "casos_control" / "paralelo_sin_cruce_B4.json"


# ---------------------------------------------------------------- utilidades
def _rutas_maximas(entrada):
    """Oráculo independiente: enumera todas las rutas fuente -> cualquier nodo."""
    ids = [e.id for e in entrada.etapas]
    suc = {i: [] for i in ids}
    ent = {i: 0 for i in ids}
    for o, d in entrada.precedencias:
        suc[o].append(d)
        ent[d] += 1
    rutas = []

    def seguir(ruta):
        rutas.append(tuple(ruta))
        for d in suc[ruta[-1]]:
            seguir(ruta + [d])

    for i in ids:
        if ent[i] == 0:
            seguir([i])
    return rutas


def _duracion_oraculo(entrada, aceleradas):
    dur = {
        e.id: e.duracion_acelerada if e.id in aceleradas else e.tiempo_ejecucion
        for e in entrada.etapas
    }
    mejor = max(
        ((sum(dur[x] for x in r), r) for r in _rutas_maximas(entrada)),
        key=lambda par: par[0],
    )[0]
    candidatas = [
        r for r in _rutas_maximas(entrada) if sum(dur[x] for x in r) == mejor
    ]
    return mejor, min(candidatas)


def _dag_aleatorio(rng, n, p=0.4, cero=False):
    etapas = []
    for i in range(n):
        t = rng.randint(1, 12)
        d = rng.randint(0, t)
        if cero and rng.random() < 0.2:
            t, d = rng.randint(0, 3), 0
            etapas.append(Etapa(f"N{i}", t, rng.randint(0, 5), max(0, t - d)))
        else:
            etapas.append(Etapa(f"N{i}", t, rng.randint(1, 6), t - d))
    aristas = [
        (etapas[i].id, etapas[j].id)
        for i in range(n)
        for j in range(i + 1, n)
        if rng.random() < p
    ]
    return Entrada(presupuesto=rng.randint(0, 14), etapas=etapas, precedencias=aristas)


def _g3_aleatorio(rng, n, r):
    riesgos = [f"R{i}" for i in range(r)]
    etapas, interacciones = [], []
    for i in range(n):
        t = rng.randint(5, 20)
        etapas.append(Etapa(f"E{i}", t, rng.randint(1, 6), t - rng.randint(0, t)))
        variantes = []
        for k in range(rng.randint(1, 2)):
            c = frozenset(x for x in riesgos if rng.random() < 0.4)
            if c:
                variantes.append((f"v{k}", c, rng.randint(1, 6)))
        union = frozenset().union(*(v[1] for v in variantes)) if variantes else frozenset()
        if union:
            variantes.append(("completa", union, rng.randint(1, 8)))
        for vid, c, costo in variantes:
            interacciones.append(Interaccion(f"E{i}:{vid}", c, costo, f"E{i}"))
    cubiertos = set().union(*(i.categorias for i in interacciones)) if interacciones else set()
    presupuesto = rng.randint(8, 40)
    return Entrada(
        presupuesto=presupuesto,
        etapas=etapas,
        precedencias=[(etapas[i].id, etapas[i + 1].id) for i in range(n - 1)],
        categorias=set(riesgos) & cubiertos or set(riesgos),
        interacciones=interacciones,
        presupuesto_conjunto=presupuesto,
        formato="G3",
    )


# ------------------------------------------------- V1: auditoría ponderada
def test_voraz_ponderado_g3_guarda_traza_de_cada_eleccion():
    entrada = cargar_entrada(str(G3))
    resultado = voraz_cobertura(entrada, ponderado=True)
    traza = resultado["traza"]
    assert resultado["costo_auditoria"] == 26
    assert [paso["paso"] for paso in traza] == list(range(1, len(traza) + 1))
    assert [paso["elegida"] for paso in traza] == [
        "E01:completa", "E16:completa", "E06:completa", "E03:parcial",
    ]
    assert sorted(p["elegida"] for p in traza) == resultado["variantes_auditadas"]
    assert traza[-1]["riesgos_pendientes"] == []
    assert traza[-1]["costo_acumulado"] == 26
    for paso in traza:
        assert paso["riesgos_nuevos"]
        esperado = paso["costo"] / len(paso["riesgos_nuevos"])
        assert paso["razon_costo_por_riesgo_nuevo"] == pytest.approx(esperado)


def test_voraz_ponderado_elige_menor_razon_costo_por_riesgo_nuevo():
    entrada = Entrada(
        presupuesto=0,
        etapas=[],
        categorias={"R1", "R2", "R3"},
        interacciones=[
            Interaccion("A", frozenset({"R1", "R2", "R3"}), 9),
            Interaccion("B", frozenset({"R1", "R2"}), 4),
            Interaccion("C", frozenset({"R3"}), 1),
        ],
        formato="set_cover_sin_exclusividad",
    )
    resultado = voraz_cobertura(entrada, ponderado=True)
    assert [p["elegida"] for p in resultado["traza"]] == ["C", "B"]
    assert resultado["costo_auditoria"] == 5


@pytest.mark.parametrize("semilla", range(40))
def test_cota_h_d_ponderada_en_set_cover_estandar(semilla):
    """Chvátal (1979): voraz ponderado <= H(d) * óptimo, sin exclusividad."""
    rng = random.Random(semilla)
    r = rng.randint(3, 9)
    riesgos = [f"R{i}" for i in range(r)]
    cands = []
    for i in range(rng.randint(r, 2 * r)):
        c = frozenset(x for x in riesgos if rng.random() < 0.35) or frozenset({rng.choice(riesgos)})
        cands.append(Interaccion(f"C{i:03}", c, rng.randint(1, 20)))
    for x in riesgos:
        if not any(x in c.categorias for c in cands):
            cands.append(Interaccion(f"X{x}", frozenset({x}), rng.randint(1, 20)))
    entrada = Entrada(
        presupuesto=0, etapas=[], categorias=set(riesgos),
        interacciones=cands, formato="set_cover_sin_exclusividad",
    )
    optimo = resolver_cobertura_exacta(entrada, ponderado=True)["objetivo"]
    voraz = voraz_cobertura(entrada, ponderado=True)["objetivo"]
    d = max(len(c.categorias) for c in cands)
    h_d = sum(1 / k for k in range(1, d + 1))
    assert optimo <= voraz <= h_d * optimo + 1e-9


# ------------------------------------------------- referencia O(n r^2)
@pytest.mark.parametrize("semilla", range(25))
def test_voraz_referencia_coincide_con_voraz_por_mascaras(semilla):
    rng = random.Random(semilla)
    r = rng.randint(3, 14)
    riesgos = [f"R{i:02}" for i in range(r)]
    conjuntos = [
        [x for x in riesgos if rng.random() < 0.3] or [rng.choice(riesgos)]
        for _ in range(rng.randint(r, 3 * r))
    ]
    for x in riesgos:
        if not any(x in c for c in conjuntos):
            conjuntos.append([x])
    entrada = Entrada(
        presupuesto=0, etapas=[], categorias=set(riesgos),
        interacciones=[Interaccion(f"C{i:04}", frozenset(c)) for i, c in enumerate(conjuntos)],
        formato="set_cover_sin_exclusividad",
    )
    referencia = [f"C{i:04}" for i in voraz_cobertura_referencia(riesgos, conjuntos)]
    assert sorted(referencia) == voraz_cobertura(entrada)["variantes_auditadas"]


def test_familia_adversaria_del_voraz_crece_con_r():
    """Peor caso clásico: óptimo = 2 filas, el voraz usa k columnas (razón k/2)."""
    for k in range(2, 8):
        n_fila = 2 ** k - 1
        fila = [[f"a{i}" for i in range(n_fila)], [f"b{i}" for i in range(n_fila)]]
        columnas, inicio = [], 0
        for j in range(1, k + 1):
            tam = 2 ** (j - 1)
            columnas.append(
                fila[0][inicio:inicio + tam] + fila[1][inicio:inicio + tam]
            )
            inicio += tam
        conjuntos = fila + columnas[::-1]
        universo = fila[0] + fila[1]
        assert len(voraz_cobertura_referencia(universo, conjuntos)) == k


# ------------------------------------------------- V2: presupuesto único
def test_presupuesto_unico_g3_reproduce_la_perdida_de_la_etapa_3():
    resultado = resolver_presupuesto_unico(cargar_entrada(str(G3)))
    assert resultado["presupuesto_B"] == 100
    assert resultado["cobertura_exacta"]["costo_auditoria"] == 24
    assert resultado["cobertura_voraz"]["costo_auditoria"] == 26
    assert resultado["con_cobertura_exacta"]["reduccion_tiempo"] == 58
    assert resultado["con_cobertura_exacta"]["duracion_total"] == 443
    assert resultado["con_cobertura_voraz"]["reduccion_tiempo"] == 56
    assert resultado["perdida_reduccion_por_voraz"] == 2
    fila = resultado["ultima_fila_dp"]
    assert len(fila) == 101 and fila == sorted(fila)
    assert fila[76] == 58 and fila[74] == 56


def _oraculo_unico(entrada, total):
    etapas = entrada.etapas
    por_etapa = {}
    for i in entrada.interacciones:
        por_etapa.setdefault(i.grupo_exclusivo, []).append(i)
    mejor = None
    for eleccion in product(*([None] + por_etapa.get(e.id, []) for e in etapas)):
        cubierto = set()
        costo = 0
        for c in eleccion:
            if c:
                cubierto |= c.categorias
                costo += c.costo_auditoria
        if cubierto >= entrada.categorias and (mejor is None or costo < mejor):
            mejor = costo

    def mochila(b):
        valor = 0
        for k in range(len(etapas) + 1):
            for sub in combinations(etapas, k):
                if sum(e.costo_aceleracion for e in sub) <= b:
                    valor = max(valor, sum(e.reduccion for e in sub))
        return valor

    return mejor, mochila


@pytest.mark.parametrize("semilla", range(30))
def test_presupuesto_unico_coincide_con_fuerza_bruta(semilla):
    rng = random.Random(1000 + semilla)
    entrada = _g3_aleatorio(rng, rng.randint(2, 5), rng.randint(2, 4))
    minimo, mochila = _oraculo_unico(entrada, entrada.presupuesto_conjunto)
    if minimo is None or minimo > entrada.presupuesto_conjunto:
        with pytest.raises(Exception):
            resolver_presupuesto_unico(entrada)
        return
    resultado = resolver_presupuesto_unico(entrada)
    total = entrada.presupuesto_conjunto
    assert resultado["cobertura_exacta"]["costo_auditoria"] == minimo
    assert resultado["con_cobertura_exacta"]["reduccion_tiempo"] == mochila(total - minimo)
    if resultado["voraz_factible"]:
        cv = resultado["cobertura_voraz"]["costo_auditoria"]
        assert resultado["con_cobertura_voraz"]["reduccion_tiempo"] == mochila(total - cv)
        assert resultado["perdida_reduccion_por_voraz"] >= 0
    # La selección reconstruida respeta el presupuesto restante y suma la reducción.
    sel = set(resultado["con_cobertura_exacta"]["etapas_aceleradas"])
    assert sum(e.costo_aceleracion for e in entrada.etapas if e.id in sel) <= total - minimo
    assert sum(e.reduccion for e in entrada.etapas if e.id in sel) == resultado[
        "con_cobertura_exacta"]["reduccion_tiempo"]


def test_presupuesto_unico_rechaza_presupuesto_menor_que_la_cobertura():
    with pytest.raises(PresupuestoUnicoInvalidoError, match="excede"):
        resolver_presupuesto_unico(cargar_entrada(str(G3)), presupuesto=10)


# ------------------------------------------------- V3: paralelo sin cruce
def test_control_paralelo_sin_cruce_heuristica_vs_optimo():
    entrada = cargar_entrada(str(CONTROL))
    assert entrada.presupuesto == 4
    heuristica = resolver_dag_heuristica(entrada)
    exacta = resolver_dag_exacta(entrada)
    assert heuristica["etapas_aceleradas"] == ["B"]
    assert heuristica["duracion_ruta_critica"] == 35
    assert exacta["etapas_aceleradas"] == ["C"]
    assert exacta["duracion_ruta_critica"] == 28


@pytest.mark.parametrize("semilla", range(60))
def test_ruta_critica_coincide_con_enumeracion_de_rutas(semilla):
    rng = random.Random(semilla)
    entrada = _dag_aleatorio(rng, rng.randint(1, 9), cero=semilla % 3 == 0)
    ids = [e.id for e in entrada.etapas]
    acel = {i for i in ids if rng.random() < 0.5}
    obtenido = duracion_ruta_critica(entrada, sorted(acel))
    duracion, ruta = _duracion_oraculo(entrada, acel)
    assert obtenido["duracion_ruta_critica"] == duracion
    assert tuple(obtenido["ruta_critica"]) == ruta


@pytest.mark.parametrize("semilla", range(40))
def test_dag_exacto_coincide_con_enumeracion_independiente(semilla):
    rng = random.Random(500 + semilla)
    entrada = _dag_aleatorio(rng, rng.randint(2, 8))
    if es_cadena(entrada):
        return
    esperado = min(
        _duracion_oraculo(entrada, set(sub))[0]
        for k in range(len(entrada.etapas) + 1)
        for sub in combinations([e.id for e in entrada.etapas], k)
        if sum(e.costo_aceleracion for e in entrada.etapas if e.id in sub) <= entrada.presupuesto
    )
    exacta = resolver_dag_exacta(entrada)
    heuristica = resolver_dag_heuristica(entrada)
    assert exacta["duracion_ruta_critica"] == esperado
    assert heuristica["costo_aceleracion"] <= entrada.presupuesto
    assert heuristica["duracion_ruta_critica"] >= esperado


@pytest.mark.parametrize("semilla", range(30))
def test_sobre_una_cadena_el_exacto_coincide_con_la_mochila(semilla):
    rng = random.Random(900 + semilla)
    n = rng.randint(1, 25)
    etapas = []
    for i in range(n):
        t = rng.randint(1, 30)
        etapas.append(Etapa(f"S{i:02}", t, rng.randint(1, 9), t - rng.randint(0, t)))
    entrada = Entrada(
        presupuesto=rng.randint(0, 60),
        etapas=etapas,
        precedencias=[(etapas[i].id, etapas[i + 1].id) for i in range(n - 1)],
    )
    assert es_cadena(entrada)
    mochila = CadenaDP(entrada)
    seleccion, reduccion, _ = mochila.reconstruir()
    exacta = resolver_dag_exacta(entrada)
    assert exacta["etapas_aceleradas"] == sorted(seleccion)
    assert exacta["reduccion_ruta_critica"] == reduccion
    assert exacta["duracion_ruta_critica"] == mochila.duracion_total(seleccion)
    assert exacta["coincide_con_mochila_etapa1"] is True


def test_cadena_g3_de_20_etapas_coincide_con_la_etapa_1():
    entrada = cargar_entrada(str(G3))
    exacta = resolver_dag_exacta(entrada)
    mochila = CadenaDP(entrada)
    seleccion, reduccion, _ = mochila.reconstruir()
    assert exacta["etapas_aceleradas"] == sorted(seleccion)
    assert exacta["reduccion_ruta_critica"] == reduccion


def test_desempate_razon_luego_mayor_reduccion_luego_menor_indice():
    # Misma razón d/c = 2 para X (d=4,c=2) e Y (d=6,c=3): gana mayor d => Y.
    # Z tiene la misma razón y la misma d que Y: gana el menor índice => Y.
    etapas = [Etapa("X", 10, 2, 6), Etapa("Y", 10, 3, 4), Etapa("Z", 10, 3, 4)]
    entrada = Entrada(presupuesto=3, etapas=etapas, precedencias=[("X", "Y"), ("Y", "Z")])
    assert resolver_dag_heuristica(entrada)["etapas_aceleradas"] == ["Y"]
    # Con razones iguales y d iguales, el menor índice (X) gana.
    etapas = [Etapa("X", 10, 3, 4), Etapa("Y", 10, 3, 4)]
    entrada = Entrada(presupuesto=3, etapas=etapas, precedencias=[("X", "Y")])
    assert resolver_dag_heuristica(entrada)["etapas_aceleradas"] == ["X"]


def test_ruta_critica_empatada_toma_la_lexicograficamente_menor():
    etapas = [Etapa(i, 5, 1, 5) for i in "ABCD"]
    entrada = Entrada(
        presupuesto=0, etapas=etapas,
        precedencias=[("A", "C"), ("A", "B"), ("B", "D"), ("C", "D")],
    )
    assert duracion_ruta_critica(entrada)["ruta_critica"] == ["A", "B", "D"]


# ------------------------------------------------------------------ CLI
def _cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "subproyecto3", *map(str, args)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )


def test_cli_presupuesto_unico_y_traza_ponderada(tmp_path):
    salida = json.loads(_cli("presupuesto-unico", G3, "--salida", tmp_path).stdout)
    assert salida["perdida_reduccion_por_voraz"] == 2
    assert (tmp_path / "presupuesto_unico_entrada_G3_mochila_20_nodos_ejemplo.json").exists()
    cobertura = json.loads(_cli("cobertura", G3, "--ponderado").stdout)
    assert len(cobertura["voraz"]["traza"]) == 4


def test_cli_dag_control_paralelo():
    salida = json.loads(_cli("dag", CONTROL, "--metodo", "comparar").stdout)
    assert salida["resultados"]["heuristico"]["etapas_aceleradas"] == ["B"]
    assert salida["resultados"]["exacto"]["duracion_ruta_critica"] == 28


# ------------------------------------------- datos de prueba del monitor (G3)
MONITOR = ROOT / "data-segunda-entrega" / "g3"
hay_datos_monitor = pytest.mark.skipif(
    not MONITOR.is_dir(), reason="no está la carpeta data-segunda-entrega/g3"
)


def _payload_minimo(**parametros):
    base = {
        "numero_etapas": 2,
        "numero_categorias_riesgo": 1,
    }
    base.update(parametros)
    etapa = lambda i, costo: {  # noqa: E731
        "id": i,
        "duracion_normal": 10,
        "costo_aceleracion": 3,
        "reduccion_tiempo_si_acelera": 4,
        "costo_auditoria": costo,
        "riesgos_cubiertos_auditoria_completa": ["R1"],
    }
    return {
        "parametros": base,
        "flujo": [{"origen": "A", "destino": "B"}],
        "categorias_riesgo": [{"id": "R1", "categoria": "r1", "importancia": 1}],
        "etapas": [etapa("A", 2), etapa("B", 5)],
    }


def _escribir(tmp_path, payload):
    ruta = tmp_path / "entrada.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")
    return str(ruta)


def test_cargador_acepta_un_solo_presupuesto_por_variante(tmp_path):
    solo_b = cargar_entrada(_escribir(tmp_path, _payload_minimo(presupuesto_aceleracion_B=7)))
    assert (solo_b.presupuesto, solo_b.presupuesto_conjunto) == (7, None)

    solo_conjunto = cargar_entrada(
        _escribir(tmp_path, _payload_minimo(presupuesto_conjunto_aceleracion_y_auditoria=9))
    )
    assert (solo_conjunto.presupuesto, solo_conjunto.presupuesto_conjunto) == (9, 9)

    ambos = cargar_entrada(
        _escribir(
            tmp_path,
            _payload_minimo(
                presupuesto_aceleracion_B=7,
                presupuesto_conjunto_aceleracion_y_auditoria=9,
            ),
        )
    )
    assert (ambos.presupuesto, ambos.presupuesto_conjunto) == (7, 9)


def test_cargador_exige_algun_presupuesto_y_sigue_rechazando_invalidos(tmp_path):
    from subproyecto3.cargador_validador import EntradaInvalidaError

    with pytest.raises(EntradaInvalidaError, match="debe declarar"):
        cargar_entrada(_escribir(tmp_path, _payload_minimo()))
    for invalido in (-1, True, 2.5, "7"):
        with pytest.raises(EntradaInvalidaError, match="presupuesto_aceleracion_B"):
            cargar_entrada(
                _escribir(tmp_path, _payload_minimo(presupuesto_aceleracion_B=invalido))
            )


def test_costo_auditoria_de_etapa_genera_la_variacion_completa(tmp_path):
    entrada = cargar_entrada(_escribir(tmp_path, _payload_minimo(presupuesto_aceleracion_B=7)))
    assert [(i.id, i.costo_auditoria, set(i.categorias)) for i in entrada.interacciones] == [
        ("A:completa", 2, {"R1"}),
        ("B:completa", 5, {"R1"}),
    ]


def test_costo_auditoria_de_etapa_debe_coincidir_con_la_variacion_completa(tmp_path):
    from subproyecto3.cargador_validador import EntradaInvalidaError

    payload = _payload_minimo(presupuesto_aceleracion_B=7)
    payload["etapas"][0]["variaciones_auditoria"] = [
        {"id": "completa", "costo": 99, "riesgos_cubiertos": ["R1"]}
    ]
    with pytest.raises(EntradaInvalidaError, match="costo_auditoria"):
        cargar_entrada(_escribir(tmp_path, payload))


def test_presupuesto_unico_y_conjunto_exigen_su_presupuesto(tmp_path):
    from subproyecto3.conjunto import Etapa3InvalidaError, resolver_conjunto_exacta

    solo_b = cargar_entrada(_escribir(tmp_path, _payload_minimo(presupuesto_aceleracion_B=7)))
    with pytest.raises(PresupuestoUnicoInvalidoError):
        resolver_presupuesto_unico(solo_b)
    assert resolver_presupuesto_unico(solo_b, presupuesto=7)["presupuesto_B"] == 7
    with pytest.raises(Etapa3InvalidaError, match="presupuesto conjunto"):
        resolver_conjunto_exacta(solo_b)


@hay_datos_monitor
def test_monitor_v1_auditoria_ponderada():
    entrada = cargar_entrada(str(MONITOR / "variante_1.json"))
    exacta = resolver_cobertura_exacta(entrada, ponderado=True)
    voraz = voraz_cobertura(entrada, ponderado=True)
    # Valores verificados con fuerza bruta sobre los 2^10 subconjuntos.
    assert exacta["costo_auditoria"] == 13
    assert sorted(exacta["variantes_auditadas"]) == ["E01:completa", "E05:completa", "E06:completa"]
    assert voraz["costo_auditoria"] == 14
    assert [p["elegida"] for p in voraz["traza"]] == [
        "E03:completa", "E01:completa", "E05:completa", "E09:completa",
    ]
    assert voraz["traza"][-1]["riesgos_pendientes"] == []


@hay_datos_monitor
def test_monitor_v2_presupuesto_unico():
    entrada = cargar_entrada(str(MONITOR / "variante_2.json"))
    resultado = resolver_presupuesto_unico(entrada)
    assert resultado["presupuesto_B"] == 30
    assert resultado["cobertura_exacta"]["costo_auditoria"] == 7
    assert resultado["cobertura_voraz"]["costo_auditoria"] == 10
    assert resultado["con_cobertura_exacta"]["reduccion_tiempo"] == 31
    assert resultado["con_cobertura_voraz"]["reduccion_tiempo"] == 27
    assert resultado["perdida_reduccion_por_voraz"] == 4
    fila = resultado["ultima_fila_dp"]
    assert (fila[30 - 7], fila[30 - 10]) == (31, 27)


@hay_datos_monitor
def test_monitor_v3_paralelo_sin_cruce():
    entrada = cargar_entrada(str(MONITOR / "variante_3.json"))
    assert not es_cadena(entrada)
    assert duracion_ruta_critica(entrada)["duracion_ruta_critica"] == 69
    exacta = resolver_dag_exacta(entrada)
    heuristica = resolver_dag_heuristica(entrada)
    assert exacta["etapas_aceleradas"] == ["E01", "E02", "E07", "E10"]
    assert (exacta["duracion_ruta_critica"], exacta["costo_aceleracion"]) == (48, 19)
    assert heuristica["etapas_aceleradas"] == ["E02", "E03", "E06", "E07"]
    assert heuristica["duracion_ruta_critica"] == 57
    # El oráculo de rutas del archivo confirma ambas duraciones.
    assert _duracion_oraculo(entrada, set(exacta["etapas_aceleradas"]))[0] == 48
    assert _duracion_oraculo(entrada, set(heuristica["etapas_aceleradas"]))[0] == 57


@hay_datos_monitor
def test_cli_valida_y_resuelve_los_datos_del_monitor():
    for i in (1, 2, 3):
        assert json.loads(_cli("validar", MONITOR / f"variante_{i}.json").stdout)["valida"]
    assert json.loads(_cli("cobertura", MONITOR / "variante_1.json", "--ponderado").stdout)[
        "voraz"
    ]["costo_auditoria"] == 14
    assert json.loads(_cli("presupuesto-unico", MONITOR / "variante_2.json").stdout)[
        "perdida_reduccion_por_voraz"
    ] == 4
    dag = json.loads(_cli("dag", MONITOR / "variante_3.json", "--metodo", "comparar").stdout)
    assert dag["resultados"]["exacto"]["duracion_ruta_critica"] == 48


@hay_datos_monitor
@pytest.mark.parametrize("comando", [("cadena",), ("presupuesto-unico", "--presupuesto", "40")])
def test_comandos_de_cadena_rechazan_un_flujo_ramificado_sin_traceback(comando):
    proceso = subprocess.run(
        [sys.executable, "-m", "subproyecto3", comando[0], str(MONITOR / "variante_3.json"), *comando[1:]],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert proceso.returncode == 1
    assert proceso.stderr.startswith("ERROR: flujo")
    assert "Traceback" not in proceso.stderr


# ------------------------------------------- archivos ilegibles: sin traceback
def _cli_sin_check(*args):
    return subprocess.run(
        [sys.executable, "-m", "subproyecto3", *map(str, args)],
        cwd=ROOT, capture_output=True, text=True,
    )


@pytest.mark.parametrize("comando", ["validar", "cadena", "cobertura", "presupuesto-unico", "dag"])
def test_ruta_inexistente_da_error_limpio_en_todos_los_comandos(comando, tmp_path):
    proceso = _cli_sin_check(comando, tmp_path / "no_existe.json")
    assert proceso.returncode == 1
    assert proceso.stderr.startswith("ERROR: archivo:")
    assert "Traceback" not in proceso.stderr


def test_archivo_que_no_es_utf8_da_error_limpio(tmp_path):
    ruta = tmp_path / "latin1.json"
    ruta.write_bytes('{"nombre": "acción"}'.encode("latin-1"))
    proceso = _cli_sin_check("validar", ruta)
    assert proceso.returncode == 1
    assert "UTF-8" in proceso.stderr
    assert "Traceback" not in proceso.stderr


def test_carpeta_en_lugar_de_archivo_da_error_limpio(tmp_path):
    proceso = _cli_sin_check("validar", tmp_path)
    assert proceso.returncode == 1
    assert proceso.stderr.startswith("ERROR: archivo:")
    assert "Traceback" not in proceso.stderr


def test_presupuesto_unico_sin_presupuesto_conjunto_orienta_al_usuario(tmp_path):
    entrada = cargar_entrada(str(G3))
    sin_conjunto = Entrada(
        presupuesto=entrada.presupuesto,
        etapas=entrada.etapas,
        precedencias=entrada.precedencias,
        categorias=entrada.categorias,
        interacciones=entrada.interacciones,
        presupuesto_conjunto=None,
        categorias_riesgo=entrada.categorias_riesgo,
        formato="G3",
    )
    with pytest.raises(PresupuestoUnicoInvalidoError, match="--presupuesto"):
        resolver_presupuesto_unico(sin_conjunto)
    # con --presupuesto explícito sí se resuelve
    assert resolver_presupuesto_unico(sin_conjunto, 100)["presupuesto_B"] == 100
    for invalido in (-1, True):
        with pytest.raises(PresupuestoUnicoInvalidoError, match="entero >= 0"):
            resolver_presupuesto_unico(sin_conjunto, invalido)


# ------------------------------------------------ informe HTML (generar-informe)
def _informe(ruta, tmp_path):
    proceso = subprocess.run(
        [sys.executable, "-m", "subproyecto3", "generar-informe", str(ruta), "--salida", str(tmp_path)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert proceso.returncode == 0, proceso.stderr
    resultado = json.loads(next(tmp_path.glob("resultado_*.json")).read_text(encoding="utf-8"))
    return (tmp_path / "informe.html").read_text(encoding="utf-8"), resultado


@hay_datos_monitor
def test_informe_html_v1_muestra_cobertura_y_traza_y_omite_el_resto(tmp_path):
    html, resultado = _informe(MONITOR / "variante_1.json", tmp_path)
    assert resultado["secciones"] == ["cobertura"]
    assert set(resultado["omitidas"]) == {"aceleracion_cadena", "presupuesto_unico", "dag"}
    assert "Traza del voraz ponderado (V1)" in html
    assert "E03:completa" in html and "Costo del voraz: <strong>14</strong>" in html
    assert "Garantía teórica de Chvátal: aplicable" in " ".join(html.split())
    assert "Aceleración de la cadena: mochila" not in html
    assert "Secciones que no aplican a este archivo" in html
    assert len(resultado["cobertura_auditoria"]["ponderada"]["voraz"]["traza"]) == 4


@hay_datos_monitor
def test_informe_html_v2_lee_la_ultima_fila_y_no_trata_b_como_solo_aceleracion(tmp_path):
    html, resultado = _informe(MONITOR / "variante_2.json", tmp_path)
    assert resultado["secciones"] == ["cobertura", "presupuesto_unico"]
    assert resultado["presupuesto_aceleracion"] is None  # el archivo solo declara el conjunto
    assert "No declarado" in html
    assert "F[23] = 31" in html and "F[20] = 27" in html
    assert "Pérdida por el voraz" in html
    # la lectura engañosa de la primera entrega (B completo para acelerar) ya no aparece
    assert "Reducción máxima" not in html
    assert "Aceleración de la cadena: mochila" not in html
    v2 = resultado["presupuesto_unico"]
    assert v2["perdida_reduccion_por_voraz"] == 4
    assert v2["con_cobertura_exacta"]["reduccion_tiempo"] == 31
    assert 'class="hl-exact"' in html and 'class="hl-greedy"' in html


@hay_datos_monitor
def test_informe_html_v3_funciona_con_flujo_ramificado(tmp_path):
    html, resultado = _informe(MONITOR / "variante_3.json", tmp_path)
    assert resultado["secciones"] == ["dag"]
    dag = resultado["dag"]
    assert dag["exacto"]["duracion_ruta_critica"] == 48
    assert dag["heuristico"]["duracion_ruta_critica"] == 57
    assert dag["perdida_heuristica"] == 9
    assert dag["base"]["duracion_ruta_critica"] == 69
    assert "Traza de la heurística" in html
    assert "La heurística pierde 9 unidades" in html
    assert "E02, E03, E06, E07" in html
    assert "1 categoría de riesgo" in html  # singular


def test_informe_html_entrada_g3_de_20_etapas_muestra_todo(tmp_path):
    html, resultado = _informe(G3, tmp_path)
    assert resultado["secciones"] == ["aceleracion_cadena", "cobertura", "presupuesto_unico", "dag"]
    assert resultado["omitidas"] == {}
    assert resultado["reduccion_maxima"] == 55  # Etapa 1 intacta
    assert resultado["presupuesto_unico"]["perdida_reduccion_por_voraz"] == 2
    assert "F[76] = 58" in html and "F[74] = 56" in html
    assert "coincide con ella: sí" in html  # la cadena del DAG es la mochila de la Etapa 1
    assert "no demostrada" in html  # variantes exclusivas: H(d) solo como comparación
    for titulo in ("Aceleración de la cadena", "Traza del voraz ponderado", "Un solo presupuesto B", "Flujo paralelo sin cruce"):
        assert titulo in html


def _payload_ramificado(n_etapas, quitar_variante=True):
    """Fuente E01, n-2 ramas paralelas y sumidero: DAG no cadena."""
    ids = [f"E{i:02}" for i in range(1, n_etapas + 1)]
    etapas = [
        {
            "id": i, "duracion_normal": 5 + k % 4, "costo_aceleracion": 1 + k % 3,
            "reduccion_tiempo_si_acelera": 1 + k % 3, "costo_auditoria": 2,
            "riesgos_cubiertos_auditoria_completa": ["R1"],
        }
        for k, i in enumerate(ids)
    ]
    flujo = [{"origen": ids[0], "destino": m} for m in ids[1:-1]]
    flujo += [{"origen": m, "destino": ids[-1]} for m in ids[1:-1]]
    return {
        "parametros": {
            "numero_etapas": n_etapas, "numero_categorias_riesgo": 1,
            "presupuesto_aceleracion_B": 6,
            **({} if quitar_variante else {"variante": "paralelo_sin_cruce"}),
        },
        "flujo": flujo,
        "categorias_riesgo": [{"id": "R1", "categoria": "r", "importancia": 1}],
        "etapas": etapas,
    }


def test_informe_html_sin_variante_declarada_muestra_lo_que_aplica(tmp_path):
    ruta = tmp_path / "ramificado.json"
    ruta.write_text(json.dumps(_payload_ramificado(6)), encoding="utf-8")
    salida = tmp_path / "out"
    salida.mkdir()
    html, resultado = _informe(ruta, salida)
    assert resultado["secciones"] == ["cobertura", "dag"]
    assert "no es una cadena lineal" in resultado["omitidas"]["aceleracion_cadena"]
    assert "no declara el presupuesto conjunto" in resultado["omitidas"]["presupuesto_unico"]
    assert "Flujo paralelo sin cruce" in html and "Cobertura de riesgos" in html


def test_informe_html_dag_grande_omite_el_exacto_con_aviso(tmp_path):
    ruta = tmp_path / "grande.json"
    ruta.write_text(json.dumps(_payload_ramificado(18, quitar_variante=False)), encoding="utf-8")
    salida = tmp_path / "out"
    salida.mkdir()
    html, resultado = _informe(ruta, salida)
    assert resultado["dag"]["exacto"] is None
    assert "admite hasta 15 etapas" in resultado["dag"]["aviso_exacto"]
    assert "Se muestra solo la heurística" in html
    assert "<td>Exacto</td>" not in html


@hay_datos_monitor
def test_informe_html_etapa_de_costo_cero_no_rompe_la_traza(tmp_path):
    payload = json.loads((MONITOR / "variante_3.json").read_text(encoding="utf-8"))
    payload["etapas"][1]["costo_aceleracion"] = 0
    ruta = tmp_path / "gratis.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")
    salida = tmp_path / "out"
    salida.mkdir()
    html, resultado = _informe(ruta, salida)
    assert "∞ (costo 0)" in html
    assert resultado["dag"]["heuristico"]["traza"][0]["elegida"] == "E02"  # costo 0 va primero


def test_informe_html_v2_voraz_que_no_cabe_se_explica(tmp_path):
    payload = json.loads(G3.read_text(encoding="utf-8"))
    payload["parametros"]["presupuesto_conjunto_aceleracion_y_auditoria"] = 25  # 24 <= B < 26
    ruta = tmp_path / "ajustado.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")
    salida = tmp_path / "out"
    salida.mkdir()
    html, resultado = _informe(ruta, salida)
    v2 = resultado["presupuesto_unico"]
    assert v2["voraz_factible"] is False and v2["con_cobertura_voraz"] is None
    assert "su plan no cabe" in html


def test_informe_html_v2_con_b_menor_que_la_cobertura_se_informa_sin_fallar(tmp_path):
    payload = json.loads(G3.read_text(encoding="utf-8"))
    payload["parametros"]["presupuesto_conjunto_aceleracion_y_auditoria"] = 10
    ruta = tmp_path / "corto.json"
    ruta.write_text(json.dumps(payload), encoding="utf-8")
    salida = tmp_path / "out"
    salida.mkdir()
    html, resultado = _informe(ruta, salida)
    assert "error" in resultado["presupuesto_unico"]
    assert "No se pudo calcular" in html and "excede B = 10" in html


def test_informe_html_de_ejemplos_generados_conserva_la_primera_entrega(tmp_path):
    from subproyecto3.demo import generar_ejemplos

    generar_ejemplos(tmp_path)
    html = (tmp_path / "informe.html").read_text(encoding="utf-8")
    for n in (3, 10, 25):
        resultado = json.loads((tmp_path / f"resultado_{n:02}_etapas.json").read_text(encoding="utf-8"))
        assert resultado["secciones"] == ["aceleracion_cadena", "cobertura", "presupuesto_unico", "dag"]
        assert resultado["dag"]["exacto"]["metodo"] == "exacto_cadena_mochila"
        assert resultado["dag"]["exacto"]["coincide_con_mochila_etapa1"] is True
        assert resultado["dag"]["exacto"]["reduccion_ruta_critica"] == resultado["reduccion_maxima"]
    assert html.count('<section class="card">') == 3
