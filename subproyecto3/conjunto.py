from __future__ import annotations

import math
import random
from dataclasses import replace
from time import perf_counter
from typing import Dict, List, Optional, Sequence, Tuple

from .cadena_dp import CadenaDP
from .cargador_validador import validar_cadena_entrada
from .cobertura import CoberturaInvalidaError, voraz_cobertura
from .models import Entrada, Interaccion


class Etapa3InvalidaError(ValueError):
    """La entrada o parámetros no permiten ejecutar la Etapa 3."""


class SinSolucionConjuntaError(ValueError):
    """No existe una solución combinada que cubra riesgos dentro del presupuesto."""


_State = Tuple[int, int]
_Value = Tuple[int, int]


def _validar_entrada_conjunta(entrada: Entrada) -> int:
    if entrada.presupuesto_conjunto is None:
        raise Etapa3InvalidaError("La entrada no define presupuesto conjunto")
    if entrada.formato != "G3":
        raise Etapa3InvalidaError(
            "La optimización conjunta requiere una entrada G3 con variantes por etapa"
        )
    validar_cadena_entrada(entrada)
    if not entrada.categorias:
        raise Etapa3InvalidaError("El universo de riesgos no puede estar vacío")
    ids_etapas = {etapa.id for etapa in entrada.etapas}
    for interaccion in entrada.interacciones:
        if interaccion.grupo_exclusivo not in ids_etapas:
            raise Etapa3InvalidaError(
                f"La candidata {interaccion.id} no está asociada a una etapa G3"
            )
        if interaccion.costo_auditoria is None:
            raise Etapa3InvalidaError(
                f"La candidata {interaccion.id} no tiene costo de auditoría"
            )
    return entrada.presupuesto_conjunto


def _candidatas_por_etapa(entrada: Entrada) -> Dict[str, List[Interaccion]]:
    opciones = {etapa.id: [] for etapa in entrada.etapas}
    for interaccion in entrada.interacciones:
        opciones[interaccion.grupo_exclusivo or ""].append(interaccion)
    for candidatas in opciones.values():
        candidatas.sort(key=lambda candidata: candidata.id)
    return opciones


def _construir_decisiones(
    entrada: Entrada,
) -> List[Tuple[List[Tuple[Optional[Interaccion], bool, int, int]], int]]:
    riesgos = sorted(entrada.categorias)
    indices = {riesgo: indice for indice, riesgo in enumerate(riesgos)}
    opciones_por_etapa = _candidatas_por_etapa(entrada)
    resultado = []
    for etapa in entrada.etapas:
        auditorias: List[Optional[Interaccion]] = [
            None,
            *opciones_por_etapa[etapa.id],
        ]
        decisiones = []
        for auditoria in auditorias:
            mascara = 0
            costo_auditoria = 0
            if auditoria is not None:
                for riesgo in auditoria.categorias:
                    if riesgo not in indices:
                        raise CoberturaInvalidaError(
                            f"{auditoria.id} cubre un riesgo no declarado: {riesgo}"
                        )
                    mascara |= 1 << indices[riesgo]
                costo_auditoria = auditoria.costo_auditoria or 0
            for acelerada in (False, True):
                decisiones.append(
                    (
                        auditoria,
                        acelerada,
                        mascara,
                        costo_auditoria
                        + (etapa.costo_aceleracion if acelerada else 0),
                    )
                )
        bits = max(1, (len(decisiones) - 1).bit_length())
        resultado.append((decisiones, bits))
    return resultado


def _podar_estados(estados: Dict[_State, _Value]) -> Dict[_State, _Value]:
    por_mascara: Dict[int, List[Tuple[int, _Value]]] = {}
    for (mascara, costo), valor in estados.items():
        por_mascara.setdefault(mascara, []).append((costo, valor))

    podados: Dict[_State, _Value] = {}
    for mascara, opciones in por_mascara.items():
        mejor_reduccion = -1
        for costo, valor in sorted(opciones, key=lambda opcion: opcion[0]):
            reduccion = valor[0]
            if reduccion > mejor_reduccion:
                podados[(mascara, costo)] = valor
                mejor_reduccion = reduccion
    return podados


