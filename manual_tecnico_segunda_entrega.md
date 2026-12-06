# Manual técnico — Segunda entrega, Grupo 3

Subproyecto 3 · Análisis y Diseño de Algoritmos 2026-B · Universidad de Caldas
Equipo: Mariana García Ramírez y Juan Carlos Giraldo Alzate (dos integrantes).

Este manual documenta **solo los formatos, comandos y módulos nuevos o modificados**
en la segunda entrega. La solución base de la primera entrega (mochila 0/1 sobre una
cadena, cobertura mínima y optimización conjunta) sigue ejecutándose igual y se describe
en `ETAPA-1.md`, `ETAPA-2.md`, `ETAPA-3.md` y `03-diseno.md`. El desarrollo teórico
(deducción de \(T\), garantías, contraejemplos y mediciones) está en
`informe_segunda_entrega.md`; aquí se explica cómo ejecutar, qué entra, qué sale y
dónde cambiar cada cosa.

| Variante | Qué resuelve | Comando |
|---|---|---|
| V1 | Auditoría ponderada por costo, con traza de cada elección y cota \(H(d)\) | `cobertura --ponderado` |
| V2 | Un solo presupuesto \(B\) para auditar y acelerar, leyendo la última fila de la DP | `presupuesto-unico` |
| V3 | Flujo paralelo sin cruce (DAG): ruta crítica, heurística y óptimo | `dag` |
| Informe HTML | Las tres variantes en una página legible, con sus trazas | `generar-informe` |

No se implementa la variante del grafo con ramas cruzadas: es exclusiva de los grupos
de tres integrantes.

---

## 1. Requisitos y puesta en marcha

| Elemento | Detalle |
|---|---|
| Python | 3.15.1 (donde se desarrolló y probó). El paquete `subproyecto3` usa solo la biblioteca estándar. |
| Dependencias | `matplotlib>=3.8,<4` (`requirements.txt`), solo para dibujar las gráficas de `medir_complejidad.py`. `pytest` para las pruebas. |
| Directorio | Todos los comandos se ejecutan desde la raíz del repositorio. |
| Intérprete | Los ejemplos usan `python`; en Windows, `py -3` es equivalente (es lo que usa el README). |
| Sistema | Probado en Windows 11. No hay rutas ni llamadas específicas del sistema. |

```bash
pip install -r requirements.txt pytest       # una sola vez
python -m pytest -q                           # 292 pruebas (unos 5 s)
python controles_segunda_entrega.py           # controles V1, V2 y V3 (menos de 1 s)
```

Comprobación rápida de que todo responde:

```bash
python -m subproyecto3 validar entrada_G3_mochila_20_nodos_ejemplo.json
```

Los algoritmos de las tres variantes son **deterministas**: no usan números aleatorios.
Las semillas (`20261206` en los scripts de medición) solo gobiernan los generadores de
instancias sintéticas de la validación experimental.

---

## 2. Mapa de cambios

| Archivo | Estado | Contenido de la segunda entrega |
|---|---|---|
| `subproyecto3/cobertura.py` | modificado | Modo `ponderado` (exacto por máscaras y voraz costo/riesgos nuevos), **traza** de cada elección, cota \(H(d)\), `voraz_cobertura_referencia` (voraz de libro sobre conjuntos explícitos). |
| `subproyecto3/presupuesto_unico.py` | **nuevo** | V2: cobertura de costo mínimo + mochila con el resto, leyendo la última fila de la DP. |
| `subproyecto3/dag.py` | modificado | V3: ruta crítica en \(O(n+m_e)\), heurística con desempate fijo, exacto (enumeración o mochila si es cadena), comparación. |
| `subproyecto3/cargador_validador.py` | modificado | Un solo presupuesto por archivo, `costo_auditoria` por etapa, errores de lectura sin traceback. |
| `subproyecto3/__main__.py` | modificado | Comandos `presupuesto-unico` y `dag`; opción `--ponderado`; errores de entrada sin traceback. |
| `subproyecto3/__init__.py` | modificado | Exporta la API nueva. |
| `subproyecto3/reporte_variantes.py` | **nuevo** | Informe HTML de la segunda entrega: decide qué secciones aplican a cada archivo y dibuja la traza de V1, V2 y V3. |
| `subproyecto3/demo.py` | modificado | `generar-informe` y `generar-ejemplos` arman la tarjeta con las secciones de `reporte_variantes.py`; la DP de la Etapa 1 solo se dibuja si aplica. |
| `controles_segunda_entrega.py` | **nuevo** | Controles de V1, V2 y V3 con oráculos independientes; JSON de evidencia. |
| `medir_complejidad.py` | modificado | Series nuevas (V1, V2, ruta crítica, heurística y exacto DAG, voraz de libro) contra \(T(n)\). |
| `casos_control/paralelo_sin_cruce_B4.json` | **nuevo** | Control de V3 con \(B=4\). |
| `data-segunda-entrega/g3/` | **nuevo** | Datos de prueba del monitor para G3 (`variante_1/2/3.json`; `variante_4.json` es de tres integrantes y no se usa). |
| `tests/test_stage4.py` | **nuevo** | 265 pruebas de la segunda entrega. |
| `salidas/segunda_entrega/` | **nuevo** | Evidencia de los controles. |
| `salidas/informes_monitor/` | **nuevo** | Informe HTML y JSON de `variante_1/2/3.json`. |
| `salidas/validacion_experimental/` | regenerado | CSV, JSON y gráficas de la medición. |

