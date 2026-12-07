"""Variante 2 (G3): un solo presupuesto B para auditar y acelerar.

Procedimiento exigido por la guía:

1. La cobertura de costo mínimo (DP exacta por máscaras) fija cuánto se gasta
   en auditar: ``C*``.
2. El resto, ``B - C*``, se entrega a la Mochila 0/1 de la Etapa 1.
3. Se lee la **última fila** de la tabla DP de la mochila, construida una sola
   vez con presupuesto ``B``: ``fila[b]`` es la mayor reducción con ``b`` de
   presupuesto de aceleración.
4. Si la cobertura la hace el voraz ponderado (costo ``Cv >= C*``), la
   reducción obtenida es ``fila[B - Cv]``. La pérdida es
   ``fila[B - C*] - fila[B - Cv]``.

Eficiencia: T = O(2^r m) (cobertura exacta) + O(min(g, r)(m + g) r) (voraz) +
O(n B) (tabla de la mochila) + O(n) (reconstrucciones).
"""

from __future__ import annotations

from dataclasses import replace
from typing import List, Optional, Tuple

from .cadena_dp import CadenaDP
from .cargador_validador import validar_cadena_entrada
from .cobertura import resolver_cobertura_exacta, voraz_cobertura
from .models import Entrada


class PresupuestoUnicoInvalidoError(ValueError):
    """La entrada o el presupuesto no permiten la variante de presupuesto único."""


def _reconstruir(
    tabla: List[List[int]],
    entrada: Entrada,
    presupuesto: int,
) -> List[str]:
    """Etapas aceleradas que logran ``tabla[n][presupuesto]``."""
    b = presupuesto
    elegidas: List[str] = []
    for i in range(len(entrada.etapas), 0, -1):
        if tabla[i][b] != tabla[i - 1][b]:
            etapa = entrada.etapas[i - 1]
            elegidas.append(etapa.id)
            b -= etapa.costo_aceleracion
    elegidas.reverse()
    return elegidas


def _aceleracion_con(
    fila: List[int],
    tabla: List[List[int]],
    entrada: Entrada,
    presupuesto_cobertura: int,
    presupuesto: int,
) -> dict:
    restante = presupuesto - presupuesto_cobertura
    etapas = _reconstruir(tabla, entrada, restante)
    reduccion = fila[restante]
    return {
        "costo_cobertura": presupuesto_cobertura,
        "presupuesto_para_aceleracion": restante,
        "indice_en_ultima_fila": restante,
        "reduccion_tiempo": reduccion,
        "duracion_total": sum(e.tiempo_ejecucion for e in entrada.etapas) - reduccion,
        "etapas_aceleradas": etapas,
    }


def _plan(entrada: Entrada, variantes, costo: int, etapas) -> dict:
    """Plan completo: qué se audita, qué se acelera y cuánto dura la cadena."""
    reduccion = sum(e.reduccion for e in entrada.etapas if e.id in etapas)
    return {
        "variantes_auditadas": sorted(variantes),
        "costo_auditoria": costo,
        "etapas_aceleradas": list(etapas),
        "costo_aceleracion": sum(
            e.costo_aceleracion for e in entrada.etapas if e.id in etapas
        ),
        "reduccion_tiempo": reduccion,
        "duracion_total": sum(e.tiempo_ejecucion for e in entrada.etapas) - reduccion,
    }