def resolver_conjunto_exacta(entrada: Entrada) -> dict:
    """Maximiza la reducción de cadena cubriendo riesgos bajo el presupuesto conjunto."""
    presupuesto = _validar_entrada_conjunta(entrada)
    decisiones_etapa = _construir_decisiones(entrada)
    mascara_completa = (1 << len(entrada.categorias)) - 1
    indices_riesgo = {
        riesgo: indice for indice, riesgo in enumerate(sorted(entrada.categorias))
    }

    estados: Dict[_State, _Value] = {(0, 0): (0, 0)}
    desplazamiento = 0
    for etapa, (decisiones, bits) in zip(entrada.etapas, decisiones_etapa):
        siguientes: Dict[_State, _Value] = {}
        for (mascara_actual, costo_actual), (reduccion_actual, camino_actual) in estados.items():
            for indice, (auditoria, acelerada, mascara_opcion, costo_opcion) in enumerate(decisiones):
                costo_nuevo = costo_actual + costo_opcion
                if costo_nuevo > presupuesto:
                    continue
                mascara_nueva = mascara_actual | mascara_opcion
                reduccion_nueva = reduccion_actual + (
                    etapa.reduccion if acelerada else 0
                )
                camino_nuevo = camino_actual | (indice << desplazamiento)
                clave = (mascara_nueva, costo_nuevo)
                anterior = siguientes.get(clave)
                if (
                    anterior is None
                    or reduccion_nueva > anterior[0]
                    or (
                        reduccion_nueva == anterior[0]
                        and camino_nuevo < anterior[1]
                    )
                ):
                    siguientes[clave] = (reduccion_nueva, camino_nuevo)
        estados = _podar_estados(siguientes)
        desplazamiento += bits

    candidatos_finales = [
        (costo, valor)
        for (mascara, costo), valor in estados.items()
        if mascara == mascara_completa
    ]
    if not candidatos_finales:
        raise SinSolucionConjuntaError(
            "No existe una selección que cubra todos los riesgos dentro del presupuesto conjunto"
        )
    _, (reduccion, camino) = min(
        candidatos_finales,
        key=lambda item: (-item[1][0], item[0], item[1][1]),
    )

    ids_auditados = []
    etapas_aceleradas = []
    offset = 0
    for etapa, (decisiones, bits) in zip(entrada.etapas, decisiones_etapa):
        indice = (camino >> offset) & ((1 << bits) - 1)
        auditoria, acelerada, _, _ = decisiones[indice]
        if auditoria is not None:
            ids_auditados.append(auditoria.id)
        if acelerada:
            etapas_aceleradas.append(etapa.id)
        offset += bits

    costo_auditoria = sum(
        entrada_interaccion.costo_auditoria or 0
        for entrada_interaccion in entrada.interacciones
        if entrada_interaccion.id in set(ids_auditados)
    )
    costo_aceleracion = sum(
        etapa.costo_aceleracion
        for etapa in entrada.etapas
        if etapa.id in set(etapas_aceleradas)
    )
    riesgos_cubiertos = sorted(
        set().union(
            *(
                interaccion.categorias
                for interaccion in entrada.interacciones
                if interaccion.id in set(ids_auditados)
            )
        )
    )
    resultado = _resultado_conjunto(
        entrada,
        "exacto_dp_conjunto",
        True,
        ids_auditados,
        etapas_aceleradas,
        riesgos_cubiertos,
        costo_auditoria,
        costo_aceleracion,
        reduccion,
    )
    resultado["estados_finales_factibles"] = len(candidatos_finales)
    resultado["tipo_optimizacion"] = "mascara_riesgos_y_presupuesto"
    resultado["riesgos_codificados"] = indices_riesgo
    return resultado


def _resultado_conjunto(
    entrada: Entrada,
    metodo: str,
    exacta: bool,
    ids_auditados: Sequence[str],
    etapas_aceleradas: Sequence[str],
    riesgos_cubiertos: Sequence[str],
    costo_auditoria: int,
    costo_aceleracion: int,
    reduccion: int,
) -> dict:
    duracion_normal = sum(etapa.tiempo_ejecucion for etapa in entrada.etapas)
    costo_total = costo_auditoria + costo_aceleracion
    return {
        "formato_entrada": entrada.formato,
        "metodo": metodo,
        "exacta": exacta,
        "presupuesto_conjunto": entrada.presupuesto_conjunto,
        "costo_auditoria": costo_auditoria,
        "costo_aceleracion": costo_aceleracion,
        "costo_total": costo_total,
        "presupuesto_restante": (entrada.presupuesto_conjunto or 0) - costo_total,
        "variantes_auditadas": sorted(ids_auditados),
        "etapas_aceleradas": list(etapas_aceleradas),
        "riesgos_cubiertos": sorted(riesgos_cubiertos),
        "reduccion_total": reduccion,
        "duracion_total": duracion_normal - reduccion,
        "factible": costo_total <= (entrada.presupuesto_conjunto or 0),
        "registro": [
            f"Auditar: {', '.join(sorted(ids_auditados))}",
            f"Acelerar: {', '.join(etapas_aceleradas)}",
            f"Costo conjunto: {costo_total}",
        ],
    }