Sin cambios de lógica: `cadena`, `conjunto` y los módulos `cadena_dp.py`, `conjunto.py` y
`models.py`. Lo único que cambia para quien ya los usaba es que `cadena` ante un flujo
ramificado responde con un error claro en vez de un traceback, y que el cargador acepta
archivos con un solo presupuesto. `generar-ejemplos` y `generar-informe` conservan sus
archivos y su salida de la primera entrega y añaden las secciones de la sección 5.4.

---

## 3. Formatos de entrada

El formato es el G3 de la primera entrega (`01-entrada-datos.md` lo especifica completo).
Esta sección recoge solo lo que cambió.

### 3.1 Un solo presupuesto por archivo

Cada variante del monitor declara **un** presupuesto. Debe estar al menos uno de los dos:

| Campo de `parametros` | Lo usa |
|---|---|
| `presupuesto_aceleracion_B` | `cadena`, `dag` (V3) |
| `presupuesto_conjunto_aceleracion_y_auditoria` | `presupuesto-unico` (V2), `conjunto` |

Reglas del cargador:

- Si falta el de aceleración se toma el conjunto como presupuesto de aceleración (en V2
  es el único \(B\)). El resumen de `validar` lo muestra.
- Un valor presente se valida siempre: negativo, booleano o no entero se rechaza.
- Si no hay ninguno: `ERROR: parametros: debe declarar presupuesto_aceleracion_B o presupuesto_conjunto_aceleracion_y_auditoria`.
- `presupuesto-unico` sin `--presupuesto` exige el conjunto; si el archivo no lo trae,
  indica cómo darlo (ver sección 8).

### 3.2 `costo_auditoria` por etapa

El monitor entrega una interacción de auditoría por etapa. Dos formas equivalentes:

- Con `variaciones_auditoria` (primera entrega): debe incluir la variante `completa`.
- Con `costo_auditoria` y `riesgos_cubiertos_auditoria_completa`, sin `variaciones_auditoria`:
  el cargador genera la variación `completa` con ese costo.

Si vienen ambos, `costo_auditoria` debe coincidir con el costo de la variación `completa`
(`ERROR: ... debe coincidir con el costo de la variación 'completa'`).

### 3.3 Flujo: cadena o DAG

| Comando | Flujo que acepta |
|---|---|
| `cadena`, `presupuesto-unico` | Cadena lineal en el orden de `etapas` (\(n-1\) aristas \(E_i\to E_{i+1}\)). |
| `dag` | Cualquier DAG (ramas, componentes independientes). Si el flujo es una cadena, el exacto usa la mochila. |
| `cobertura --ponderado` | Ignora el flujo. |

Un flujo ramificado en `cadena` o `presupuesto-unico` produce `ERROR: flujo: ...` más la
pista de usar `dag`. El cargador rechaza ciclos, aristas repetidas y referencias a etapas
inexistentes para cualquier comando.

### 3.4 Ejemplo mínimo válido

Tres etapas, dos riesgos, solo presupuesto conjunto y `costo_auditoria` (sirve para
`validar`, `cobertura --ponderado` y `presupuesto-unico`):

