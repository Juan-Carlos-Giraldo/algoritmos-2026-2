from __future__ import annotations

import time
from collections import deque
from dataclasses import replace
from fractions import Fraction
from typing import List, Optional, Sequence, Tuple

from .cadena_dp import CadenaDP
from .models import Entrada


class DagInvalidoError(ValueError):
    """La entrada o los parámetros no permiten optimizar el DAG."""


class LimiteDagExactoError(ValueError):
    """La instancia excede el límite de nodos del método exacto."""


def _validar_entrada_dag(entrada: Entrada) -> None:
    if entrada.presupuesto < 0:
        raise DagInvalidoError("El presupuesto de aceleración no puede ser negativo")
    ids = {etapa.id for etapa in entrada.etapas}
    if len(ids) != len(entrada.etapas):
        raise DagInvalidoError("Los IDs de etapa deben ser únicos")
    for origen, destino in entrada.precedencias:
        if origen not in ids or destino not in ids:
            raise DagInvalidoError(
                f"La precedencia {origen!r} -> {destino!r} referencia una etapa inexistente"
            )
    try:
        _orden_topologico(entrada)
    except ValueError as exc:
        raise DagInvalidoError(str(exc)) from exc


def _orden_topologico(entrada: Entrada) -> List[str]:
    ids = [etapa.id for etapa in entrada.etapas]
    ids_validos = set(ids)
    adyacencia = {etapa_id: [] for etapa_id in ids}
    indegree = {etapa_id: 0 for etapa_id in ids}
    for origen, destino in entrada.precedencias:
        if origen not in ids_validos or destino not in ids_validos:
            raise ValueError(f"Arista desconocida: {origen} -> {destino}")
        adyacencia[origen].append(destino)
        indegree[destino] += 1
    disponibles = deque(etapa_id for etapa_id in ids if indegree[etapa_id] == 0)
    orden = []
    while disponibles:
        actual = disponibles.popleft()
        orden.append(actual)
        for destino in adyacencia[actual]:
            indegree[destino] -= 1
            if indegree[destino] == 0:
                disponibles.append(destino)
    if len(orden) != len(ids):
        raise ValueError("El flujo contiene un ciclo y no es un DAG")
    return orden


class _Grafo:
    """Grafo preparado una sola vez para evaluar rutas críticas en O(n + m).

    El preprocesamiento (orden topológico y orden de sucesores por ID) cuesta
    O(n + m log m); cada evaluación posterior de la ruta crítica cuesta O(n + m).
    """

    def __init__(self, entrada: Entrada):
        etapas = entrada.etapas
        self.ids = [etapa.id for etapa in etapas]
        self.indice = {etapa_id: i for i, etapa_id in enumerate(self.ids)}
        self.normal = [etapa.tiempo_ejecucion for etapa in etapas]
        self.acelerada = [etapa.duracion_acelerada for etapa in etapas]
        n = len(etapas)
        self.sucesores: List[List[int]] = [[] for _ in range(n)]
        grado_entrada = [0] * n
        for origen, destino in entrada.precedencias:
            self.sucesores[self.indice[origen]].append(self.indice[destino])
            grado_entrada[self.indice[destino]] += 1
        for lista in self.sucesores:
            lista.sort(key=lambda j: self.ids[j])
        self.fuentes = sorted(
            (i for i in range(n) if grado_entrada[i] == 0),
            key=lambda i: self.ids[i],
        )
        pendientes = list(grado_entrada)
        cola = deque(i for i in range(n) if pendientes[i] == 0)
        self.orden: List[int] = []
        while cola:
            actual = cola.popleft()
            self.orden.append(actual)
            for j in self.sucesores[actual]:
                pendientes[j] -= 1
                if pendientes[j] == 0:
                    cola.append(j)
        self.n = n
        self.m = len(entrada.precedencias)

    def ruta_critica(self, aceleradas=frozenset()) -> Tuple[int, List[int]]:
        """Duración y ruta crítica lexicográficamente menor, en O(n + m).

        ``f[i]`` es la ruta más larga que empieza en ``i`` (incluye a ``i``).
        Se recorre en orden topológico inverso (programación dinámica) y luego
        se reconstruye desde la fuente de menor ID con ``f`` máximo, eligiendo
        en cada paso el sucesor de menor ID que mantiene la longitud máxima.
        """
        if self.n == 0:
            return 0, []
        duracion = [
            self.acelerada[i] if i in aceleradas else self.normal[i]
            for i in range(self.n)
        ]
        f = [0] * self.n
        for i in reversed(self.orden):
            mejor_resto = 0
            for j in self.sucesores[i]:
                if f[j] > mejor_resto:
                    mejor_resto = f[j]
            f[i] = duracion[i] + mejor_resto
        total = max(f[i] for i in self.fuentes)
        actual = next(i for i in self.fuentes if f[i] == total)
        ruta = [actual]
        while f[actual] != duracion[actual]:
            restante = f[actual] - duracion[actual]
            actual = next(j for j in self.sucesores[actual] if f[j] == restante)
            ruta.append(actual)
        return total, ruta


