# Spec: Subproyecto 3, ruta crítica con aceleración bajo presupuesto y cobertura mínima de auditoría

Este spec sigue el flujo de desarrollo guiado por especificación: primero se define qué debe hacer el sistema, luego cómo, y al final las tareas y pruebas. Cada documento se apoya en el anterior.

## Documentos

| Archivo | Contenido | Fase |
|---|---|---|
| `01-entrada-datos.md` | Formato de entrada, validaciones y decisiones frente al planteamiento original | Especificación |
| `02-requisitos.md` | Requisitos funcionales y no funcionales con criterios de aceptación | Especificación |
| `03-diseno.md` | Modelo de datos, módulos, algoritmos y CLI | Diseño |
| `04-tareas.md` | Tareas por etapa, dependencias y trazabilidad | Plan |
| `05-pruebas.md` | Casos de prueba y criterios de aceptación del proyecto | Verificación |
| `ETAPA-1.md` | Implementación, algoritmo y análisis de eficiencia de la Etapa 1 | Documentación |
| `ETAPA-2.md` | Implementación, comparación y análisis de cobertura de auditoría | Documentación |
| `ETAPA-3.md` | Optimización conjunta, heurísticas, DAG y resultados comparativos | Documentación |
| `ETAPA-4.md` | Segunda entrega G3: V1 ponderada, V2 presupuesto único, V3 paralelo sin cruce | Documentación |
| `informe_segunda_entrega.md` | Informe de la segunda entrega: tamaño de la entrada, deducción de T(n), garantía o contraejemplo y medición de V1, V2 y V3 | Informe |
| `manual_tecnico_segunda_entrega.md` | Manual técnico de los formatos, comandos y módulos nuevos: contratos de entrada y salida, API, errores y mantenimiento | Manual |
| `medir_complejidad.py`, `controles_segunda_entrega.py`, `casos_control/` | Mediciones contra T(n) y casos de control | Evidencia |
| `informe_tecnico_etapa1.md` | Informe técnico ampliado de las partes 1, 2 y 3; reducción, cotas y experimentos | Informe |
| `medir_complejidad.py` | Experimentos cronometrados de algoritmos y verificación empírica de `H_r` | Herramienta |
| `entrada_G3_mochila_20_nodos_ejemplo.json` | Entrada de referencia G3 con 20 etapas | Datos |
| `subproyecto3/` | Implementación ejecutable de las Etapas 1, 2 y 3 | Código |
| `tests/` | Pruebas automatizadas de las etapas implementadas | Verificación |

## Flujo

1. Revisar `01-entrada-datos.md` y el esquema G3 de la entrada de referencia.
2. Congelar `02-requisitos.md`. Cualquier cambio de alcance se registra aquí antes de tocar el código.
3. Implementar según `03-diseno.md`.
4. Ejecutar las tareas de `04-tareas.md` por etapa, cerrando cada etapa con su criterio.
5. Verificar con `05-pruebas.md` antes de dar el proyecto por terminado.

## Usar la Etapa 1

Se necesita Python 3.10 o posterior. Desde la carpeta del proyecto, ejecuta:

```powershell
py -3 -m subproyecto3 validar entrada_G3_mochila_20_nodos_ejemplo.json
py -3 -m subproyecto3 cadena entrada_G3_mochila_20_nodos_ejemplo.json
```

Si Windows no reconoce `python`, intenta con el lanzador de Python:
`py -3 -m subproyecto3 validar entrada_G3_mochila_20_nodos_ejemplo.json`.
También puedes invocar el ejecutable de Python por su ruta completa.

La entrada G3 separa `presupuesto_aceleracion_B` del presupuesto conjunto. El
comando `cadena` de la Etapa 1 usa solamente el presupuesto de aceleración,
imprime la solución y la tabla DP completa, y conserva en el resultado el
presupuesto conjunto y los datos de auditoría.
Para comprobar la solución con fuerza bruta en entradas pequeñas:

