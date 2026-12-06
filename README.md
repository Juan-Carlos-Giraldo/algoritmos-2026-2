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
También puedes usar la ruta del ejecutable instalado; en este entorno:
`& 'C:\Users\jucar\AppData\Local\Programs\Python\Python312\python.exe' -m subproyecto3 generar-ejemplos`.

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
ponderados/no ponderados, y el recorrido de la solución ponderada:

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
La enumeración exacta admite hasta 15 etapas; para grafos mayores usa la
heurística o solicita explícitamente otro límite:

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
py -3 medir_complejidad.py --salida salidas/validacion_experimental --semilla 20261206 --repeticiones 3 --instancias-cota 100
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

## Etapas de desarrollo

1. **Etapa 1:** aceleración de la cadena, análoga a la mochila (Parte I).
2. **Etapa 2:** cobertura mínima de auditoría con algoritmos voraces (Parte II).
3. **Etapa 3:** optimización conjunta exacta y heurística, más la variante de ruta crítica DAG.