```json
{
  "parametros": {
    "numero_etapas": 3,
    "numero_categorias_riesgo": 2,
    "presupuesto_conjunto_aceleracion_y_auditoria": 9
  },
  "flujo": [
    { "origen": "E1", "destino": "E2" },
    { "origen": "E2", "destino": "E3" }
  ],
  "categorias_riesgo": [
    { "id": "R1", "categoria": "sesgo", "importancia": 1 },
    { "id": "R2", "categoria": "privacidad", "importancia": 1 }
  ],
  "etapas": [
    { "id": "E1", "duracion_normal": 8, "costo_aceleracion": 3, "reduccion_tiempo_si_acelera": 4,
      "costo_auditoria": 2, "riesgos_cubiertos_auditoria_completa": ["R1"] },
    { "id": "E2", "duracion_normal": 6, "costo_aceleracion": 2, "reduccion_tiempo_si_acelera": 3,
      "costo_auditoria": 3, "riesgos_cubiertos_auditoria_completa": ["R1", "R2"] },
    { "id": "E3", "duracion_normal": 5, "costo_aceleracion": 2, "reduccion_tiempo_si_acelera": 2,
      "costo_auditoria": 1, "riesgos_cubiertos_auditoria_completa": ["R2"] }
  ]
}
```

Con \(B=9\): cobertura mínima `E1:completa` + `E3:completa` (costo 3), quedan 6 para la
mochila, `ultima_fila_dp[6] = 7` (acelerar E1 y E2) y la pérdida del voraz es 0.

### 3.5 Datos del monitor

| Archivo | Variante | Presupuesto declarado | Comando |
|---|---|---|---|
| `variante_1.json` | V1, 10 etapas, 8 riesgos | `presupuesto_aceleracion_B = 0` | `cobertura --ponderado` |
| `variante_2.json` | V2, cadena de 10 etapas, 6 riesgos | conjunto = 30 | `presupuesto-unico` |
| `variante_3.json` | V3, tres ramas que se juntan en `E10` | aceleración = 20 | `dag` |

Los archivos no traen el resultado esperado; los controles de la sección 6 los contrastan
con un oráculo de fuerza bruta que solo lee el JSON.

---

## 4. Comandos

Forma general: `python -m subproyecto3 <comando> <entrada.json> [opciones]`.
Código de salida: **0** si resolvió; **1** si la entrada o los parámetros no son válidos
(mensaje `ERROR: ...` en `stderr`, nunca un traceback); **2** si los argumentos de línea
de comandos están mal escritos (los emite `argparse`).

| Comando | Opciones | Archivo con `--salida DIR` |
|---|---|---|
| `validar` | — | (no guarda) |
| `cobertura` | `--ponderado`, `--fuerza-bruta` (máx. 20 candidatas) | `cobertura_<entrada>_<ponderada\|no_ponderada>_<dp\|fuerza_bruta>.json` |
| `presupuesto-unico` | `--presupuesto B` (por defecto, el conjunto del archivo) | `presupuesto_unico_<entrada>.json` |
| `dag` | `--metodo exacto\|heuristico\|comparar` (por defecto `comparar`), `--max-etapas N` (por defecto 15) | `dag_<entrada>_<metodo>.json` |
| `generar-informe` | `--salida DIR` (por defecto `salidas`) | `informe.html` y `resultado_<entrada>.json` (siempre se guardan en `DIR`) |

`<entrada>` es el nombre del archivo sin extensión. Con `--salida` la respuesta incluye
además el campo `archivo_guardado`. Todas las respuestas son JSON en UTF-8 por `stdout`.

```bash
python -m subproyecto3 cobertura data-segunda-entrega/g3/variante_1.json --ponderado
python -m subproyecto3 presupuesto-unico data-segunda-entrega/g3/variante_2.json
python -m subproyecto3 dag data-segunda-entrega/g3/variante_3.json --metodo comparar
python -m subproyecto3 dag casos_control/paralelo_sin_cruce_B4.json --salida salidas
python -m subproyecto3 generar-informe data-segunda-entrega/g3/variante_2.json --salida salidas/informes_monitor/variante_2
```

`generar-informe` y `generar-ejemplos` escriben el mismo nombre `informe.html`: si comparten
carpeta, el último comando gana. Por eso los informes del monitor van cada uno en su carpeta.

---

## 5. Contratos de salida

### 5.1 `cobertura --ponderado` (V1)