```powershell
py -3 -m subproyecto3 cadena entrada_G3_mochila_20_nodos_ejemplo.json --comparar-fuerza-bruta
```

Para guardar la respuesta JSON de una entrada en una carpeta:

```powershell
py -3 -m subproyecto3 cadena entrada_G3_mochila_20_nodos_ejemplo.json --salida salidas
```

## Usar la Etapa 2

El comando `cobertura` compara el voraz con una solución exacta por DP y
reporta la razón observada frente a `H(d)`. Para G3 se respeta la regla de
elegir como máximo una variante por etapa:

```powershell
py -3 -m subproyecto3 cobertura entrada_G3_mochila_20_nodos_ejemplo.json
py -3 -m subproyecto3 cobertura entrada_G3_mochila_20_nodos_ejemplo.json --ponderado
py -3 -m subproyecto3 cobertura entrada_G3_mochila_20_nodos_ejemplo.json --ponderado --salida salidas
```

La fuerza bruta puede usarse con `--fuerza-bruta` solo para instancias de hasta
20 candidatas; la entrada G3 de referencia tiene 35 y se resuelve con DP por
máscaras. La salida aclara que `H(d)` es una comparación empírica para G3,
pues las variantes excluyentes no satisfacen el modelo estándar de Set Cover.
Las ejecuciones guardadas aparecen como
`cobertura_<entrada>_<ponderada|no_ponderada>_<dp|fuerza_bruta>.json` en la
carpeta indicada.

La garantía armónica \(H_r\) se contrastó además en 900 instancias aleatorias
de Set Cover estándar sin exclusividad. Los resultados reproducibles, los
tiempos y las gráficas se explican en [informe_tecnico_etapa1.md](./informe_tecnico_etapa1.md).

Si `python` devuelve “Python was not found” en Windows, ejecuta el mismo
comando con el lanzador disponible:

```powershell
py -3 -m subproyecto3 cobertura entrada_G3_mochila_20_nodos_ejemplo.json
```

### Generar ejemplos y el informe HTML

Este comando crea entradas con esquema G3 de 3, 10 y 25 etapas, ejecuta la DP para cada una y
guarda todas las entradas y respuestas junto con un informe legible en HTML.
El informe incluye la tabla DP de aceleración, resultados exactos y voraces
ponderados/no ponderados, el recorrido de la solución ponderada, la traza del
voraz, el reparto de un solo presupuesto B (V2) y la ruta crítica del flujo (V3):

```powershell
py -3 -m subproyecto3 generar-ejemplos
```

Los archivos quedan en `salidas/`: tres `ejemplo_*.json`, tres
`resultado_*.json` (incluyen la tabla DP completa) y `informe.html`. Abre
`salidas/informe.html` en un navegador para ver un resumen y, si lo deseas,
expandir la tabla de cada ejemplo. Puedes cambiar la carpeta:

```powershell
py -3 -m subproyecto3 generar-ejemplos --salida resultados_demo
```

Para crear el mismo informe para una entrada específica, por ejemplo G3, usa:

```powershell
py -3 -m subproyecto3 generar-informe entrada_G3_mochila_20_nodos_ejemplo.json --salida salidas
```

El comando genera `salidas/informe.html` y `salidas/resultado_entrada_G3_mochila_20_nodos_ejemplo.json`.
En el HTML se puede expandir la reconstrucción de la programación dinámica
ponderada para ver las variantes seleccionadas, su costo acumulado y los
riesgos nuevos y acumulados.

#### Informe HTML de los datos del monitor

`generar-informe` también funciona con `data-segunda-entrega/g3/`. El informe
elige las secciones según la `variante` que declara el archivo y omite, con el
motivo, las que no le corresponden:

| Archivo | Secciones del informe |
|---|---|
| `variante_1.json` (auditoría ponderada) | Cobertura de riesgos y **traza del voraz** paso a paso, con H(d) |
| `variante_2.json` (un solo presupuesto) | Cobertura, traza del voraz y **V2**: C\*, Cv, última fila de la DP con `F[B−C*]` y `F[B−Cv]` resaltadas, y pérdida |
| `variante_3.json` (paralelo sin cruce) | **V3**: ruta crítica, exacto frente a heurística, pérdida de la heurística y su traza |

Un archivo sin `variante` (la entrada G3 de 20 etapas, los ejemplos) muestra todas las
secciones que pueda calcular con sus datos.

```powershell
py -3 -m subproyecto3 generar-informe data-segunda-entrega/g3/variante_1.json --salida salidas/informes_monitor/variante_1
py -3 -m subproyecto3 generar-informe data-segunda-entrega/g3/variante_2.json --salida salidas/informes_monitor/variante_2
py -3 -m subproyecto3 generar-informe data-segunda-entrega/g3/variante_3.json --salida salidas/informes_monitor/variante_3
```

Los tres ya están generados en `salidas/informes_monitor/`; abre cada `informe.html`
en el navegador.

## Usar la Etapa 3

La optimización conjunta selecciona variantes de auditoría y aceleraciones bajo
`presupuesto_conjunto_aceleracion_y_auditoria`. `comparar` ejecuta la DP exacta,
el heurístico voraz, la búsqueda local y el recocido simulado; genera una tabla
con la reducción, costos, pérdida frente al exacto y tiempo medido:

```powershell
py -3 -m subproyecto3 conjunto entrada_G3_mochila_20_nodos_ejemplo.json --metodo comparar --semilla 42 --iteraciones 100 --salida salidas
```

En la instancia de referencia, el exacto logra reducción 58 (duración 443) con
costo total 100. Las heurísticas evaluadas logran reducción 56 (pérdida 2).
La salida se guarda como
`salidas/conjunto_entrada_G3_mochila_20_nodos_ejemplo_comparar.json`.
También puedes solicitar un solo método con `--metodo exacto`,
`heuristico`, `mejora_local` o `recocido_simulado`.

El comando `dag` calcula la ruta crítica de un DAG y optimiza aceleraciones.
En un DAG general la enumeración exacta admite hasta 15 etapas (otro límite con
`--max-etapas`); en una **cadena** el exacto es la Mochila 0/1 de la Etapa 1 y no
tiene ese límite:

```powershell
py -3 -m subproyecto3 dag entrada_G3_mochila_20_nodos_ejemplo.json --metodo heuristico --salida salidas
py -3 -m subproyecto3 dag mi_entrada_dag.json --metodo comparar --max-etapas 15 --salida salidas
```

La entrada G3 de referencia es lineal y el método heurístico produce duración
de ruta crítica 446 con presupuesto de aceleración 72. Para analizar un flujo
ramificado, usa un JSON G3 o legado cuyas precedencias formen un DAG.
`ETAPA-3.md` describe una instancia pequeña donde la heurística no alcanza el
óptimo y documenta los algoritmos y su eficiencia.

## Validación experimental y gráficas

Se requiere Python 3.10+ y la dependencia de visualización declarada en
`requirements.txt`. Instálala y ejecuta el medidor:

```powershell
py -3 -m pip install -r requirements.txt
py -3 medir_complejidad.py --salida salidas/validacion_experimental --semilla 20261206 --repeticiones 5 --instancias-cota 100
```

El programa mide voraz, DP por máscaras, métodos conjuntos y DAG, y guarda
CSV/JSON más `tiempo_vs_n.png`, `voraz_complejidad_nr2.png` y
`razon_voraz_vs_Hr.png`. La verificación usa instancias estándar sin grupos;
no extrapola la cota teórica a las variantes excluyentes de G3. Consulta
[el informe técnico](./informe_tecnico_etapa1.md) para la prueba y la
interpretación de resultados.

Para ejecutar las pruebas automatizadas:

```powershell
py -3 -m pytest -q
```

## Segunda entrega (G3): comandos de cada caso de control

