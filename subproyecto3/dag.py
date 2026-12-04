from __future__ import annotations

import math
import time
from collections import deque
from itertools import combinations
from typing import Dict, List, Sequence, Tuple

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


def duracion_ruta_critica(
    entrada: Entrada,
    etapas_aceleradas: Sequence[str] = (),
) -> dict:
    """Calcula la longitud y un camino crítico en tiempo lineal sobre el DAG."""
    _validar_entrada_dag(entrada)
    aceleradas = set(etapas_aceleradas)
    etapas = {etapa.id: etapa for etapa in entrada.etapas}
    orden = _orden_topologico(entrada)
    adyacencia = {etapa_id: [] for etapa_id in etapas}
    for origen, destino in entrada.precedencias:
        adyacencia[origen].append(destino)

    distancias: Dict[str, int] = {}
    caminos: Dict[str, Tuple[str, ...]] = {}
    for etapa_id in orden:
        etapa = etapas[etapa_id]
        duracion = (
            etapa.duracion_acelerada
            if etapa_id in aceleradas
            else etapa.tiempo_ejecucion
        )
        if etapa_id not in distancias:
            distancias[etapa_id] = duracion
            caminos[etapa_id] = (etapa_id,)
        for destino in adyacencia[etapa_id]:
            siguiente = etapas[destino]
            duracion_siguiente = (
                siguiente.duracion_acelerada
                if destino in aceleradas
                else siguiente.tiempo_ejecucion
            )
            candidata = distancias[etapa_id] + duracion_siguiente
            camino_candidato = caminos[etapa_id] + (destino,)
            if (
                destino not in distancias
                or candidata > distancias[destino]
                or (
                    candidata == distancias[destino]
                    and camino_candidato < caminos[destino]
                )
            ):
                distancias[destino] = candidata
                caminos[destino] = camino_candidato

    if not distancias:
        return {"duracion_ruta_critica": 0, "ruta_critica": []}
    fin = min(distancias, key=lambda etapa_id: (-distancias[etapa_id], caminos[etapa_id]))
    return {
        "duracion_ruta_critica": distancias[fin],
        "ruta_critica": list(caminos[fin]),
    }


def _resultado_dag(
    entrada: Entrada,
    metodo: str,
    exacta: bool,
    aceleradas: Sequence[str],
) -> dict:
    costo = sum(
        etapa.costo_aceleracion
        for etapa in entrada.etapas
        if etapa.id in set(aceleradas)
    )
    ruta = duracion_ruta_critica(entrada, aceleradas)
    duracion_base = duracion_ruta_critica(entrada)["duracion_ruta_critica"]
    return {
        "formato_entrada": entrada.formato,
        "metodo": metodo,
        "exacta": exacta,
        "presupuesto_aceleracion": entrada.presupuesto,
        "costo_aceleracion": costo,
        "presupuesto_restante": entrada.presupuesto - costo,
        "etapas_aceleradas": sorted(aceleradas),
        "reduccion_ruta_critica": duracion_base - ruta["duracion_ruta_critica"],
        **ruta,
        "factible": costo <= entrada.presupuesto,
    }


def resolver_dag_exacta(entrada: Entrada, max_etapas: int = 15) -> dict:
    _validar_entrada_dag(entrada)
    if max_etapas < 0:
        raise DagInvalidoError("max_etapas no puede ser negativo")
    numero_etapas = len(entrada.etapas)
    if numero_etapas > max_etapas:
        raise LimiteDagExactoError(
            f"La enumeración exacta admite hasta {max_etapas} etapas; "
            f"la entrada tiene {numero_etapas}"
        )

    mejor = None
    etapas = entrada.etapas
    for cantidad in range(numero_etapas + 1):
        for seleccion in combinations(etapas, cantidad):
            ids = tuple(sorted(etapa.id for etapa in seleccion))
            costo = sum(etapa.costo_aceleracion for etapa in seleccion)
            if costo > entrada.presupuesto:
                continue
            duracion = duracion_ruta_critica(
                entrada,
                ids,
            )["duracion_ruta_critica"]
            clave = (duracion, costo, ids)
            if mejor is None or clave < mejor[0]:
                mejor = (clave, ids)

    if mejor is None:
        raise DagInvalidoError(
            "No existe una selección de aceleraciones factible"
        )
    return _resultado_dag(entrada, "exacto_dag", True, mejor[1])


def resolver_dag_heuristica(entrada: Entrada) -> dict:
    _validar_entrada_dag(entrada)
    seleccionadas = set()
    costo_usado = 0
    while True:
        camino = duracion_ruta_critica(
            entrada,
            sorted(seleccionadas),
        )["ruta_critica"]
        elegibles = []
        for etapa in entrada.etapas:
            if etapa.id in seleccionadas:
                continue
            if etapa.id not in camino:
                continue
            if costo_usado + etapa.costo_aceleracion > entrada.presupuesto:
                continue
            if etapa.reduccion <= 0:
                continue
            razon = (
                math.inf
                if etapa.costo_aceleracion == 0
                else etapa.reduccion / etapa.costo_aceleracion
            )
            elegibles.append((razon, etapa.id, etapa))
        if not elegibles:
            break
        _, _, elegida = min(
            elegibles,
            key=lambda opcion: (-opcion[0], opcion[1]),
        )
        seleccionadas.add(elegida.id)
        costo_usado += elegida.costo_aceleracion
    return _resultado_dag(
        entrada,
        "heuristico_ruta_critica",
        False,
        sorted(seleccionadas),
    )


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
