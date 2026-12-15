# Prueba de regresión (Shift Right → Shift Left)

**Requisito:** el monitor debe considerar inválidos exactamente los mismos comandos que rechaza el controlador, y el Counter de errores nunca debe decrecer.

**Fallo observado (E2):** el monitor duplica los límites del controlador (±1 m/s, ±2 rad/s). Si alguien cambia uno sin el otro, `ros2_invalid_commands_total` y `ros2_robot_errors_total` dejan de coincidir y `InvalidRobotCommands` no avisa de comandos que el controlador sí rechaza. Además, en E5 y E6 los reinicios pueden provocar recuentos erróneos.

**Prueba:** `test_regression.py`
- `test_monitor_and_controller_agree_on_invalid_commands`: envía los mismos comandos (normales, en el límite, fuera de rango, NaN e infinito) al controlador real y al clasificador del monitor, y comprueba que coinciden.
- `test_error_counter_never_decreases`: primera muestra, incrementos y reinicios del controlador nunca producen incrementos negativos.
- `test_malformed_status_is_rejected` / `test_valid_status_is_parsed`: el JSON de estado malformado se descarta sin excepciones.

**Ejecución** (desde la raíz del repositorio):

```bash
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
python3 -m pytest src/ros2_observability/test -v
```

**Resultado:** … passed. Para comprobar que la prueba detecta el fallo, se cambió `MAX_LINEAR_MPS` a 2.5 en el monitor: la prueba falló (2 casos), y volvió a pasar al restaurar el valor.

**Integración en GitHub Actions** (`.github/workflows/regression.yml`):
- **Dependencias:** contenedor `ros:jazzy-ros-base` + `python3-prometheus-client` y `python3-pytest`.
- **Comando:** `colcon build` y `pytest`.
- **Criterio de fallo:** cualquier test fallido devuelve código distinto de 0 y el job (y el pull request) queda en rojo.
- **Evidencias:** el informe `test-results.xml` (JUnit) se guarda como artefacto del job.