La solución base de la primera entrega sigue ejecutándose sin cambios. Dependencias:
`py -3 -m pip install -r requirements.txt` (solo `matplotlib`, para las gráficas; el
paquete `subproyecto3` usa únicamente la biblioteca estándar). Detalle y deducciones
de \(T(n)\) en `ETAPA-4.md`.

| Pieza | Comando | Resultado esperado |
|---|---|---|
| V1 · Auditoría ponderada (con traza) | `py -3 -m subproyecto3 cobertura entrada_G3_mochila_20_nodos_ejemplo.json --ponderado --salida salidas` | óptimo 24, voraz 26; la traza está en `voraz.traza` |
| V2 · Un solo presupuesto B | `py -3 -m subproyecto3 presupuesto-unico entrada_G3_mochila_20_nodos_ejemplo.json --salida salidas` | C* = 24, Cv = 26, reducción 58 frente a 56, pérdida 2 |
| V3 · Paralelo sin cruce, B = 4 | `py -3 -m subproyecto3 dag casos_control/paralelo_sin_cruce_B4.json --metodo comparar --salida salidas` | heurística {B}, duración 35; óptimo {C}, duración 28 |
| V3 · Sobre una cadena = mochila | `py -3 -m subproyecto3 dag entrada_G3_mochila_20_nodos_ejemplo.json --metodo comparar` | el exacto coincide con `cadena` (reducción 55, duración 446) |
| Datos del monitor · V1 (`variante_1.json`) | `py -3 -m subproyecto3 cobertura data-segunda-entrega/g3/variante_1.json --ponderado --salida salidas` | óptimo 13 (E01, E05, E06); voraz 14 (E03, E01, E05, E09) |
| Datos del monitor · V2 (`variante_2.json`) | `py -3 -m subproyecto3 presupuesto-unico data-segunda-entrega/g3/variante_2.json --salida salidas` | B = 30; C* = 7, Cv = 10; reducción 31 frente a 27; pérdida 4 |
| Datos del monitor · V3 (`variante_3.json`) | `py -3 -m subproyecto3 dag data-segunda-entrega/g3/variante_3.json --metodo comparar --salida salidas` | duración base 69; óptimo {E01, E02, E07, E10} con 48; heurística {E02, E03, E06, E07} con 57 |
| Los controles + evidencia | `py -3 controles_segunda_entrega.py` | `OK` en cada control; JSON con resultado, tiempo y traza en `salidas/segunda_entrega/` |
| Mediciones y gráficas (≥ 5 tamaños, semilla fija) | `py -3 medir_complejidad.py` | CSV, JSON y PNG en `salidas/validacion_experimental/` |
| Pruebas | `py -3 -m pytest -q` | todas en verde |

> Los archivos de `data-segunda-entrega/g3/` los dio el monitor **sin resultados**
> (la variante 4, de tres integrantes, no aplica a este grupo). Por eso
> `controles_segunda_entrega.py` compara el paquete con un oráculo de fuerza bruta
> que solo lee el JSON. Cada variante trae un solo presupuesto; ver
> `01-entrada-datos.md`. `cadena` y `presupuesto-unico` exigen una cadena y, ante un
> flujo ramificado como `variante_3.json`, responden con un error y remiten a `dag`.

> `casos_control/paralelo_sin_cruce_B4.json` es una instancia **construida por el
> equipo**: la guía fija el grafo, B = 4 y los resultados ({B} con 35; {C} con 28),
> pero no publica tiempos ni costos (ver `ETAPA-4.md`).

## Etapas de desarrollo

1. **Etapa 1:** aceleración de la cadena, análoga a la mochila (Parte I).
2. **Etapa 2:** cobertura mínima de auditoría con algoritmos voraces (Parte II).
3. **Etapa 3:** optimización conjunta exacta y heurística, más la variante de ruta crítica DAG.
4. **Etapa 4 (segunda entrega, G3):** auditoría ponderada con traza, presupuesto único y paralelo sin cruce.