def _evaluar_seleccion_auditoria(
    entrada: Entrada,
    ids_auditados: Sequence[str],
    metodo: str,
) -> Optional[dict]:
    presupuesto = entrada.presupuesto_conjunto
    if presupuesto is None:
        return None
    por_id = {interaccion.id: interaccion for interaccion in entrada.interacciones}
    seleccionadas = []
    grupos = set()
    riesgos = set()
    costo_auditoria = 0
    for candidato_id in sorted(ids_auditados):
        interaccion = por_id.get(candidato_id)
        if interaccion is None:
            return None
        grupo = interaccion.grupo_exclusivo or f"@{interaccion.id}"
        if grupo in grupos or interaccion.costo_auditoria is None:
            return None
        grupos.add(grupo)
        seleccionadas.append(interaccion)
        riesgos.update(interaccion.categorias)
        costo_auditoria += interaccion.costo_auditoria
    if riesgos != entrada.categorias or costo_auditoria > presupuesto:
        return None

    presupuesto_aceleracion = presupuesto - costo_auditoria
    entrada_restante = replace(entrada, presupuesto=presupuesto_aceleracion)
    solver = CadenaDP(entrada_restante)
    tabla = solver.tabla_dp()
    etapas_aceleradas, reduccion, _ = solver.reconstruir(tabla)
    costo_aceleracion = sum(
        etapa.costo_aceleracion
        for etapa in entrada.etapas
        if etapa.id in set(etapas_aceleradas)
    )
    return _resultado_conjunto(
        entrada,
        metodo,
        False,
        [interaccion.id for interaccion in seleccionadas],
        etapas_aceleradas,
        sorted(riesgos),
        costo_auditoria,
        costo_aceleracion,
        reduccion,
    )


def resolver_conjunto_heuristica(entrada: Entrada) -> dict:
    presupuesto = _validar_entrada_conjunta(entrada)
    cobertura = voraz_cobertura(entrada, ponderado=True)
    if cobertura["costo_auditoria"] > presupuesto:
        raise SinSolucionConjuntaError(
            "La cobertura voraz excede el presupuesto conjunto"
        )
    resultado = _evaluar_seleccion_auditoria(
        entrada,
        cobertura["variantes_auditadas"],
        "heuristico_voraz_ponderado_dp_aceleracion",
    )
    if resultado is None:
        raise SinSolucionConjuntaError(
            "La solución voraz de auditoría no es factible bajo el presupuesto conjunto"
        )
    resultado["registro"].append(
        "Cobertura de auditoría obtenida con voraz ponderado"
    )
    return resultado


def _generar_vecinos_auditoria(
    entrada: Entrada,
    ids_actuales: Sequence[str],
) -> List[Tuple[str, ...]]:
    por_id = {interaccion.id: interaccion for interaccion in entrada.interacciones}
    actuales = set(ids_actuales)
    grupos_actuales = {
        por_id[candidato_id].grupo_exclusivo or f"@{candidato_id}"
        for candidato_id in actuales
    }
    vecinos = set()

    for candidato_id in actuales:
        vecinos.add(tuple(sorted(actuales - {candidato_id})))

    for candidata in entrada.interacciones:
        if candidata.id in actuales:
            continue
        grupo = candidata.grupo_exclusivo or f"@{candidata.id}"
        if grupo not in grupos_actuales:
            vecinos.add(tuple(sorted(actuales | {candidata.id})))
        for reemplazada_id in actuales:
            grupo_reemplazado = (
                por_id[reemplazada_id].grupo_exclusivo or f"@{reemplazada_id}"
            )
            if grupo == grupo_reemplazado or grupo not in grupos_actuales:
                vecinos.add(
                    tuple(sorted((actuales - {reemplazada_id}) | {candidata.id}))
                )
    vecinos.discard(tuple(sorted(actuales)))
    return sorted(vecinos)


def _calidad(solucion: dict) -> Tuple[int, int, Tuple[str, ...]]:
    return (
        -solucion["reduccion_total"],
        solucion["costo_total"],
        tuple(solucion["variantes_auditadas"]),
    )


