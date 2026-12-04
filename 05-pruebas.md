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
| C1-09 | Flujo con ramificación | Se rechaza en `cadena`; se reserva para V3 |

## 4. Auditoría G3 y cobertura (RF-20 a RF-24, implementación pendiente)

| Caso | Descripción | Verificación |
|---|---|---|
| C2-01 | Unión de coberturas completas | Cubre todos los IDs de riesgo |
| C2-02 | Opciones parciales y completas | Costos y riesgos respetan sus registros de entrada |
| C2-03 | Exclusividad de variantes por etapa | No se escogen dos opciones de auditoría de la misma etapa |
| C2-04 | Voraz no ponderado | Cubre todo el universo en a lo sumo `min(n,r)` elecciones |
| C2-05 | Voraz ponderado | Costo/riesgos nuevos se comparan contra fuerza bruta |
| C2-06 | Cota de aproximación | Razón medida comparada con `H(d)` en instancias pequeñas |

## 5. Presupuesto conjunto y DAG (RF-30 a RF-35, implementación pendiente)

| Caso | Descripción | Verificación |
|---|---|---|
| C3-01 | Presupuesto conjunto G3 | La suma de costo de aceleración y auditoría no supera 100 |
| C3-02 | No existe cobertura factible | Se informa infactibilidad |
| C3-03 | Método heurístico | Se reporta factibilidad y pérdida frente al exacto |
| C3-04 | Mejora local/recocido | Solución factible y reproducible con la misma semilla |
| C3-05 | Ruta más larga de DAG | Coincide con cálculo manual en grafos pequeños |
| C3-06 | DAG exacto | Coincide con fuerza bruta en grafos pequeños |
| C3-07 | DAG heurístico | Es factible y se documenta un caso no óptimo |
| C3-08 | Comparación de métodos | Incluye objetivo, costos, tiempo y carácter exacto |

## 6. Pruebas automatizadas actuales

`tests/test_stage1.py` cubre la carga y solución G3, el mapeo de la reducción,
compatibilidad con formato legado, errores de reducción/flujo/riesgos y la
generación de ejemplos G3 con informe HTML.

Ejecutar desde la raíz del proyecto:

```powershell
python -m pytest -q
```

## 7. Criterios de aceptación del proyecto

1. Pasan todas las pruebas de los requisitos implementados.
2. La DP de la instancia G3 coincide con una referencia exacta y la solución
   respeta `presupuesto_aceleracion_B`.
3. Al concluir las Etapas 2 y 3, pasan también los casos C2 y C3.
4. Se generan resultados reproducibles y exportables a JSON.
5. Las citas de Karp (1972), Johnson (1974), Chvátal (1979) y De et al. (1997)
   se usan solo para las afirmaciones teóricas correspondientes.
