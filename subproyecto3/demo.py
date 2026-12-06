from __future__ import annotations

import html
import json
from pathlib import Path
from typing import List

from .cadena_dp import CadenaDP
from .cargador_validador import cargar_entrada
from .cobertura import comparar_cobertura
from .models import Entrada
from .reporte_variantes import (
    CSS_EXTRA,
    calcular_extras,
    decidir_secciones,
    leer_perfil,
    render_dag,
    render_omitidas,
    render_presupuesto_unico,
    render_traza_voraz,
)


TAMANOS_EJEMPLO = (3, 10, 25)


def _crear_entrada(numero_etapas: int) -> dict:
    riesgos = [
        {
            "id": f"R{i:02}",
            "categoria": f"riesgo_{i:02}",
            "importancia": 1 + i % 5,
        }
        for i in range(1, 13)
    ]
    ids_riesgos = [riesgo["id"] for riesgo in riesgos]
    etapas = []
    for i in range(1, numero_etapas + 1):
        tiempo = 8 + (i * 7) % 12
        reduccion = 1 + (i * 5) % tiempo
        riesgos_completa = [
            ids_riesgos[(i * 4 + j) % len(ids_riesgos)]
            for j in range(4)
        ]
        etapas.append(
            {
                "id": f"E{i:02}",
                "duracion_normal": tiempo,
                "costo_aceleracion": 1 + (i * 3) % 8,
                "reduccion_tiempo_si_acelera": reduccion,
                "riesgos_cubiertos_auditoria_completa": riesgos_completa,
                "variaciones_auditoria": [
                    {
                        "id": "parcial",
                        "costo": 1 + i % 4,
                        "riesgos_cubiertos": riesgos_completa[:2],
                    },
                    {
                        "id": "completa",
                        "costo": 3 + i % 5,
                        "riesgos_cubiertos": riesgos_completa,
                    },
                ],
            }
        )

    costo_total = sum(etapa["costo_aceleracion"] for etapa in etapas)
    costo_auditoria_completa = sum(
        variante["costo"]
        for etapa in etapas
        for variante in etapa["variaciones_auditoria"]
        if variante["id"] == "completa"
    )
    presupuesto_aceleracion = max(1, round(costo_total * 0.42))
    return {
        "parametros": {
            "numero_etapas": numero_etapas,
            "presupuesto_aceleracion_B": presupuesto_aceleracion,
            "presupuesto_conjunto_aceleracion_y_auditoria": (
                presupuesto_aceleracion + costo_auditoria_completa
            ),
            "numero_categorias_riesgo": len(riesgos),
        },
        "flujo": [
            {"origen": etapas[i]["id"], "destino": etapas[i + 1]["id"]}
            for i in range(numero_etapas - 1)
        ],
        "categorias_riesgo": riesgos,
        "etapas": etapas,
    }


def _render_tabla_dp(tabla: List[List[int]], recorrido: List[dict]) -> str:
    presupuesto = len(tabla[0]) - 1
    encabezado = "".join(f"<th scope=\"col\">{b}</th>" for b in range(presupuesto + 1))
    estados = {(paso["fila"], paso["presupuesto"]): paso for paso in recorrido}
    filas = []
    for i, valores in enumerate(tabla):
        celdas = []
        for b, valor in enumerate(valores):
            paso = estados.get((i, b))
            if paso is None:
                celdas.append(f"<td>{valor}</td>")
                continue
            clase = {
                "acelerar": "path-accelerate",
                "no_acelerar": "path-skip",
                "inicio": "path-start",
            }[paso["decision"]]
            descripcion = paso.get("etapa", "Inicio del recorrido")
            celdas.append(
                f'<td class="{clase}" title="{html.escape(descripcion)}">{valor}</td>'
            )
        filas.append(f"<tr><th scope=\"row\">{i}</th>{''.join(celdas)}</tr>")
    return (
        "<div class=\"table-scroll\"><table class=\"dp-table\">"
        f"<thead><tr><th scope=\"col\">Etapas</th>{encabezado}</tr></thead>"
        f"<tbody>{''.join(filas)}</tbody></table></div>"
    )


