# 05. Plan de pruebas

Las pruebas usan el formato G3 definido en `01-entrada-datos.md`. La instancia
principal es `entrada_G3_mochila_20_nodos_ejemplo.json`. El formato plano
anterior se prueba solo para garantizar compatibilidad del cargador.

## 1. Estrategia

1. **Unitarias:** normalización de campos, derivación de reducciones y
   validaciones de G3.
2. **Contra referencia:** DP frente a fuerza bruta para entradas pequeñas.
3. **Propiedades:** factibilidad del costo, duración calculada y reconstrucción.
4. **Integración:** interfaz CLI, archivos JSON y generación de informe.

## 2. Validación de entrada (RF-02)

| Caso | Entrada G3 alterada | Error esperado |
|---|---|---|
| V-01 | Presupuesto de aceleración negativo | Campo de presupuesto y entero no negativo |
| V-02 | `numero_etapas` no coincide con `etapas` | Inconsistencia de cantidad |
| V-03 | ID de dos etapas repetido | ID duplicado |
| V-04 | Reducción mayor que `duracion_normal` | Reducción fuera de rango |
| V-05 | Flujo con destino inexistente o arista fuera de orden | Flujo inválido para cadena |
| V-06 | `numero_categorias_riesgo` no coincide con la lista | Inconsistencia de cantidad |
| V-07 | Variante referencia riesgo no declarado | Riesgo desconocido |
| V-08 | Variante completa no coincide con cobertura completa | Inconsistencia de cobertura |
| V-09 | Coberturas completas no cubren el universo declarado | Riesgo sin cobertura |
| V-10 | Costo, duración o importancia no entero/negativo | Valor numérico inválido |
| V-11 | Archivo plano anterior válido | Se carga con `formato = legado` |

## 3. Parte I: aceleración (RF-10 a RF-13)

| Caso | Descripción | Verificación |
|---|---|---|
| C1-01 | Entrada G3 de referencia | Se cargan 20 etapas, 19 aristas, 12 riesgos, B_acc=72 y B_conjunto=100 |
| C1-02 | Mapeo de etapa G3 | `reduccion` coincide con `reduccion_tiempo_si_acelera`; `ta=t-d` |
| C1-03 | Solución G3 de cadena | Costo elegido ≤ 72; reducción máxima 55 y duración total 446 |
| C1-04 | Presupuesto de aceleración cero | No se acelera ninguna etapa y la duración es la suma normal |
| C1-05 | Presupuesto suficiente para todas las etapas | Se acelera toda etapa útil y se respeta el costo total |
| C1-06 | Instancias pequeñas | DP coincide con fuerza bruta para todas las selecciones |
| C1-07 | Reconstrucción | Suma de costos ≤ presupuesto y suma de reducciones = `DP[n][B_acc]` |
| C1-08 | Consulta de fila final | Cada valor para `b ≤ B_acc` coincide con el óptimo de ese presupuesto |
| C1-09 | Flujo con ramificación | Se rechaza en `cadena` y se evalúa con los comandos `dag` de V3 |

## 4. Auditoría G3 y cobertura (RF-20 a RF-24)

| Caso | Descripción | Verificación |
|---|---|---|
| C2-01 | Unión de coberturas completas | Cubre todos los IDs de riesgo |
| C2-02 | Opciones parciales y completas | Costos y riesgos respetan sus registros de entrada |
| C2-03 | Exclusividad de variantes por etapa | La DP y fuerza bruta eligen como máximo una opción por etapa |
| C2-04 | Voraz no ponderado | Cubre todo el universo en a lo sumo `min(g,r)` elecciones |
| C2-05 | Voraz ponderado | Costo/riesgos nuevos se comparan contra solución exacta |
| C2-06 | Cota de aproximación | Reporta razón medida y `H(d)`; no atribuye la garantía clásica a G3 |
| C2-07 | Instancia G3 completa | DP exacta cubre los 12 riesgos con 4 variantes; fuerza bruta rechaza 35 candidatas |
| C2-08 | CLI cobertura | Produce JSON en terminal y guarda el archivo solicitado |
| C2-09 | Experimento estándar de la cota | 900 instancias sin exclusividad, óptimo por DP, razón voraz/óptimo ≤ `H_r` en todas las instancias |
| C2-10 | Crecimiento del voraz | Cronometra varios `n,r` y contrasta el crecimiento medido con `O(n·r²)`; genera PNG |
| C2-11 | DP por máscaras | Registra medianas para varios `r` y genera la curva tiempo/tamaño de universo |