def _regla_1(entrada: Entrada, total: int, coberturas) -> dict:
    """Regla 1: intercambios sobre el plan armado mientras baje la duración.

    Se cambia una etapa acelerada por otra, o una interacción auditada por otra
    (sin perder categorías y sin repetir etapa auditada). Al cambiar una
    interacción, lo que sobra de B se vuelve a acelerar con la mochila.
    """
    por_id = {i.id: i for i in entrada.interacciones}
    etapas_id = [e.id for e in entrada.etapas]
    costo_etapa = {e.id: e.costo_aceleracion for e in entrada.etapas}
    tabla = CadenaDP(replace(entrada, presupuesto=total)).tabla_dp()

    def mejorar(cobertura) -> dict:
        auditadas = list(cobertura["variantes_auditadas"])
        costo = cobertura["costo_auditoria"]
        plan = _plan(entrada, auditadas, costo, _reconstruir(tabla, entrada, total - costo))
        cambios = []

        def vecinos():
            actuales = plan["etapas_aceleradas"]
            libre = total - plan["costo_auditoria"] - plan["costo_aceleracion"]
            for sale in actuales:
                for entra in etapas_id:
                    if entra not in actuales and costo_etapa[entra] <= libre + costo_etapa[sale]:
                        nuevas = [x for x in etapas_id if x == entra or (x in actuales and x != sale)]
                        yield f"etapa {sale} -> {entra}", _plan(
                            entrada, plan["variantes_auditadas"], plan["costo_auditoria"], nuevas
                        )
            for sale in plan["variantes_auditadas"]:
                resto = [x for x in plan["variantes_auditadas"] if x != sale]
                grupos = {por_id[x].grupo_exclusivo or x for x in resto}
                for entra in por_id.values():
                    if entra.id == sale or entra.id in resto or (entra.grupo_exclusivo or entra.id) in grupos:
                        continue
                    nuevas = resto + [entra.id]
                    if not entrada.categorias <= set().union(*(por_id[x].categorias for x in nuevas)):
                        continue
                    nuevo_costo = sum(por_id[x].costo_auditoria for x in nuevas)
                    if nuevo_costo <= total:
                        yield f"auditoria {sale} -> {entra.id}", _plan(
                            entrada, nuevas, nuevo_costo,
                            _reconstruir(tabla, entrada, total - nuevo_costo),
                        )

        while True:
            for cambio, candidato in vecinos():
                if candidato["duracion_total"] < plan["duracion_total"]:
                    cambios.append({
                        "cambio": cambio,
                        "duracion_antes": plan["duracion_total"],
                        "duracion_despues": candidato["duracion_total"],
                    })
                    plan = candidato
                    break
            else:
                return {**plan, "cambios_aceptados": cambios}

    mejorados = {nombre: mejorar(c) for nombre, c in coberturas.items()}
    elegido = min(mejorados, key=lambda k: mejorados[k]["duracion_total"])
    return {"planes": mejorados, "elegido": elegido, **mejorados[elegido]}


def _regla_2(entrada: Entrada, total: int, coberturas) -> dict:
    """Regla 2: dos costos de auditoría (exacto y voraz); gana la menor duración."""
    tabla = CadenaDP(replace(entrada, presupuesto=total)).tabla_dp()
    planes = {
        nombre: _plan(
            entrada, c["variantes_auditadas"], c["costo_auditoria"],
            _reconstruir(tabla, entrada, total - c["costo_auditoria"]),
        )
        for nombre, c in coberturas.items()
        if c["costo_auditoria"] <= total
    }
    elegido = min(planes, key=lambda k: planes[k]["duracion_total"])
    return {"planes": planes, "elegido": elegido, **planes[elegido]}


def _regla_3(entrada: Entrada, total: int, coberturas) -> dict:
    """Regla 3: cada mitad de las etapas se acelera con lo que sobra de B."""
    cobertura = coberturas["exacta"]
    costo = cobertura["costo_auditoria"]
    medio = len(entrada.etapas) // 2
    mitades = {
        "primera_mitad": entrada.etapas[:medio],
        "segunda_mitad": entrada.etapas[medio:],
    }
    planes = {}
    for nombre, etapas in mitades.items():
        parte = replace(entrada, etapas=etapas, presupuesto=total - costo)
        # Sin validar la cadena: la segunda mitad no empieza en la primera etapa.
        tabla = CadenaDP(replace(parte, formato="mitad")).tabla_dp()
        planes[nombre] = _plan(
            entrada, cobertura["variantes_auditadas"], costo,
            _reconstruir(tabla, parte, total - costo),
        )
    elegido = min(planes, key=lambda k: planes[k]["duracion_total"])
    return {"planes": planes, "elegido": elegido, **planes[elegido]}