def _crear_recorrido_dp(tabla: List[List[int]], entrada: Entrada) -> List[dict]:
    fila = len(entrada.etapas)
    presupuesto = entrada.presupuesto
    recorrido = []
    while fila > 0:
        etapa = entrada.etapas[fila - 1]
        if tabla[fila][presupuesto] != tabla[fila - 1][presupuesto]:
            decision = "acelerar"
            presupuesto_anterior = presupuesto - etapa.costo_aceleracion
        else:
            decision = "no_acelerar"
            presupuesto_anterior = presupuesto
        recorrido.append(
            {
                "fila": fila,
                "presupuesto": presupuesto,
                "decision": decision,
                "etapa": etapa.id,
                "presupuesto_anterior": presupuesto_anterior,
            }
        )
        presupuesto = presupuesto_anterior
        fila -= 1

    recorrido.append(
        {
            "fila": 0,
            "presupuesto": presupuesto,
            "decision": "inicio",
            "etapa": "Inicio",
            "presupuesto_anterior": presupuesto,
        }
    )
    return recorrido


def _crear_traza_dp_cobertura(
    entrada: Entrada,
    solucion: dict,
) -> List[dict]:
    ids_seleccionados = set(solucion["variantes_auditadas"])
    riesgos_acumulados = set()
    costo_acumulado = 0
    traza = []
    for interaccion in entrada.interacciones:
        if interaccion.id not in ids_seleccionados:
            continue
        riesgos_nuevos = interaccion.categorias - riesgos_acumulados
        costo_acumulado += interaccion.costo_auditoria or 0
        riesgos_acumulados.update(interaccion.categorias)
        traza.append(
            {
                "variante": interaccion.id,
                "costo": interaccion.costo_auditoria,
                "riesgos_nuevos": sorted(riesgos_nuevos),
                "costo_acumulado": costo_acumulado,
                "riesgos_acumulados": sorted(riesgos_acumulados),
            }
        )
    return traza


def _render_decisiones(recorrido: List[dict]) -> str:
    pasos = []
    for paso in reversed(recorrido[:-1]):
        decision = "Acelerar" if paso["decision"] == "acelerar" else "No acelerar"
        pasos.append(
            f"<li><strong>{decision} {html.escape(paso['etapa'])}</strong>: "
            f"presupuesto {paso['presupuesto']} → {paso['presupuesto_anterior']}</li>"
        )
    if not pasos:
        return "<p>No hay etapas que procesar.</p>"
    return f"<ol class=\"decisions\">{''.join(pasos)}</ol>"


def _render_cobertura(cobertura: dict, traza_dp: List[dict]) -> str:
    filas = []
    for nombre, etiqueta, tipo_objetivo in (
        ("no_ponderada", "No ponderada", "variantes"),
        ("ponderada", "Ponderada", "costo"),
    ):
        comparacion = cobertura[nombre]
        for campo, metodo in (
            ("exacta", "DP exacta por máscaras"),
            ("voraz", "Voraz"),
        ):
            solucion = comparacion[campo]
            variantes = ", ".join(solucion["variantes_auditadas"]) or "Ninguna"
            riesgos = ", ".join(solucion["riesgos_cubiertos"]) or "Ninguno"
            filas.append(
                "<tr>"
                f"<td>{etiqueta}</td>"
                f"<td>{metodo}</td>"
                f"<td>{solucion['objetivo']} {tipo_objetivo}</td>"
                f"<td>{html.escape(variantes)}</td>"
                f"<td>{html.escape(riesgos)}</td>"
                "</tr>"
            )

    filas_traza = []
    for paso in traza_dp:
        riesgos_nuevos = ", ".join(paso["riesgos_nuevos"]) or "Ninguno"
        riesgos_acumulados = ", ".join(paso["riesgos_acumulados"]) or "Ninguno"
        filas_traza.append(
            "<tr class=\"path-audit\">"
            f"<td>{html.escape(paso['variante'])}</td>"
            f"<td>{paso['costo']}</td>"
            f"<td>{html.escape(riesgos_nuevos)}</td>"
            f"<td>{paso['costo_acumulado']}</td>"
            f"<td>{html.escape(riesgos_acumulados)}</td>"
            "</tr>"
        )

    comparacion_ponderada = cobertura["ponderada"]
    return f"""
    <section class="audit-section">
      <h3>Cobertura de riesgos: ponderación y programación dinámica</h3>
      <p>La DP exacta por máscaras minimiza la cantidad de variantes o el costo
      ponderado, permitiendo como máximo una variante por etapa. Se compara
      cada resultado con el voraz.</p>
      <div class="table-scroll">
        <table class="coverage-table">
          <thead><tr><th>Objetivo</th><th>Método</th><th>Resultado</th>
          <th>Variantes elegidas</th><th>Riesgos cubiertos</th></tr></thead>
          <tbody>{''.join(filas)}</tbody>
        </table>
      </div>
      <p class="hint">Razón voraz/óptimo ponderada:
      {comparacion_ponderada['razon_aproximacion']:.4f};
      H(d) = {comparacion_ponderada['cota_armonica_h_d']:.4f}.
      {html.escape(comparacion_ponderada['observacion'])}</p>
      <details>
        <summary>Ver camino de la solución ponderada por DP</summary>
        <p class="hint">Las filas resaltadas reconstruyen las variantes
        seleccionadas por la solución exacta, con el costo y la cobertura
        acumulados.</p>
        <div class="table-scroll">
          <table class="coverage-table">
            <thead><tr><th>Variante</th><th>Costo</th><th>Riesgos nuevos</th>
            <th>Costo acumulado</th><th>Riesgos acumulados</th></tr></thead>
            <tbody>{''.join(filas_traza)}</tbody>
          </table>
        </div>
      </details>
    </section>
    """