| Campo | Significado |
|---|---|
| `ponderada` | `true`: el objetivo es el costo, no la cantidad de variantes. |
| `exacta` | Solución exacta (DP por máscaras de riesgos): `metodo`, `variantes_auditadas`, `costo_auditoria`, `riesgos_cubiertos`, `objetivo`, `tipo_objetivo` (`"costo"`). |
| `voraz` | Igual que `exacta`, con `metodo = "voraz_ponderado"` y la **traza**. |
| `razon_aproximacion` | `costo_voraz / costo_exacto`. |
| `d_max` | Mayor número de riesgos que cubre una candidata (el \(d\) de la cota). |
| `cota_armonica_h_d` | \(H(d)=1+\tfrac12+\dots+\tfrac1d\). |
| `cumple_cota_armonica_medida` | `razon_aproximacion <= cota_armonica_h_d` en esta instancia. |
| `garantia_teorica_h_d_aplicable` | `true` solo si cada etapa aporta una única candidata (modelo estándar de Set Cover). Con variantes exclusivas por etapa la cota no está demostrada y el campo lo declara. |
| `observacion` | Texto que explica el valor anterior. |

Cada elemento de `voraz.traza`:

| Campo | Significado |
|---|---|
| `paso` | Número de la elección (1, 2, …). |
| `elegida`, `costo` | Candidata `Eii:variante` y su costo. |
| `riesgos_nuevos` | Riesgos que cubre y aún no estaban cubiertos. |
| `razon_costo_por_riesgo_nuevo` | `costo / len(riesgos_nuevos)`: la cantidad que se minimiza. Sin `--ponderado` vale `null` (se maximizan los riesgos nuevos). |
| `riesgos_cubiertos_acumulados`, `riesgos_pendientes`, `costo_acumulado` | Estado después de la elección. |
| `siguientes_mejores_candidatas` | Las tres siguientes por razón, con `riesgos_nuevos` y `costo`. |

**Desempate del voraz ponderado:** menor razón costo/riesgos nuevos; si empatan, el
identificador de candidata menor en orden lexicográfico. Está en una sola línea
(`clave = (razon, candidata.id)` en `voraz_cobertura`, `subproyecto3/cobertura.py`). El
costo final del voraz **depende de este desempate** y la guía no lo fija; el informe
(sección 3.6 y limitación 2) mide la sensibilidad. La regla actual no se ha cambiado.

### 5.2 `presupuesto-unico` (V2)

| Campo | Significado |
|---|---|
| `variante`, `presupuesto_B`, `n`, `r`, `candidatas` | Identificación y tamaños. |
| `cobertura_exacta` | `variantes_auditadas`, `costo_auditoria` (\(C^*\)). |
| `cobertura_voraz` | Ídem (\(C_v \ge C^*\)) más la `traza`. |
| `ultima_fila_dp` | Lista de \(B+1\) valores: `F[b]` = mayor reducción de tiempo con \(b\) de presupuesto de aceleración. Se construye **una sola vez**. |
| `con_cobertura_exacta`, `con_cobertura_voraz` | `costo_cobertura`, `presupuesto_para_aceleracion` (\(B-C\)), `indice_en_ultima_fila` (el mismo \(B-C\)), `reduccion_tiempo` (`F[B-C]`), `duracion_total`, `etapas_aceleradas`. |
| `voraz_factible` | `false` si \(C_v>B\): el plan voraz no cabe en el presupuesto y `con_cobertura_voraz` es `null`. |
| `perdida_reduccion_por_voraz` | `F[B-C*] - F[B-Cv]` (≥ 0 porque `F` es no decreciente). Si `voraz_factible` es `false`, es la reducción completa `F[B-C*]`; léase junto con ese campo. |
| `razon_costo_voraz_sobre_optimo` | \(C_v/C^*\). |
| `nota` | Aclara que la descomposición fija primero la cobertura mínima; el óptimo conjunto de `conjunto` puede diferir. |

Con `variante_2.json`: \(C^*=7\), \(C_v=10\), `F[23]=31` frente a `F[20]=27`: pérdida 4.

### 5.3 `dag` (V3)

`--metodo comparar` devuelve `{"resultados": {"exacto": …, "heuristico": …}, "tabla_comparativa": […]}`;
con `exacto` o `heuristico` devuelve directamente el objeto del método. Campos de cada
resultado:

| Campo | Significado |
|---|---|
| `metodo` | `exacto_dag` (enumeración), `exacto_cadena_mochila` (flujo en cadena) o `heuristico_ruta_critica`. |
| `exacta` | `true` solo en los exactos. |
| `n`, `m` | Etapas y aristas. |
| `presupuesto_aceleracion`, `costo_aceleracion`, `presupuesto_restante` | Presupuesto y gasto. |
| `etapas_aceleradas` | Etapas elegidas, ordenadas por identificador. |
| `duracion_base`, `duracion_ruta_critica`, `reduccion_ruta_critica` | Antes, después y diferencia. |
| `ruta_critica` | Ruta más larga tras acelerar; si hay varias, la lexicográficamente menor. |
| `factible` | `costo_aceleracion <= presupuesto_aceleracion`. |
| `coincide_con_mochila_etapa1` | Solo en `exacto_cadena_mochila`: la reducción coincide con la mochila de la primera entrega. |
| `traza` | Solo en la heurística: por paso, `ruta_critica`, `duracion_antes`, `elegibles` (con `reduccion`, `costo`, `razon`), `elegida`, `costo_acumulado`, `duracion_despues`. |
| `tabla_comparativa` | Por método: duración, reducción, costo y `tiempo_segundos`. |

**Desempate de la heurística** (`_clave_desempate` en `dag.py`): mayor \(d_i/c_i\); si
empatan, mayor \(d_i\); luego menor índice (posición en `etapas`). Una etapa con
\(c_i=0\) se considera de razón infinita y va primero. La heurística solo considera
etapas de la ruta crítica actual.

Con `variante_3.json` (\(B=20\)): duración base 69; exacto `{E01, E02, E07, E10}` con
costo 19 y duración 48; heurística `{E02, E03, E06, E07}` con costo 17 y duración 57.

### 5.4 `generar-informe` (informe HTML)

El informe es una tarjeta por archivo con cuatro secciones posibles. La variante que
declara el archivo (`parametros.variante`) decide cuáles se muestran; si no declara
ninguna se muestran todas las que sus datos permitan calcular.

| Sección | Se muestra cuando | Contenido |
|---|---|---|
| Aceleración de la cadena (Etapa 1) | Sin variante; flujo en cadena; `presupuesto_aceleracion_B` declarado y mayor que 0 | Mochila 0/1, decisiones y tabla DP completa. |
| Cobertura de riesgos (V1) | `auditoria_ponderada`, `presupuesto_conjunto` o sin variante | Exacto frente a voraz (ponderado y no), razón y \(H(d)\), camino de la solución por DP y la **traza del voraz** (elegida, costo, riesgos nuevos, costo/nuevos, pendientes, siguientes mejores). |
| Un solo presupuesto B (V2) | `presupuesto_conjunto` o sin variante; cadena; presupuesto conjunto declarado | \(C^*\), \(C_v\), `F[B-C*]` y `F[B-Cv]` con la **última fila de la DP** resaltada, duración y etapas de cada lectura y pérdida. |
| Flujo paralelo sin cruce (V3) | `paralelo_sin_cruce` o sin variante, con `presupuesto_aceleracion_B` declarado (y mayor que 0 si no hay variante) | Ruta crítica base, exacto frente a heurística, pérdida de la heurística y su **traza**. |

Reglas que conviene conocer:

- Una sección que no aplica se omite y la tarjeta lo explica en un recuadro («Secciones que
  no aplican a este archivo»). No se muestran cifras de una lectura que el archivo no pidió:
  con `variante_2.json` el presupuesto de aceleración figura como «No declarado» y no se
  presenta \(B\) completo como presupuesto de aceleración.
- Si V2 no se puede calcular (por ejemplo \(B < C^*\)) o el exacto de V3 supera `max_etapas`
  (15), la sección lo dice y el resto del informe se genera igual.
- `resultado_<entrada>.json` guarda lo mismo que el HTML. Además de los campos de la
  primera entrega trae `variante_monitor`, `secciones`, `omitidas`, `presupuesto_unico`
  (mismo contrato que la sección 5.2) y `dag` (`base`, `heuristico`, `exacto`,
  `aviso_exacto`, `perdida_heuristica`). Los campos de la DP de la Etapa 1
  (`tabla_dp`, `etapas_aceleradas`, …) aparecen solo si esa sección se muestra.
- Códigos de salida y errores de entrada: los mismos de la sección 4.

---

## 6. API de Python

Se importa desde `subproyecto3` (lista completa en `__all__`):