def mejorar_conjunto_local(
    entrada: Entrada,
    iteraciones: int = 100,
) -> dict:
    if iteraciones < 0:
        raise Etapa3InvalidaError("iteraciones no puede ser negativo")
    inicial = resolver_conjunto_heuristica(entrada)
    actual = inicial
    realizadas = 0
    for _ in range(iteraciones):
        vecinos = _generar_vecinos_auditoria(
            entrada,
            actual["variantes_auditadas"],
        )
        soluciones = []
        for ids in vecinos:
            solucion = _evaluar_seleccion_auditoria(
                entrada,
                ids,
                "mejora_local",
            )
            if solucion is not None:
                soluciones.append(solucion)
        if not soluciones:
            break
        mejor = min(soluciones, key=_calidad)
        if _calidad(mejor) >= _calidad(actual):
            break
        actual = mejor
        realizadas += 1

    actual["metodo"] = "mejora_local"
    actual["registro"].append(
        f"Iteraciones de mejora local: {realizadas}; no empeora la inicial"
    )
    actual["iteraciones_ejecutadas"] = realizadas
    return actual


def resolver_conjunto_recocido(
    entrada: Entrada,
    semilla: int = 42,
    iteraciones: int = 300,
    temperatura_inicial: float = 5.0,
    enfriamiento: float = 0.97,
) -> dict:
    if iteraciones < 0:
        raise Etapa3InvalidaError("iteraciones no puede ser negativo")
    if temperatura_inicial <= 0:
        raise Etapa3InvalidaError("temperatura_inicial debe ser positiva")
    if not 0 < enfriamiento < 1:
        raise Etapa3InvalidaError("enfriamiento debe estar entre 0 y 1")
    inicial = resolver_conjunto_heuristica(entrada)
    actual = inicial
    mejor = inicial
    generador = random.Random(semilla)
    temperatura = temperatura_inicial
    realizadas = 0

    for _ in range(iteraciones):
        vecinos = _generar_vecinos_auditoria(
            entrada,
            actual["variantes_auditadas"],
        )
        if not vecinos:
            break
        ids = generador.choice(vecinos)
        candidato = _evaluar_seleccion_auditoria(
            entrada,
            ids,
            "recocido_simulado",
        )
        if candidato is not None:
            diferencia = (
                candidato["reduccion_total"] - actual["reduccion_total"]
            )
            if diferencia >= 0 or generador.random() < math.exp(
                diferencia / temperatura
            ):
                actual = candidato
            if _calidad(candidato) < _calidad(mejor):
                mejor = candidato
        temperatura = max(temperatura * enfriamiento, 1e-12)
        realizadas += 1

    mejor["metodo"] = "recocido_simulado"
    mejor["registro"].append(
        f"Semilla {semilla}; iteraciones: {realizadas}; "
        "mejor solución conserva la calidad inicial o la mejora"
    )
    mejor["semilla"] = semilla
    mejor["iteraciones_ejecutadas"] = realizadas
    return mejor


def comparar_conjunto(
    entrada: Entrada,
    semilla: int = 42,
    iteraciones: int = 300,
) -> dict:
    metodos = [
        ("exacto", lambda: resolver_conjunto_exacta(entrada)),
        ("heuristico", lambda: resolver_conjunto_heuristica(entrada)),
        (
            "mejora_local",
            lambda: mejorar_conjunto_local(entrada, iteraciones=iteraciones),
        ),
        (
            "recocido_simulado",
            lambda: resolver_conjunto_recocido(
                entrada,
                semilla=semilla,
                iteraciones=iteraciones,
            ),
        ),
    ]
    resultados = {}
    tiempos = {}
    for nombre, ejecutar in metodos:
        inicio = perf_counter()
        resultados[nombre] = ejecutar()
        tiempos[nombre] = perf_counter() - inicio

    optimo = resultados["exacto"]["reduccion_total"]
    tabla = []
    for nombre, solucion in resultados.items():
        tabla.append(
            {
                "metodo": nombre,
                "reduccion_total": solucion["reduccion_total"],
                "duracion_total": solucion["duracion_total"],
                "costo_aceleracion": solucion["costo_aceleracion"],
                "costo_auditoria": solucion["costo_auditoria"],
                "costo_total": solucion["costo_total"],
                "perdida_reduccion_vs_exacto": (
                    optimo - solucion["reduccion_total"]
                ),
                "tiempo_segundos": tiempos[nombre],
                "exacta": solucion["exacta"],
            }
        )
    return {
        "presupuesto_conjunto": entrada.presupuesto_conjunto,
        "resultados": resultados,
        "tabla_comparativa": tabla,
        "semilla": semilla,
        "iteraciones_recocido": iteraciones,
    }