def _render_aceleracion(resultado: dict) -> str:
    etapas = ", ".join(resultado["etapas_aceleradas"]) or "Ninguna"
    return f"""
    <section class="audit-section">
      <h3>Aceleración de la cadena: mochila 0/1 (Etapa 1)</h3>
      <dl class="metrics">
        <div><dt>Costo usado</dt><dd>{resultado['costo_aceleracion']}</dd></div>
        <div><dt>Reducción máxima</dt><dd>{resultado['reduccion_maxima']}</dd></div>
        <div><dt>Duración total</dt><dd>{resultado['duracion_total']}</dd></div>
      </dl>
      <p><strong>Etapas aceleradas:</strong> {html.escape(etapas)}</p>
      <details>
        <summary>Ver decisiones de la reconstrucción</summary>
        <p class="hint">Se recorre la tabla desde la última etapa y el presupuesto máximo hacia la fila cero.</p>
        {_render_decisiones(resultado['recorrido_dp'])}
      </details>
      <details>
        <summary>Ver tabla completa de programación dinámica</summary>
        <p class="hint">Cada celda indica la mejor reducción posible con las primeras etapas y ese presupuesto. Las celdas resaltadas muestran el camino seguido al reconstruir la respuesta.</p>
        <p class="legend"><span class="legend-accelerate">●</span> Etapa acelerada
        <span class="legend-skip">●</span> Etapa no acelerada
        <span class="legend-start">●</span> Inicio del recorrido</p>
        {_render_tabla_dp(resultado['tabla_dp'], resultado['recorrido_dp'])}
      </details>
    </section>
    """


def _texto_presupuesto(valor) -> str:
    return "No declarado" if valor is None else str(valor)


def _render_tarjeta(resultado: dict) -> str:
    secciones = resultado.get("secciones", ["aceleracion_cadena", "cobertura"])
    partes = []
    if "aceleracion_cadena" in secciones:
        partes.append(_render_aceleracion(resultado))
    if "cobertura" in secciones:
        partes.append(
            _render_cobertura(
                resultado["cobertura_auditoria"],
                resultado["traza_dp_cobertura_ponderada"],
            )
        )
        partes.append(render_traza_voraz(resultado["cobertura_auditoria"]["ponderada"]))
    if "presupuesto_unico" in secciones:
        partes.append(render_presupuesto_unico(resultado["presupuesto_unico"]))
    if "dag" in secciones:
        partes.append(render_dag(resultado["dag"]))

    variante = resultado.get("variante_monitor")
    etiqueta_variante = f" · variante «{html.escape(variante)}»" if variante else ""
    categorias = resultado.get("numero_categorias_riesgo")
    if categorias is None:
        etiqueta_riesgos = ""
    else:
        sufijo = "categoría" if categorias == 1 else "categorías"
        etiqueta_riesgos = f" · {categorias} {sufijo} de riesgo"
    omitidas = render_omitidas(resultado.get("omitidas", {}))
    return f"""
            <section class="card">
              <p class="eyebrow">{resultado['numero_etapas']} etapas{etiqueta_riesgos}{etiqueta_variante}</p>
              <h2>{html.escape(resultado['nombre'])}</h2>
              <dl class="metrics">
                <div><dt>Presupuesto aceleración</dt><dd>{_texto_presupuesto(resultado['presupuesto_aceleracion'])}</dd></div>
                <div><dt>Presupuesto conjunto</dt><dd>{_texto_presupuesto(resultado['presupuesto_conjunto'])}</dd></div>
              </dl>
              {omitidas}
              {''.join(partes)}
              <p class="files">Archivos: <code>{html.escape(resultado['archivo_entrada'])}</code> ·
              <code>{html.escape(resultado['archivo_salida'])}</code></p>
            </section>
            """