def duracion_ruta_critica(
    entrada: Entrada,
    etapas_aceleradas: Sequence[str] = (),
) -> dict:
    """Longitud y ruta crítica (lexicográficamente menor).

    La evaluación cuesta O(n + m); esta función además prepara el grafo en cada
    llamada (O(n + m log m)). Las heurísticas lo preparan una sola vez.
    """
    _validar_entrada_dag(entrada)
    grafo = _Grafo(entrada)
    aceleradas = {grafo.indice[etapa_id] for etapa_id in etapas_aceleradas}
    total, ruta = grafo.ruta_critica(aceleradas)
    return {
        "duracion_ruta_critica": total,
        "ruta_critica": [grafo.ids[i] for i in ruta],
    }


def _resultado_dag(
    entrada: Entrada,
    metodo: str,
    exacta: bool,
    aceleradas: Sequence[str],
) -> dict:
    conjunto = set(aceleradas)
    costo = sum(
        etapa.costo_aceleracion
        for etapa in entrada.etapas
        if etapa.id in conjunto
    )
    ruta = duracion_ruta_critica(entrada, aceleradas)
    duracion_base = duracion_ruta_critica(entrada)["duracion_ruta_critica"]
    return {
        "formato_entrada": entrada.formato,
        "metodo": metodo,
        "exacta": exacta,
        "n": len(entrada.etapas),
        "m": len(entrada.precedencias),
        "presupuesto_aceleracion": entrada.presupuesto,
        "costo_aceleracion": costo,
        "presupuesto_restante": entrada.presupuesto - costo,
        "etapas_aceleradas": sorted(aceleradas),
        "duracion_base": duracion_base,
        "reduccion_ruta_critica": duracion_base - ruta["duracion_ruta_critica"],
        **ruta,
        "factible": costo <= entrada.presupuesto,
    }


def es_cadena(entrada: Entrada) -> bool:
    """Verdadero si el flujo es un camino simple que usa todas las etapas."""
    n = len(entrada.etapas)
    if len(entrada.precedencias) != max(0, n - 1):
        return False
    salida = {}
    entrada_grado = {}
    for origen, destino in entrada.precedencias:
        if origen in salida or destino in entrada_grado:
            return False
        salida[origen] = destino
        entrada_grado[destino] = origen
    # n - 1 aristas, grados <= 1 y sin ciclos (validado) => un único camino.
    return True


def _exacta_cadena_mochila(entrada: Entrada) -> dict:
    """En una cadena la duración es sum(t) - sum(d): es la Mochila 0/1 de la Etapa 1."""
    # CadenaDP solo exige el orden consecutivo para el formato G3; la DP no
    # depende del orden, así que se evalúa sobre el mismo conjunto de etapas.
    solucion = CadenaDP(replace(entrada, formato="legado"))
    tabla = solucion.tabla_dp()
    seleccion, reduccion, _ = solucion.reconstruir(tabla)
    resultado = _resultado_dag(entrada, "exacto_cadena_mochila", True, seleccion)
    resultado["coincide_con_mochila_etapa1"] = (
        resultado["reduccion_ruta_critica"] == reduccion
    )
    return resultado


def resolver_dag_exacta(entrada: Entrada, max_etapas: int = 15) -> dict:
    """Óptimo exacto. Cadena: DP de mochila O(nB); DAG general: enumeración.

    La enumeración visita a lo sumo 2^n subconjuntos; cada hoja evalúa la ruta
    crítica en O(n + m) y ordena los ids elegidos en O(n log n):
    O(2^n (n + m + n log n)).
    """
    _validar_entrada_dag(entrada)
    if max_etapas < 0:
        raise DagInvalidoError("max_etapas no puede ser negativo")
    if es_cadena(entrada):
        return _exacta_cadena_mochila(entrada)
    numero_etapas = len(entrada.etapas)
    if numero_etapas > max_etapas:
        raise LimiteDagExactoError(
            f"La enumeración exacta admite hasta {max_etapas} etapas; "
            f"la entrada tiene {numero_etapas}"
        )

    grafo = _Grafo(entrada)
    costos = [etapa.costo_aceleracion for etapa in entrada.etapas]
    presupuesto = entrada.presupuesto
    mejor: Optional[Tuple[Tuple[int, int, Tuple[str, ...]], Tuple[str, ...]]] = None

    def explorar(indice: int, elegidas: List[int], costo: int) -> None:
        nonlocal mejor
        if indice == numero_etapas:
            duracion, _ = grafo.ruta_critica(frozenset(elegidas))
            ids = tuple(sorted(grafo.ids[i] for i in elegidas))
            clave = (duracion, costo, ids)
            if mejor is None or clave < mejor[0]:
                mejor = (clave, ids)
            return
        explorar(indice + 1, elegidas, costo)
        if costo + costos[indice] <= presupuesto:
            elegidas.append(indice)
            explorar(indice + 1, elegidas, costo + costos[indice])
            elegidas.pop()

    explorar(0, [], 0)
    if mejor is None:
        raise DagInvalidoError("No existe una selección de aceleraciones factible")
    return _resultado_dag(entrada, "exacto_dag", True, mejor[1])