## 5. Presupuesto conjunto y DAG (RF-30 a RF-35)

| Caso | Descripción | Verificación |
|---|---|---|
| C3-01 | Presupuesto conjunto G3 | Cubre los 12 riesgos, respeta una variante por etapa y suma de costos ≤ 100; solución exacta: reducción 58 |
| C3-02 | Presupuesto insuficiente para cobertura | Se informa que no existe solución conjunta factible |
| C3-03 | Método heurístico | Solución factible; pérdida de reducción medida frente al exacto |
| C3-04 | Mejora local/recocido | Factibilidad, no empeoramiento de la solución inicial y reproducibilidad con la misma semilla |
| C3-05 | Ruta más larga de DAG | Coincide con cálculo manual en grafo pequeño |
| C3-06 | DAG exacto | Se verifica el óptimo en instancia pequeña y se rechaza más de 15 etapas en un DAG no lineal; en una cadena coincide con la mochila |
| C3-07 | DAG heurístico | Es factible; instancia con resultado subóptimo documentada en `ETAPA-3.md` |
| C3-08 | Comparación de métodos | Incluye objetivo, costos, tiempo y carácter exacto; se exporta a JSON |
| C3-09 | Medición de conjunto/DAG | Registra tiempos con tamaños escalables y genera gráficas |

## 6. Pruebas automatizadas actuales

`tests/test_stage1.py` cubre la carga y solución G3, el mapeo de la reducción,
compatibilidad con formato legado, errores de reducción/flujo/riesgos y la
generación de ejemplos G3 con informe HTML. `tests/test_stage2.py` verifica
exclusividad, fuerza bruta frente a DP, voraces ponderados/no ponderados,
comparación de cotas, límite de fuerza bruta, exportación CLI e informe HTML
con resultados ponderados y la reconstrucción de DP. `tests/test_stage3.py`
verifica la DP conjunta, la infactibilidad, la factibilidad/reproducibilidad de
las heurísticas, la ruta crítica, el límite de enumeración DAG, el contraejemplo
no óptimo y la exportación CLI. `tests/test_stage4.py` cubre la segunda
entrega: voraz ponderado y su traza, cota H(d), un solo presupuesto B, DAG
(ruta crítica, heurística, exacto y cadena igual a la mochila), datos del
monitor, errores de entrada sin traceback y el informe HTML de cada variante
(secciones que aplican y omitidas, lectura de la última fila de V2, DAG grande
sin exacto y etapas de costo 0).

La validación experimental reproducible se ejecuta aparte con
`py -3 medir_complejidad.py`; su salida verificable incluye CSV, JSON y
gráficas PNG en `salidas/validacion_experimental/`. El informe
`informe_tecnico_etapa1.md` explica la semilla, los tamaños, la deducción de
`O(n·r²)`, la prueba formal de reducción y la comparación con `H_r`.

Ejecutar desde la raíz del proyecto:

```powershell
py -3 -m pytest -q
```

## 7. Criterios de aceptación del proyecto

1. Pasan todas las pruebas de los requisitos implementados, incluidos los casos C3.
2. La DP de la instancia G3 coincide con una referencia exacta y la solución
   respeta `presupuesto_aceleracion_B`.
3. En Etapa 2 pasan los casos C2 y se reporta la comparación empírica con
   `H(d)` sin afirmar una garantía general bajo exclusividad.
4. Se generan resultados reproducibles y exportables a JSON.
5. Las citas de Karp (1972), Johnson (1974), Chvátal (1979) y De et al. (1997)
   se usan solo para las afirmaciones teóricas correspondientes.
