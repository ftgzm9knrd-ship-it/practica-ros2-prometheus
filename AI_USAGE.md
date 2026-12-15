# Uso de inteligencia artificial

**Herramienta:** Claude (Anthropic), como asistente conversacional durante toda la práctica.

## En qué se utilizó

| Parte | Uso de la IA |
|---|---|
| Entorno | Guía paso a paso para instalar ROS 2 Jazzy y Docker en una VM Ubuntu 24.04 ARM64 (UTM) y resolver errores (repositorio de Docker mal configurado, `.bashrc`. |
| Tarea A | Propuesta del código de `robot_monitor.py` (TODO 1–4) y de las decisiones de diseño (NaN hasta el primer dato, línea base de errores, buckets del Histogram). |
| Tarea B | Redacción de las consultas PromQL. |
| Tarea C | Generación del `dashboard.json` inicial con los nueve paneles. |
| Tarea D | Propuesta de las expresiones de `alert_rules.yml`. |
| Tarea E | Apoyo con la plantilla de `evidencias/README.md` e interpretación de las capturas. |
| Tarea F | Propuesta de la prueba de regresión, la refactorización de `classify_command` / `error_increment` y el workflow de GitHub Actions. |

## Qué hice yo

- Ejecuté todo el entorno, los nodos, Prometheus, Grafana y Alertmanager en mi máquina.
- Verifiqué cada consulta, regla y panel en Prometheus y Grafana.
- Realicé los seis experimentos, tomé las capturas y anoté los valores y tiempos observados.
- Detecté y reporté los comportamientos inesperados (condición de carrera de `pub --once`, alertas de batería durante los experimentos, paneles con datos obsoletos con el exportador caído), que se incorporaron a las conclusiones.
- Revisé y ajusté los textos antes de entregarlos.

## Verificación

El código propuesto se comprobó ejecutándolo: las métricas se validaron con `curl` y Prometheus, las reglas con `promtool` y los experimentos, y la prueba de regresión con `pytest`, comprobando además que falla si se modifican los límites del monitor.