def _clave_desempate(indice: int, etapa) -> tuple:
    """Orden de la heurística: mayor d/c; luego mayor d; luego menor índice."""
    if etapa.costo_aceleracion == 0:
        return (0, Fraction(0), -etapa.reduccion, indice)
    razon = Fraction(etapa.reduccion, etapa.costo_aceleracion)
    return (1, -razon, -etapa.reduccion, indice)


def resolver_dag_heuristica(entrada: Entrada) -> dict:
    """Voraz sobre la ruta crítica actual: O(n (n + m) + n^2 log n).

    Cada iteración evalúa la ruta crítica en O(n + m) y ordena hasta n
    elegibles (O(n log n)), lo que también deja ordenada la traza.

    En cada iteración se recalcula la ruta crítica (lexicográficamente menor
    entre las empatadas) y se acelera la etapa de esa ruta con mayor razón
    d_i/c_i; a igual razón, mayor d_i; a igual d_i, menor índice. Cada
    iteración elige una etapa nueva, luego hay a lo sumo n iteraciones.
    """
    _validar_entrada_dag(entrada)
    grafo = _Grafo(entrada)
    etapas = entrada.etapas
    seleccionadas: set = set()
    costo_usado = 0
    traza = []
    while True:
        duracion, ruta = grafo.ruta_critica(frozenset(seleccionadas))
        elegibles = []
        for indice in ruta:
            etapa = etapas[indice]
            if indice in seleccionadas or etapa.reduccion <= 0:
                continue
            if costo_usado + etapa.costo_aceleracion > entrada.presupuesto:
                continue
            elegibles.append((_clave_desempate(indice, etapa), indice))
        if not elegibles:
            break
        elegibles.sort()
        elegida = elegibles[0][1]
        seleccionadas.add(elegida)
        costo_usado += etapas[elegida].costo_aceleracion
        nueva_duracion, _ = grafo.ruta_critica(frozenset(seleccionadas))
        traza.append(
            {
                "paso": len(traza) + 1,
                "ruta_critica": [grafo.ids[i] for i in ruta],
                "duracion_antes": duracion,
                "elegibles": [
                    {
                        "etapa": grafo.ids[i],
                        "reduccion": etapas[i].reduccion,
                        "costo": etapas[i].costo_aceleracion,
                        "razon": (
                            None
                            if etapas[i].costo_aceleracion == 0
                            else etapas[i].reduccion / etapas[i].costo_aceleracion
                        ),
                    }
                    for _, i in elegibles
                ],
                "elegida": grafo.ids[elegida],
                "costo_acumulado": costo_usado,
                "duracion_despues": nueva_duracion,
            }
        )
    resultado = _resultado_dag(
        entrada,
        "heuristico_ruta_critica",
        False,
        sorted(grafo.ids[i] for i in seleccionadas),
    )
    resultado["traza"] = traza
    return resultado


def comparar_dag(entrada: Entrada, max_etapas: int = 15) -> dict:
    resultados = {}
    tiempos = {}
    for nombre, ejecutar in (
        ("exacto", lambda: resolver_dag_exacta(entrada, max_etapas)),
        ("heuristico", lambda: resolver_dag_heuristica(entrada)),
    ):
        inicio = time.perf_counter()
        resultados[nombre] = ejecutar()
        tiempos[nombre] = time.perf_counter() - inicio

    tabla = []
    for nombre, resultado in resultados.items():
        tabla.append(
            {
                "metodo": nombre,
                "duracion_ruta_critica": resultado["duracion_ruta_critica"],
                "reduccion_ruta_critica": resultado["reduccion_ruta_critica"],
                "costo_aceleracion": resultado["costo_aceleracion"],
                "tiempo_segundos": tiempos[nombre],
                "exacta": resultado["exacta"],
            }
        )
    return {"resultados": resultados, "tabla_comparativa": tabla}