def resolver_presupuesto_unico(
    entrada: Entrada,
    presupuesto: Optional[int] = None,
) -> dict:
    if entrada.formato != "G3":
        raise PresupuestoUnicoInvalidoError(
            "La variante de presupuesto único requiere una entrada G3"
        )
    validar_cadena_entrada(entrada)
    total = entrada.presupuesto_conjunto if presupuesto is None else presupuesto
    if total is None:
        raise PresupuestoUnicoInvalidoError(
            "La entrada no declara presupuesto_conjunto_aceleracion_y_auditoria; "
            "indica B con --presupuesto"
        )
    if isinstance(total, bool) or not isinstance(total, int) or total < 0:
        raise PresupuestoUnicoInvalidoError("El presupuesto B debe ser un entero >= 0")

    exacta = resolver_cobertura_exacta(entrada, ponderado=True)
    voraz = voraz_cobertura(entrada, ponderado=True)
    costo_exacto = exacta["costo_auditoria"]
    costo_voraz = voraz["costo_auditoria"]
    if costo_exacto > total:
        raise PresupuestoUnicoInvalidoError(
            f"La cobertura de costo mínimo ({costo_exacto}) excede B = {total}"
        )

    # Una sola tabla DP con presupuesto B; su última fila responde cualquier b <= B.
    entrada_b = replace(entrada, presupuesto=total)
    tabla = CadenaDP(entrada_b).tabla_dp()
    ultima_fila = tabla[-1]

    con_exacta = _aceleracion_con(ultima_fila, tabla, entrada_b, costo_exacto, total)
    if costo_voraz <= total:
        con_voraz = _aceleracion_con(ultima_fila, tabla, entrada_b, costo_voraz, total)
        perdida = con_exacta["reduccion_tiempo"] - con_voraz["reduccion_tiempo"]
        voraz_factible = True
    else:
        con_voraz = None
        perdida = con_exacta["reduccion_tiempo"]
        voraz_factible = False

    coberturas = {"exacta": exacta}
    if voraz_factible:
        coberturas["voraz"] = voraz

    return {
        "variante": "presupuesto_unico_auditoria_y_aceleracion",
        "presupuesto_B": total,
        "n": len(entrada.etapas),
        "r": len(entrada.categorias),
        "candidatas": len(entrada.interacciones),
        "cobertura_exacta": {
            "variantes_auditadas": exacta["variantes_auditadas"],
            "costo_auditoria": costo_exacto,
        },
        "cobertura_voraz": {
            "variantes_auditadas": voraz["variantes_auditadas"],
            "costo_auditoria": costo_voraz,
            "traza": voraz["traza"],
        },
        "ultima_fila_dp": ultima_fila,
        "con_cobertura_exacta": con_exacta,
        "con_cobertura_voraz": con_voraz,
        "voraz_factible": voraz_factible,
        "perdida_reduccion_por_voraz": perdida,
        "razon_costo_voraz_sobre_optimo": (
            costo_voraz / costo_exacto if costo_exacto else None
        ),
        "nota": (
            "La pérdida es fila[B - C*] - fila[B - Cv], leída en la última fila de "
            "la tabla DP de la mochila. Esta descomposición fija primero la "
            "cobertura de costo mínimo; el óptimo conjunto de la Etapa 3 puede "
            "diferir si conviene una cobertura más cara."
        ),
        "regla_1": _regla_1(entrada, total, coberturas),
        "regla_2": _regla_2(entrada, total, coberturas),
        "regla_3": _regla_3(entrada, total, coberturas),
    }