```python
from subproyecto3 import (
    cargar_entrada, voraz_cobertura, resolver_cobertura_exacta, comparar_cobertura,
    resolver_presupuesto_unico,
    duracion_ruta_critica, resolver_dag_exacta, resolver_dag_heuristica, comparar_dag,
)
entrada = cargar_entrada("data-segunda-entrega/g3/variante_2.json")
resultado = resolver_presupuesto_unico(entrada)          # o (entrada, 40)
```

| Función | Entrada | Devuelve | Errores |
|---|---|---|---|
| `cargar_entrada(ruta)` | Ruta a un JSON | `Entrada` (`models.py`) | `EntradaInvalidaError(campo, motivo)` |
| `resolver_cobertura_exacta(entrada, ponderado=False)` | `Entrada` | `dict` de la solución exacta | `CoberturaInvalidaError` |
| `voraz_cobertura(entrada, ponderado=False)` | `Entrada` | `dict` con `traza` | `CoberturaInvalidaError` |
| `voraz_cobertura_referencia(universo, conjuntos)` | Listas de ids | Índices elegidos (voraz de libro, \(\Theta(nr^2)\)) | — |
| `comparar_cobertura(entrada, ponderado, usar_fuerza_bruta)` | `Entrada` | `dict` del comando `cobertura` | `CoberturaInvalidaError`, `LimiteFuerzaBrutaError` |
| `resolver_presupuesto_unico(entrada, presupuesto=None)` | `Entrada` G3 en cadena | `dict` de la sección 5.2 | `PresupuestoUnicoInvalidoError`, `EntradaInvalidaError` |
| `duracion_ruta_critica(entrada, etapas_aceleradas=())` | `Entrada`, ids | `{"duracion_ruta_critica", "ruta_critica"}` | `DagInvalidoError` |
| `resolver_dag_exacta(entrada, max_etapas=15)` | `Entrada` | `dict` de la sección 5.3 | `DagInvalidoError`, `LimiteDagExactoError` |
| `resolver_dag_heuristica(entrada)` | `Entrada` | `dict` con `traza` | `DagInvalidoError` |
| `comparar_dag(entrada, max_etapas=15)` | `Entrada` | `{"resultados", "tabla_comparativa"}` | los anteriores |
| `es_cadena(entrada)` | `Entrada` | `bool` | — |
| `reporte_variantes.decidir_secciones(entrada, perfil)` | `Entrada`, `{"variante", "declara_aceleracion"}` | `(secciones, omitidas)` | — |
| `reporte_variantes.calcular_extras(entrada, secciones)` | `Entrada`, secciones | `dict` con `presupuesto_unico` y `dag` | captura los errores y los guarda como `{"error": ...}` |

Los errores del paquete heredan de `ValueError`.

---

## 7. Complejidad por función

\(n\) etapas, \(m_e\) aristas del flujo, \(m\) candidatas de auditoría, \(r\) categorías
de riesgo, \(g\) grupos (etapas con candidatas), \(B\) presupuesto. Deducciones completas
en el informe, secciones 3.3, 4.3 y 5.

| Función | \(T\) |
|---|---|
| `resolver_cobertura_exacta` | \(O(2^r m)\) transiciones; con identificadores ordenados por estado, un factor adicional \(O(s\log s)\), \(s\le\min(g,r)\). |
| `voraz_cobertura` | \(O(\min(g,r)\,(m+g)\,r)\) |
| `voraz_cobertura_referencia` | \(O(nr^2)\) en el peor caso |
| `resolver_presupuesto_unico` | \(O(2^r m)+O(\min(g,r)(m+g)r)+O(nB)+O(n)\) |
| `duracion_ruta_critica` | Evaluación \(O(n+m_e)\); prepara el grafo en cada llamada (\(O(n+m_e\log m_e)\)). Las heurísticas lo preparan una vez. |
| `resolver_dag_heuristica` | \(O(n(n+m_e)+n^2\log n)\) |
| `resolver_dag_exacta` (DAG general) | \(O(2^n(n+m_e+n\log n))\), limitado a `max_etapas` (15) |
| `resolver_dag_exacta` (cadena) | \(O(nB)\) (mochila 0/1) |

---

## 8. Errores frecuentes

