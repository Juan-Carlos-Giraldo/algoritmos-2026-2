from __future__ import annotations

from collections import deque
from dataclasses import replace
from fractions import Fraction
from typing import List, Sequence, Tuple

from .cadena_dp import CadenaDP
from .models import Entrada


class DagInvalidoError(ValueError):
    """La entrada o los parámetros no permiten optimizar el DAG."""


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


def resolver_dag_exacta(entrada: Entrada) -> dict:
    """Resuelve exactamente una cadena mediante la DP de mochila O(nB)."""
    _validar_entrada_dag(entrada)
    if not es_cadena(entrada):
        raise DagInvalidoError(
            "La solución exacta por DP requiere un flujo en cadena; "
            "use el método heurístico para DAG ramificados"
        )
    return _exacta_cadena_mochila(entrada)


def _clave_desempate(indice: int, etapa) -> tuple:
    """Orden de la heurística: mayor d/c; luego mayor d; luego menor índice."""
    if etapa.costo_aceleracion == 0:
        return (0, Fraction(0), -etapa.reduccion, indice)
    razon = Fraction(etapa.reduccion, etapa.costo_aceleracion)
    return (1, -razon, -etapa.reduccion, indice)


def _heuristica_hotfix(entrada: Entrada, grafo: _Grafo) -> dict:
    etapas = entrada.etapas
    mitad = (len(grafo.orden) + 1) // 2
    grupos = (frozenset(grafo.orden[:mitad]), frozenset(grafo.orden[mitad:]))

    def costo(seleccionadas):
        return sum(etapas[i].costo_aceleracion for i in seleccionadas)

    def clave(plan):
        seleccionadas, _ = plan
        duracion, _ = grafo.ruta_critica(seleccionadas)
        return duracion, costo(seleccionadas), tuple(sorted(grafo.ids[i] for i in seleccionadas))

    resultados = []
    for grupo in grupos:
        planes = [(frozenset(), [])]
        for _ in grupo:
            siguientes = {}
            for seleccionadas, traza in planes:
                usado = costo(seleccionadas)
                duracion, ruta = grafo.ruta_critica(seleccionadas)
                elegibles = sorted(
                    (_clave_desempate(i, etapas[i]), i)
                    for i in ruta
                    if i in grupo and i not in seleccionadas
                    and etapas[i].reduccion > 0
                    and usado + etapas[i].costo_aceleracion <= entrada.presupuesto
                )
                if not elegibles:
                    siguientes[seleccionadas] = (seleccionadas, traza)
                for _, elegida in elegibles[:2]:
                    nuevas = seleccionadas | {elegida}
                    nueva_duracion, _ = grafo.ruta_critica(nuevas)
                    paso = {
                        "paso": len(traza) + 1,
                        "ruta_critica": [grafo.ids[i] for i in ruta],
                        "duracion_antes": duracion,
                        "elegibles": [
                            {"etapa": grafo.ids[i], "reduccion": etapas[i].reduccion,
                             "costo": etapas[i].costo_aceleracion}
                            for _, i in elegibles
                        ],
                        "elegida": grafo.ids[elegida],
                        "costo_acumulado": costo(nuevas),
                        "duracion_despues": nueva_duracion,
                    }
                    siguientes[nuevas] = (nuevas, traza + [paso])
            planes = sorted(siguientes.values(), key=clave)[:2]

        mejorados = []
        for seleccionadas, traza in planes:
            while True:
                duracion, _ = grafo.ruta_critica(seleccionadas)
                cambios = []
                for quitar in seleccionadas:
                    base = seleccionadas - {quitar}
                    usado = costo(base)
                    _, ruta = grafo.ruta_critica(base)
                    for agregar in ruta:
                        if agregar not in grupo or agregar in seleccionadas:
                            continue
                        if usado + etapas[agregar].costo_aceleracion > entrada.presupuesto:
                            continue
                        nuevas = base | {agregar}
                        despues, _ = grafo.ruta_critica(nuevas)
                        if despues < duracion:
                            cambios.append((despues, costo(nuevas), quitar, agregar, nuevas, ruta))
                if not cambios:
                    break
                despues, _, quitar, agregar, seleccionadas, ruta = min(cambios)
                traza = traza + [{
                    "paso": len(traza) + 1,
                    "ruta_critica": [grafo.ids[i] for i in ruta],
                    "duracion_antes": duracion,
                    "elegibles": [],
                    "elegida": grafo.ids[agregar],
                    "etapa_quitada": grafo.ids[quitar],
                    "costo_acumulado": costo(seleccionadas),
                    "duracion_despues": despues,
                }]
            mejorados.append((seleccionadas, traza))

        seleccionadas, traza = min(mejorados, key=clave)
        resultado = _resultado_dag(
            entrada, "heuristico_ruta_critica", False,
            sorted(grafo.ids[i] for i in seleccionadas),
        )
        resultado["traza"] = traza
        resultados.append(resultado)
    return min(resultados, key=lambda r: (r["duracion_ruta_critica"], r["costo_aceleracion"]))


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
    prueba = _heuristica_hotfix(entrada, grafo)
    return min(
        (resultado, prueba),
        key=lambda r: (r["duracion_ruta_critica"], r["costo_aceleracion"]),
    )
