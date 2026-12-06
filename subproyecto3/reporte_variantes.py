"""Secciones del informe HTML de la segunda entrega (G3): V1, V2 y V3.

``demo.py`` arma el informe; este módulo decide qué secciones corresponden a cada
entrada, calcula las que no existían en la primera entrega y las dibuja.

Qué secciones se muestran
-------------------------
Los archivos del monitor declaran su variante en ``parametros.variante``:

========================  =====================================================
``auditoria_ponderada``   cobertura ponderada con la traza del voraz (V1)
``presupuesto_conjunto``  un solo presupuesto B (V2) y la cobertura que usa
``paralelo_sin_cruce``    ruta crítica, heurística y exacto sobre el DAG (V3)
========================  =====================================================

Si el archivo no declara variante (la entrada G3 de 20 etapas, los ejemplos
generados o el formato legado) se muestra todo lo que se pueda calcular con sus
datos. Una sección que no aplica se omite y el informe dice por qué; nunca se
muestran números de una lectura que el archivo no pidió (por ejemplo, el
presupuesto conjunto de V2 como si fuera solo de aceleración).
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .cargador_validador import EntradaInvalidaError, validar_cadena_entrada
from .cobertura import CoberturaInvalidaError
from .dag import (
    DagInvalidoError,
    LimiteDagExactoError,
    duracion_ruta_critica,
    resolver_dag_exacta,
    resolver_dag_heuristica,
)
from .models import Entrada
from .presupuesto_unico import (
    PresupuestoUnicoInvalidoError,
    resolver_presupuesto_unico,
)

ETIQUETAS = {
    "aceleracion_cadena": "Aceleración de la cadena (Etapa 1)",
    "cobertura": "Cobertura de riesgos (V1)",
    "presupuesto_unico": "Un solo presupuesto B (V2)",
    "dag": "Flujo paralelo sin cruce (V3)",
}
ORDEN = ("aceleracion_cadena", "cobertura", "presupuesto_unico", "dag")
FOCO_POR_VARIANTE = {
    "auditoria_ponderada": ("cobertura",),
    "presupuesto_conjunto": ("cobertura", "presupuesto_unico"),
    "paralelo_sin_cruce": ("dag",),
}

CSS_EXTRA = """
    .coverage-table thead th { text-align: left; }
    .note { background: #fff7e0; border-left: 4px solid #c18a00; border-radius: 6px; padding: .6rem .85rem; margin: 1rem 0; font-size: .9rem; color: #4a3a00; }
    .note ul { margin: .35rem 0 0; padding-left: 1.2rem; }
    .metrics.compact { margin: .75rem 0; }
    .rule { color: #35435c; font-size: .92rem; line-height: 1.55; }
    td.hl-exact { background: #b7efce; color: #104c2b; font-weight: 800; outline: 2px solid #21834a; outline-offset: -2px; }
    td.hl-greedy { background: #ffedaa; color: #594500; font-weight: 800; outline: 2px solid #c18a00; outline-offset: -2px; }
    td.hl-both { background: #cfe0ff; color: #183c78; font-weight: 800; outline: 2px solid #4875c1; outline-offset: -2px; }
    .good { color: #104c2b; font-weight: 700; } .bad { color: #8a1c1c; font-weight: 700; }
"""


# ----------------------------------------------------------------- perfil
def leer_perfil(ruta: str | Path) -> dict:
    """Variante declarada y presupuestos presentes, leídos del JSON ya validado.

    ``Entrada.presupuesto`` toma el presupuesto conjunto cuando falta el de
    aceleración, así que la entrada cargada no permite distinguir los dos casos.
    """
    try:
        payload = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    parametros = payload.get("parametros") if isinstance(payload, dict) else None
    if not isinstance(parametros, dict):
        return {}
    variante = parametros.get("variante")
    return {
        "variante": variante if isinstance(variante, str) else None,
        "declara_aceleracion": parametros.get("presupuesto_aceleracion_B") is not None,
    }


def decidir_secciones(entrada: Entrada, perfil: Optional[dict]) -> Tuple[List[str], Dict[str, str]]:
    """Secciones que se muestran y, para las demás, el motivo de la omisión."""
    perfil = perfil or {}
    variante = perfil.get("variante")
    declara_aceleracion = perfil.get("declara_aceleracion", True)
    foco = FOCO_POR_VARIANTE.get(variante)

    try:
        validar_cadena_entrada(entrada)
        motivo_cadena: Optional[str] = None
    except EntradaInvalidaError:
        motivo_cadena = "el flujo no es una cadena lineal (usa la sección del flujo paralelo)"

    def motivo(seccion: str) -> Optional[str]:
        if foco is not None and seccion not in foco:
            return f"no forma parte de la variante «{variante}»"
        if seccion == "aceleracion_cadena":
            if not declara_aceleracion:
                return "el archivo no declara presupuesto_aceleracion_B (el único B se reparte en la sección V2)"
            if entrada.presupuesto == 0:
                return "el presupuesto de aceleración es 0: no hay nada que optimizar"
            return motivo_cadena
        if seccion == "presupuesto_unico":
            if entrada.presupuesto_conjunto is None:
                return "el archivo no declara el presupuesto conjunto de aceleración y auditoría"
            return motivo_cadena
        if seccion == "dag":
            if not declara_aceleracion:
                return "el archivo no declara presupuesto_aceleracion_B"
            if foco is None and entrada.presupuesto == 0:
                return "el presupuesto de aceleración es 0: no hay nada que optimizar"
        return None

    secciones: List[str] = []
    omitidas: Dict[str, str] = {}
    for seccion in ORDEN:
        razon = motivo(seccion)
        if razon is None:
            secciones.append(seccion)
        else:
            omitidas[seccion] = razon
    return secciones, omitidas


# --------------------------------------------------------------- cálculo
def _calcular_dag(entrada: Entrada, max_etapas: int = 15) -> dict:
    try:
        base = duracion_ruta_critica(entrada)
        heuristico = resolver_dag_heuristica(entrada)
    except DagInvalidoError as exc:
        return {"error": str(exc)}
    exacto = None
    aviso = None
    try:
        exacto = resolver_dag_exacta(entrada, max_etapas)
    except LimiteDagExactoError as exc:
        aviso = str(exc)
    except DagInvalidoError as exc:
        return {"error": str(exc)}
    perdida = None
    if exacto is not None:
        perdida = exacto["reduccion_ruta_critica"] - heuristico["reduccion_ruta_critica"]
    return {
        "base": base,
        "heuristico": heuristico,
        "exacto": exacto,
        "aviso_exacto": aviso,
        "perdida_heuristica": perdida,
    }


def calcular_extras(entrada: Entrada, secciones: Sequence[str]) -> dict:
    """V2 y V3, solo si la sección se va a mostrar."""
    extras: dict = {}
    if "presupuesto_unico" in secciones:
        try:
            extras["presupuesto_unico"] = resolver_presupuesto_unico(entrada)
        except (
            PresupuestoUnicoInvalidoError,
            CoberturaInvalidaError,
            EntradaInvalidaError,
        ) as exc:
            extras["presupuesto_unico"] = {"error": str(exc)}
    if "dag" in secciones:
        extras["dag"] = _calcular_dag(entrada)
    return extras


# --------------------------------------------------------------- dibujo
def _esc(valor: object) -> str:
    return html.escape(str(valor))


def _lista(elementos: Sequence[object], vacio: str = "Ninguna") -> str:
    return _esc(", ".join(str(e) for e in elementos) or vacio)


def _tabla(encabezados: Sequence[str], filas: Sequence[Sequence[str]]) -> str:
    """Las celdas ya vienen escapadas (pueden llevar etiquetas propias)."""
    cabecera = "".join(f"<th>{_esc(h)}</th>" for h in encabezados)
    cuerpo = "".join(
        "<tr>" + "".join(f"<td>{celda}</td>" for celda in fila) + "</tr>"
        for fila in filas
    )
    return (
        '<div class="table-scroll"><table class="coverage-table">'
        f"<thead><tr>{cabecera}</tr></thead><tbody>{cuerpo}</tbody></table></div>"
    )


def _metricas(pares: Sequence[Tuple[str, object]]) -> str:
    items = "".join(
        f"<div><dt>{_esc(nombre)}</dt><dd>{_esc(valor)}</dd></div>" for nombre, valor in pares
    )
    return f'<dl class="metrics compact">{items}</dl>'


def _aviso(texto: str) -> str:
    return f'<p class="note">{_esc(texto)}</p>'


def render_omitidas(omitidas: Dict[str, str]) -> str:
    if not omitidas:
        return ""
    items = "".join(
        f"<li><strong>{_esc(ETIQUETAS[s])}:</strong> {_esc(m)}.</li>"
        for s, m in omitidas.items()
    )
    return (
        '<div class="note"><strong>Secciones que no aplican a este archivo</strong>'
        f"<ul>{items}</ul></div>"
    )


def render_traza_voraz(comparacion: dict) -> str:
    """V1: traza del voraz ponderado y cota H(d)."""
    voraz = comparacion["voraz"]
    exacta = comparacion["exacta"]
    filas = []
    for paso in voraz["traza"]:
        siguientes = "; ".join(
            f"{s['candidata']} ({s['riesgos_nuevos']} nuevos, costo {s['costo']})"
            for s in paso["siguientes_mejores_candidatas"]
        )
        razon = paso["razon_costo_por_riesgo_nuevo"]
        filas.append(
            [
                str(paso["paso"]),
                f"<strong>{_esc(paso['elegida'])}</strong>",
                str(paso["costo"]),
                _lista(paso["riesgos_nuevos"]),
                "—" if razon is None else f"{razon:.4f}",
                str(paso["costo_acumulado"]),
                _lista(paso["riesgos_pendientes"], "Ninguno"),
                _esc(siguientes or "—"),
            ]
        )
    cumple = comparacion["cumple_cota_armonica_medida"]
    garantia = comparacion["garantia_teorica_h_d_aplicable"]
    estado = '<span class="good">sí</span>' if cumple else '<span class="bad">no</span>'
    garantia_txt = (
        "aplicable (cada etapa aporta una sola candidata)"
        if garantia
        else "no demostrada (hay variantes exclusivas por etapa); H(d) se reporta como comparación"
    )
    return f"""
    <section class="audit-section">
      <h3>Traza del voraz ponderado (V1)</h3>
      <p class="rule">En cada paso se elige la candidata con menor
      <em>costo / riesgos nuevos</em>; si dos empatan, la de identificador menor
      en orden lexicográfico. Costo del voraz: <strong>{voraz['costo_auditoria']}</strong>;
      costo mínimo (DP exacta): <strong>{exacta['costo_auditoria']}</strong>.</p>
      {_tabla(
          ["Paso", "Elegida", "Costo", "Riesgos nuevos", "Costo / nuevos",
           "Costo acumulado", "Pendientes", "Siguientes mejores"],
          filas,
      )}
      <p class="hint">d = {comparacion['d_max']} (mayor cantidad de riesgos que cubre una
      candidata), H(d) = {comparacion['cota_armonica_h_d']:.4f}; razón voraz/óptimo =
      {comparacion['razon_aproximacion']:.4f} ≤ H(d): {estado}. Garantía teórica de
      Chvátal: {_esc(garantia_txt)}.</p>
    </section>
    """


def render_presupuesto_unico(resultado: dict) -> str:
    """V2: cobertura mínima, resto para la mochila y última fila de la DP."""
    titulo = "<h3>Un solo presupuesto B para auditar y acelerar (V2)</h3>"
    if "error" in resultado:
        return (
            f'<section class="audit-section">{titulo}'
            f"{_aviso('No se pudo calcular: ' + resultado['error'])}</section>"
        )
    total = resultado["presupuesto_B"]
    exacta = resultado["con_cobertura_exacta"]
    voraz = resultado["con_cobertura_voraz"]
    c_exacto = resultado["cobertura_exacta"]["costo_auditoria"]
    c_voraz = resultado["cobertura_voraz"]["costo_auditoria"]
    fila_dp = resultado["ultima_fila_dp"]

    pares = [
        ("Presupuesto B", total),
        ("C* (cobertura mínima)", c_exacto),
        ("Cv (cobertura voraz)", c_voraz),
        ("Reducción con C*", exacta["reduccion_tiempo"]),
        ("Reducción con Cv", voraz["reduccion_tiempo"] if voraz else "No cabe"),
        ("Pérdida por el voraz", resultado["perdida_reduccion_por_voraz"]),
    ]

    def fila(nombre: str, cobertura: dict, aceleracion: Optional[dict]) -> List[str]:
        variantes = _lista(cobertura["variantes_auditadas"])
        if aceleracion is None:
            return [nombre, variantes, str(cobertura["costo_auditoria"]),
                    "—", "—", "—", "El plan voraz no cabe en B"]
        return [
            nombre,
            variantes,
            str(aceleracion["costo_cobertura"]),
            f"{total} − {aceleracion['costo_cobertura']} = {aceleracion['presupuesto_para_aceleracion']}",
            f"F[{aceleracion['indice_en_ultima_fila']}] = {aceleracion['reduccion_tiempo']}",
            str(aceleracion["duracion_total"]),
            _lista(aceleracion["etapas_aceleradas"]),
        ]

    comparacion = _tabla(
        ["Cobertura", "Variantes auditadas", "Costo C", "Queda para acelerar (B − C)",
         "Lectura de la última fila", "Duración total", "Etapas aceleradas"],
        [
            fila("Mínima (exacta)", resultado["cobertura_exacta"], exacta),
            fila("Voraz", resultado["cobertura_voraz"], voraz),
        ],
    )

    i_exacta = exacta["indice_en_ultima_fila"]
    i_voraz = voraz["indice_en_ultima_fila"] if voraz else None
    encabezado = "".join(f'<th scope="col">{b}</th>' for b in range(len(fila_dp)))
    celdas = []
    for b, valor in enumerate(fila_dp):
        if b == i_exacta and b == i_voraz:
            celdas.append(f'<td class="hl-both" title="B − C* = B − Cv">{valor}</td>')
        elif b == i_exacta:
            celdas.append(f'<td class="hl-exact" title="B − C* = {b}">{valor}</td>')
        elif b == i_voraz:
            celdas.append(f'<td class="hl-greedy" title="B − Cv = {b}">{valor}</td>')
        else:
            celdas.append(f"<td>{valor}</td>")
    tabla_fila = (
        '<div class="table-scroll"><table class="dp-table">'
        f'<thead><tr><th scope="col">b</th>{encabezado}</tr></thead>'
        f'<tbody><tr><th scope="row">F[b]</th>{"".join(celdas)}</tr></tbody></table></div>'
    )
    aviso_voraz = "" if voraz else _aviso(
        f"El voraz cuesta {c_voraz} y B = {total}: su plan no cabe, así que la pérdida "
        f"es la reducción completa F[B − C*] = {exacta['reduccion_tiempo']}."
    )
    return f"""
    <section class="audit-section">
      {titulo}
      <p class="rule">Primero se paga la cobertura de costo mínimo, <strong>C*</strong>; el resto,
      <strong>B − C*</strong>, es el presupuesto de la mochila 0/1. La tabla de la mochila se
      construye <em>una sola vez</em> con presupuesto B y su última fila <strong>F[b]</strong>
      da la mayor reducción de tiempo con <em>b</em> de presupuesto de aceleración. Las dos
      coberturas se leen en esa misma fila: la pérdida del voraz es
      <strong>F[B − C*] − F[B − Cv]</strong>.</p>
      {_metricas(pares)}
      {aviso_voraz}
      {comparacion}
      <details open>
        <summary>Ver la última fila de la tabla DP</summary>
        <p class="legend"><span class="legend-accelerate">●</span> F[B − C*]
        <span class="legend-skip">●</span> F[B − Cv]
        <span class="legend-start">●</span> ambas coinciden</p>
        {tabla_fila}
      </details>
      <p class="hint">{_esc(resultado['nota'])}</p>
    </section>
    """


def _razon(valor: Optional[float]) -> str:
    """d/c con dos decimales; una etapa de costo 0 no tiene razón finita."""
    return "∞ (costo 0)" if valor is None else f"{valor:.2f}"


def _fila_dag(nombre: str, r: dict) -> List[str]:
    return [
        nombre,
        _lista(r["etapas_aceleradas"]),
        str(r["costo_aceleracion"]),
        str(r["presupuesto_restante"]),
        f"<strong>{r['duracion_ruta_critica']}</strong>",
        str(r["reduccion_ruta_critica"]),
        _esc(" → ".join(r["ruta_critica"])),
    ]


def render_dag(resultado: dict) -> str:
    """V3: ruta crítica, heurística (con traza) y óptimo exacto."""
    titulo = "<h3>Flujo paralelo sin cruce: ruta crítica y aceleración (V3)</h3>"
    if "error" in resultado:
        return (
            f'<section class="audit-section">{titulo}'
            f"{_aviso('No se pudo calcular: ' + resultado['error'])}</section>"
        )
    heuristico = resultado["heuristico"]
    exacto = resultado["exacto"]
    base = resultado["base"]
    pares = [
        ("Etapas", heuristico["n"]),
        ("Aristas", heuristico["m"]),
        ("Presupuesto B", heuristico["presupuesto_aceleracion"]),
        ("Duración sin acelerar", heuristico["duracion_base"]),
    ]
    filas = []
    if exacto is not None:
        filas.append(_fila_dag("Exacto", exacto))
    filas.append(_fila_dag("Heurística", heuristico))
    tabla = _tabla(
        ["Método", "Etapas aceleradas", "Costo", "Sobra del presupuesto", "Duración",
         "Reducción", "Ruta crítica final"],
        filas,
    )

    if exacto is None:
        lectura = _aviso(
            f"{resultado['aviso_exacto']}. Se muestra solo la heurística; "
            "con --max-etapas más alto el exacto enumera hasta 2^n subconjuntos."
        )
    else:
        perdida = resultado["perdida_heuristica"]
        if perdida == 0:
            texto = '<span class="good">La heurística alcanza el óptimo</span> en esta instancia.'
        else:
            texto = (
                f'<span class="bad">La heurística pierde {perdida} unidades de reducción</span> '
                f"respecto del óptimo ({heuristico['duracion_ruta_critica']} frente a "
                f"{exacto['duracion_ruta_critica']} de duración)."
            )
        if exacto["metodo"] == "exacto_cadena_mochila":
            texto += (
                " El flujo es una cadena: el exacto es la mochila 0/1 de la Etapa 1 "
                f"(coincide con ella: {'sí' if exacto.get('coincide_con_mochila_etapa1') else 'no'})."
            )
        lectura = f'<p class="rule">{texto}</p>'

    filas_traza = []
    for paso in heuristico["traza"]:
        elegibles = "; ".join(
            f"{e['etapa']} (d={e['reduccion']}, c={e['costo']}, d/c={_razon(e['razon'])})"
            for e in paso["elegibles"]
        )
        filas_traza.append(
            [
                str(paso["paso"]),
                _esc(" → ".join(paso["ruta_critica"])),
                str(paso["duracion_antes"]),
                _esc(elegibles or "—"),
                f"<strong>{_esc(paso['elegida'])}</strong>",
                str(paso["costo_acumulado"]),
                str(paso["duracion_despues"]),
            ]
        )
    if filas_traza:
        traza = _tabla(
            ["Paso", "Ruta crítica", "Duración antes", "Etapas elegibles de la ruta",
             "Elegida", "Costo acumulado", "Duración después"],
            filas_traza,
        )
    else:
        traza = "<p>La heurística no aceleró ninguna etapa: ninguna de la ruta crítica cabe en B.</p>"

    return f"""
    <section class="audit-section">
      {titulo}
      <p class="rule">La duración del flujo es la ruta más larga, calculada en
      orden topológico en O(n + m). Ruta crítica sin acelerar:
      <strong>{_esc(' → '.join(base['ruta_critica']))}</strong> ({base['duracion_ruta_critica']}).
      Si hay varias rutas críticas se toma la lexicográficamente menor.</p>
      {_metricas(pares)}
      {tabla}
      {lectura}
      <details open>
        <summary>Traza de la heurística</summary>
        <p class="rule">En cada paso se acelera, entre las etapas de la ruta crítica actual que
        aún no están aceleradas, reducen tiempo y caben en lo que queda del presupuesto, la de
        mayor razón d/c (las de costo 0 van primero); si empatan, la de mayor d y luego la de
        menor índice. Después se recalcula la ruta crítica.</p>
        {traza}
      </details>
    </section>
    """