| Mensaje (`stderr`) | Causa | Qué hacer |
|---|---|---|
| `ERROR: archivo: no se pudo leer '…'` | La ruta no existe, es una carpeta o no hay permiso. | Revisar la ruta (se ejecuta desde la raíz del repositorio). |
| `ERROR: archivo: '…' no está codificado en UTF-8` | El JSON se guardó con otra codificación. | Guardarlo en UTF-8. |
| `ERROR: json: archivo JSON no válido: …` | JSON mal formado. | Corregir comas o comillas. |
| `ERROR: parametros: debe declarar presupuesto_aceleracion_B o presupuesto_conjunto_aceleracion_y_auditoria` | El archivo no trae ningún presupuesto. | Agregar uno (sección 3.1). |
| `ERROR: flujo: para la DP de cadena, las aristas deben enlazar etapas consecutivas…` y `Pista: … 'dag'` | `cadena` o `presupuesto-unico` sobre un flujo ramificado. | Usar el comando `dag`. |
| `ERROR: La entrada no declara presupuesto_conjunto_aceleracion_y_auditoria; indica B con --presupuesto` | `presupuesto-unico` sobre un archivo de V1 o V3. | Pasar `--presupuesto B`. |
| `ERROR: La cobertura de costo mínimo (7) excede B = 3` | \(B\) no alcanza ni para auditar. | Subir \(B\). |
| `ERROR: La enumeración exacta admite hasta 15 etapas; la entrada tiene N` | DAG general demasiado grande para el exacto. | Usar `--metodo heuristico` o subir `--max-etapas` (el tiempo crece como \(2^n\)). |
| `ERROR: La fuerza bruta admite hasta 20 candidatas; …` | `--fuerza-bruta` con más de 20 candidatas. | Quitar la opción: la DP exacta no tiene ese límite. |

---

## 9. Evidencia reproducible

### 9.1 Controles — `controles_segunda_entrega.py`

```bash
python controles_segunda_entrega.py [--salida salidas/segunda_entrega] [--repeticiones 5]
```

Ejecuta, sin editar la lógica del paquete, seis controles y termina con código 1 si
alguno falla. Los tres primeros comprueban cifras y coherencia con la mochila de la
primera entrega; los tres sobre los datos del monitor recalculan el resultado con código
que **no** importa `subproyecto3` (fuerza bruta sobre subconjuntos, mochila
independiente, enumeración de rutas) y lo comparan.

| Control | Qué verifica |
|---|---|
| V1, entrada G3 de 20 etapas | Costo mínimo 24 (DP) y costo del voraz 26; un paso de traza por variante elegida; la traza termina sin riesgos pendientes. |
| V2, entrada G3 de 20 etapas, \(B=100\) | \(C^*=24\), \(C_v=26\); `F[B-C*]=58` y `F[B-Cv]=56`; pérdida 2. |
| V3, `casos_control/paralelo_sin_cruce_B4.json` | Heurística `{B}` con duración 35; óptimo `{C}` con 28; sobre la cadena de 20 etapas el exacto coincide con la mochila (reducción 55, duración 446). |
| Monitor V1 (`variante_1.json`) | Costo mínimo 13 contra fuerza bruta; el voraz repite su traza, cubre todo, cuesta ≥ óptimo, ≤ \(H(d)\cdot\)óptimo y su costo es alcanzable con algún desempate. |
| Monitor V2 (`variante_2.json`) | \(C^*=7\) contra fuerza bruta; última fila de la DP contra una mochila independiente; pérdida 4; el voraz cuesta más que el mínimo, como indica el `LEEME`. |
| Monitor V3 (`variante_3.json`) | Duración base 69 y óptimo (48, costo 19) contra fuerza bruta; duraciones recalculadas de los dos subconjuntos; la heurística respeta \(B\) y no mejora al óptimo. |

Salidas en `salidas/segunda_entrega/` (`control_v*.json`, `monitor_v*.json` y
`resumen_controles.json`), con resultado, traza, tiempo (mediana de `--repeticiones`
ejecuciones con `time.perf_counter`) y semilla. Los tiempos cambian en cada ejecución;
los resultados no.

**Sobre el control \(B=4\) de V3:** la guía fija el grafo \(A\to B,\ A\to C,\ B\to C,\ C\to D\),
\(B=4\) y los resultados (heurística `{B}` con 35, óptimo `{C}` con 28), pero no publica
los costos. Los de `paralelo_sin_cruce_B4.json` los eligió el equipo y reproducen esos
resultados con el desempate de la guía; el archivo lo dice en `_nota`.

### 9.2 Medición contra \(T(n)\) — `medir_complejidad.py`

```bash
python medir_complejidad.py [--salida salidas/validacion_experimental] [--semilla 20261206] \
                            [--repeticiones 5] [--instancias-cota 100]
```