def _render_reporte(
    resultados: List[dict],
    comando_generador: str = "generar-ejemplos",
) -> str:
    tarjetas = [_render_tarjeta(resultado) for resultado in resultados]

    documento = f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Resultados de aceleración, auditoría y flujos DAG</title>
  <style>
    :root {{ color-scheme: light; font-family: system-ui, Segoe UI, sans-serif; color: #172033; background: #f3f6fb; }}
    body {{ margin: 0; }}
    header {{ padding: 2rem max(1rem, calc((100% - 1100px) / 2)); background: #14213d; color: white; }}
    header p {{ max-width: 720px; line-height: 1.6; color: #dce5f6; }}
    main {{ max-width: 1100px; margin: 1.5rem auto; padding: 0 1rem 2rem; }}
    .card {{ background: white; border: 1px solid #dfe5ef; border-radius: 12px; margin: 1rem 0; padding: 1.25rem; box-shadow: 0 3px 12px #1720330b; }}
    h1 {{ margin: 0; font-size: clamp(1.6rem, 3vw, 2.2rem); }}
    h2 {{ margin: .25rem 0 1rem; }}
    .eyebrow {{ color: #4263a0; text-transform: uppercase; letter-spacing: .08em; font-size: .78rem; font-weight: 700; }}
    .metrics {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: .75rem; }}
    .metrics div {{ background: #f3f6fb; border-radius: 8px; padding: .8rem; }}
    dt {{ font-size: .85rem; color: #53627a; }} dd {{ margin: .25rem 0 0; font-size: 1.35rem; font-weight: 700; }}
    details {{ margin-top: 1rem; }} summary {{ cursor: pointer; color: #234a8a; font-weight: 650; }}
    .hint, .files {{ color: #53627a; font-size: .9rem; }}
    code {{ background: #eef2f8; padding: .15rem .35rem; border-radius: 4px; }}
    .table-scroll {{ overflow-x: auto; }}
    table {{ border-collapse: collapse; font-size: .82rem; }}
    th, td {{ border: 1px solid #dfe5ef; padding: .35rem .5rem; text-align: right; }}
    thead th, tbody th {{ background: #eef2f8; }}
    td.path-accelerate {{ background: #b7efce; color: #104c2b; font-weight: 800; outline: 2px solid #21834a; outline-offset: -2px; }}
    td.path-skip {{ background: #ffedaa; color: #594500; font-weight: 800; outline: 2px solid #c18a00; outline-offset: -2px; }}
    td.path-start {{ background: #cfe0ff; color: #183c78; font-weight: 800; outline: 2px solid #4875c1; outline-offset: -2px; }}
    .legend {{ display: flex; flex-wrap: wrap; gap: 1rem; font-size: .9rem; }}
    .legend-accelerate {{ color: #21834a; }} .legend-skip {{ color: #b77c00; }} .legend-start {{ color: #4875c1; }}
    .decisions {{ line-height: 1.8; }}
    .audit-section {{ margin-top: 1.5rem; padding-top: .5rem; border-top: 1px solid #dfe5ef; }}
    .coverage-table {{ width: 100%; }}
    .coverage-table td {{ text-align: left; vertical-align: top; }}
    .coverage-table td.path-audit {{ background: #d7f4e3; color: #104c2b; font-weight: 650; }}
    {CSS_EXTRA}
    footer {{ max-width: 1100px; margin: 0 auto; padding: 0 1rem 2rem; color: #53627a; font-size: .9rem; }}
  </style>
</head>
<body>
  <header>
    <h1>Resultados: aceleración, auditoría y flujos DAG</h1>
    <p>El informe presenta, según lo que cada archivo declara: la programación dinámica de aceleración, la cobertura de riesgos no ponderada y ponderada con la traza del voraz, el reparto de un solo presupuesto entre auditoría y aceleración, y la ruta crítica de un flujo paralelo con su heurística y su óptimo. Las secciones que no aplican a un archivo se omiten y se indica el motivo.</p>
  </header>
  <main>{''.join(tarjetas)}</main>
  <footer>Generado por <code>py -3 -m subproyecto3 {html.escape(comando_generador)}</code>. Los resultados detallados también están en los archivos JSON asociados.</footer>
</body>
</html>
"""
    return "\n".join(line.rstrip() for line in documento.splitlines()) + "\n"


def _calcular_resultado(
    entrada: Entrada,
    nombre_entrada: str,
    nombre_salida: str,
    perfil: dict | None = None,
) -> dict:
    perfil = perfil or {}
    secciones, omitidas = decidir_secciones(entrada, perfil)
    declara_aceleracion = perfil.get("declara_aceleracion", True)
    resultado = {
        "entrada": nombre_entrada,
        "archivo_salida": nombre_salida,
        "formato_entrada": entrada.formato,
        "variante_monitor": perfil.get("variante"),
        "presupuesto_aceleracion": entrada.presupuesto if declara_aceleracion else None,
        "presupuesto_conjunto": entrada.presupuesto_conjunto,
        "numero_etapas": len(entrada.etapas),
        "numero_categorias_riesgo": len(entrada.categorias),
        "flujo": [
            {"origen": origen, "destino": destino}
            for origen, destino in entrada.precedencias
        ],
        "secciones": secciones,
        "omitidas": omitidas,
    }

    if "aceleracion_cadena" in secciones:
        solver = CadenaDP(entrada)
        tabla = solver.tabla_dp()
        aceleradas, reduccion, fila_final = solver.reconstruir(tabla)
        aceleradas_set = set(aceleradas)
        costo = sum(
            etapa.costo_aceleracion
            for etapa in entrada.etapas
            if etapa.id in aceleradas_set
        )
        resultado.update(
            {
                "metodo": "programacion_dinamica_0_1",
                "exacta": True,
                "costo_aceleracion": costo,
                "etapas_aceleradas": aceleradas,
                "reduccion_maxima": reduccion,
                "duracion_total": solver.duracion_total(aceleradas),
                "fila_final": fila_final,
                "tabla_dp": tabla,
                "recorrido_dp": _crear_recorrido_dp(tabla, entrada),
            }
        )

    if "cobertura" in secciones:
        cobertura = {
            "no_ponderada": comparar_cobertura(entrada),
            "ponderada": comparar_cobertura(entrada, ponderado=True),
        }
        resultado["cobertura_auditoria"] = cobertura
        resultado["traza_dp_cobertura_ponderada"] = _crear_traza_dp_cobertura(
            entrada,
            cobertura["ponderada"]["exacta"],
        )

    resultado.update(calcular_extras(entrada, secciones))
    return resultado


def generar_ejemplos(directorio_salida: str | Path) -> List[Path]:
    salida = Path(directorio_salida)
    salida.mkdir(parents=True, exist_ok=True)
    resultados: List[dict] = []
    archivos: List[Path] = []

    for numero_etapas in TAMANOS_EJEMPLO:
        nombre = f"ejemplo_{numero_etapas:02}_etapas"
        archivo_entrada = salida / f"{nombre}.json"
        archivo_resultado = salida / f"resultado_{numero_etapas:02}_etapas.json"
        entrada_json = _crear_entrada(numero_etapas)
        archivo_entrada.write_text(
            json.dumps(entrada_json, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        entrada = cargar_entrada(str(archivo_entrada))
        resultado = _calcular_resultado(
            entrada,
            archivo_entrada.name,
            archivo_resultado.name,
        )
        archivo_resultado.write_text(
            json.dumps(resultado, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        resultados.append(
            {
                **resultado,
                "nombre": nombre,
                "numero_etapas": numero_etapas,
                "archivo_entrada": archivo_entrada.name,
            }
        )
        archivos.extend((archivo_entrada, archivo_resultado))

    reporte = salida / "informe.html"
    reporte.write_text(_render_reporte(resultados), encoding="utf-8")
    archivos.append(reporte)
    return archivos


def generar_informe(
    archivo_entrada: str | Path,
    directorio_salida: str | Path,
) -> List[Path]:
    entrada_path = Path(archivo_entrada)
    salida = Path(directorio_salida)
    salida.mkdir(parents=True, exist_ok=True)
    entrada = cargar_entrada(
        str(entrada_path),
        require_auditoria_costo=True,
    )
    archivo_resultado = salida / f"resultado_{entrada_path.stem}.json"
    resultado = _calcular_resultado(
        entrada,
        entrada_path.name,
        archivo_resultado.name,
        leer_perfil(entrada_path),
    )
    archivo_resultado.write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    tarjeta = {
        **resultado,
        "nombre": entrada_path.stem,
        "numero_etapas": len(entrada.etapas),
        "archivo_entrada": entrada_path.name,
    }
    archivo_reporte = salida / "informe.html"
    archivo_reporte.write_text(
        _render_reporte([tarjeta], comando_generador="generar-informe"),
        encoding="utf-8",
    )
    return [archivo_resultado, archivo_reporte]
