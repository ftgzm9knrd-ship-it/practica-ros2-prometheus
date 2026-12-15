# Evaluación individual

**1. ¿Qué diferencia existe entre monitorizar un proceso y el comportamiento funcional de un robot?**
Monitorizar un proceso indica si está vivo y consume recursos (CPU, memoria, up). El comportamiento funcional indica si el robot hace lo que debe: recibe comandos a la frecuencia esperada, los valida y mantiene la batería. En E3 el monitor seguía vivo (up = 1) mientras el robot llevaba más de un minuto sin recibir órdenes.

**2. ¿Por qué Prometheus necesita un exportador para obtener métricas de ROS 2?**
Prometheus solo recoge métricas por HTTP (modelo pull) y no habla DDS ni se suscribe a topics. El exportador (robot_monitor) se suscribe a /cmd_vel y /robot/status, traduce lo observado a métricas y las expone en /metrics.

**3. ¿Qué diferencias existen entre Counter, Gauge e Histogram?**
Un Counter solo crece o vuelve a 0 al reiniciarse (mensajes, comandos inválidos, errores) y se analiza con rate o increase. Un Gauge sube y baja y representa un valor actual (batería, velocidad); por eso la batería no puede ser un Counter. Un Histogram reparte observaciones en buckets y permite estimar percentiles, como el p95 del callback.

**4. ¿Qué diferencia existe entre métrica, log y alerta?**
Una métrica es un valor numérico agregado en el tiempo (ros2_invalid_commands_total). Un log es un evento concreto con contexto (Invalid command rejected del controlador). Una alerta es una regla sobre métricas que avisa cuando se cumple una condición durante un tiempo (InvalidRobotCommands).

**5. ¿Puede un sistema estar disponible y funcionar incorrectamente?**
Sí. En E3 el exportador respondía (up = 1) pero no llegaban comandos, y las Gauges de velocidad seguían mostrando el último valor como si nada pasara. Disponibilidad no equivale a corrección funcional.

**6. ¿Cómo distinguirías una anomalía operacional de un incidente de seguridad?**
Una métrica solo muestra qué pasa, no por qué. Habría que correlacionarla con otras fuentes: logs, origen de los mensajes, cambios recientes de configuración, patrones repetidos y momento en que ocurre. En E2 y E4 la misma métrica podría deberse a un error de programación, a una prueba o a un ataque.

**7. ¿Qué consecuencias tendría utilizar identificadores únicos de mensajes como etiquetas?**
Cada valor de etiqueta crea una serie temporal nueva. Con un identificador por mensaje se crearían 10 series por segundo, lo que dispararía la memoria y el almacenamiento de Prometheus (explosión de cardinalidad) y volvería las consultas inútiles. Por eso solo se usan topic y reason, con dos valores cada una.

**8. ¿Qué ocurriría si el sistema de monitorización fuese comprometido?**
Un atacante podría ocultar alertas, falsear métricas para tapar un ataque o generar falsas alarmas. Además, el endpoint /metrics no tiene autenticación y el webhook de Discord permitiría publicar mensajes falsos. Por eso los servicios escuchan solo en loopback y la URL del webhook no está en el repositorio.

**9. ¿Puede Prometheus sustituir a un IDS?**
No. Prometheus mide indicadores agregados que el propio sistema decide exponer; no inspecciona tráfico, no conoce firmas de ataque ni garantiza la integridad de las evidencias. Puede complementar a un IDS detectando anomalías de comportamiento, pero no reemplazarlo.

**10. ¿Cómo incorporarías los resultados de esta práctica a un pipeline DevSecOps?**
Cada anomalía observada en producción (Shift Right) se convierte en una prueba automatizada (Shift Left), como test_regression.py, derivada de E2. Esa prueba se ejecuta en GitHub Actions en cada push y pull request y bloquea la integración si falla. También se validarían las reglas con promtool check rules y promtool test rules, y el dashboard y las alertas se versionarían junto al código.