Puede tardar varios minutos y regenera todos los archivos de esa carpeta (las pruebas y
los controles no lo ejecutan). Cada punto es la mediana de al menos cinco muestras de una sola
llamada (hasta 301 si la operación es rápida), con el recolector de basura desactivado.
Genera en `salidas/validacion_experimental/`: `mediciones_complejidad.csv`,
`resultados_complejidad.json`, cuatro gráficas PNG (`tiempo_vs_n`, `razon_voraz_vs_Hr`,
`voraz_complejidad_nr2`, `segunda_entrega_tiempos`) y los JSON de verificación de cotas.
Los tiempos absolutos varían entre corridas con la carga del equipo (hasta 4–5 veces);
lo que se contrasta con la teoría es la forma del crecimiento.

### 9.3 Pruebas — `tests/`

```bash
python -m pytest -q                    # todo
python -m pytest tests/test_stage4.py  # solo la segunda entrega
```

| Archivo | Pruebas | Cubre |
|---|---:|---|
| `test_stage1.py` a `test_stage3.py` | 27 | Primera entrega (mochila, cobertura, conjunto, DAG). |
| `test_stage4.py` | 265 | Voraz ponderado, cota \(H(d)\) en 40 instancias, V2 contra fuerza bruta (30), ruta crítica contra enumeración (60), exacto DAG contra enumeración (40), cadena contra mochila (30), desempates, CLI, datos del monitor, errores sin traceback e informe HTML (variantes del monitor, secciones omitidas, DAG grande, etapa de costo 0, ejemplos de la primera entrega). |

Las pruebas con datos del monitor se omiten solas si falta `data-segunda-entrega/g3/`.

---

## 10. Mantenimiento

| Quiero cambiar… | Dónde |
|---|---|
| El desempate del voraz de V1 | `clave = (razon, candidata.id)` en `voraz_cobertura` (`cobertura.py`). Al cambiarlo hay que actualizar `informe_segunda_entrega.md` (sección 3.6 y limitación 2), `_costos_voraz_por_desempate` en `controles_segunda_entrega.py`, la frase que lo describe en `render_traza_voraz` (`reporte_variantes.py`) y las pruebas de la traza. |
| Qué secciones muestra el informe HTML | `FOCO_POR_VARIANTE` y `decidir_secciones` en `reporte_variantes.py`; el texto de cada sección está en las funciones `render_*` del mismo archivo. |
| El desempate de la heurística de V3 | `_clave_desempate` en `dag.py` (lo fija la guía; los controles lo verifican). |
| El límite de la enumeración exacta o de la fuerza bruta | `max_etapas=15` en `dag.py` y `limite_candidatas=20` en `cobertura.py`. |
| Formato de entrada | `_cargar_g3` y `_presupuesto_opcional` en `cargador_validador.py`; documentarlo en `01-entrada-datos.md`. |
| Un campo de salida | La función que arma el `dict` (`_solucion_dict`, `resolver_presupuesto_unico`, `_resultado_dag`), el contrato de la sección 5 y las pruebas de `test_stage4.py`. |

Después de cualquier cambio: `python -m pytest -q` y `python controles_segunda_entrega.py`.

---

## 11. Limitaciones conocidas

Detalle y justificación en el informe, sección 11.

1. **Cota \(H(d)\) con variantes exclusivas.** Vale en el modelo estándar (una candidata
   por etapa, como en los datos del monitor). Con varias variantes exclusivas por etapa
   no está demostrada y la salida lo declara (`garantia_teorica_h_d_aplicable`).
2. **Costo del voraz de V1 sensible al desempate.** Con los datos del monitor el costo
   posible va de 13 a 17 según el desempate; la regla actual da 14.
3. **Heurística de V3 sin garantía.** Puede perder reducción respecto del óptimo (el
   control \(B=4\) la pierde); el problema es NP-difícil.
4. **Exacto en DAG exponencial.** Enumera hasta \(2^n\) subconjuntos, por eso el límite
   de 15 etapas; en una cadena usa la mochila y no tiene ese límite.
5. **V2 fija primero la cobertura mínima.** Su óptimo conjunto puede diferir del de
   `conjunto` si conviene una cobertura más cara.
6. **Instancia del control \(B=4\)** construida por el equipo (sección 9.1).
7. **Tiempos.** Dependen de la máquina y de la carga; no son reproducibles al valor.
