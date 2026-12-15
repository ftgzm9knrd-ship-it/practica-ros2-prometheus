"""Pruebas de regresión derivadas de anomalías observadas en los experimentos (TODO 6).

E2: el monitor y el controlador deben clasificar igual los comandos inválidos.
E5/E6: el Counter de errores nunca debe decrecer ni contar dos veces tras un reinicio.
Robustez: un estado malformado se descarta sin lanzar excepciones.
"""
import json
import math

import pytest
import rclpy
from geometry_msgs.msg import Twist

from ros2_observability.robot_controller import RobotController
from ros2_observability.robot_monitor import RobotMonitor, classify_command, error_increment

COMMANDS = [
    (0.3, 0.1),            # normal
    (1.0, 2.0),            # justo en el límite: válido
    (-1.0, -2.0),
    (2.0, 0.0),            # experimento E2
    (-1.01, 0.0),
    (0.0, 2.5),
    (math.nan, 0.0),
    (0.0, math.inf),
]


@pytest.fixture(scope='module')
def controller():
    rclpy.init()
    node = RobotController()
    yield node
    node.destroy_node()
    rclpy.shutdown()


@pytest.mark.parametrize('linear, angular', COMMANDS)
def test_monitor_and_controller_agree_on_invalid_commands(controller, linear, angular):
    msg = Twist()
    msg.linear.x, msg.angular.z = linear, angular
    errors_before = controller.errors
    controller.command_callback(msg)
    rejected_by_controller = controller.errors > errors_before
    flagged_by_monitor = classify_command(linear, angular) is not None
    assert rejected_by_controller == flagged_by_monitor


@pytest.mark.parametrize('previous, current, expected', [
    (None, 5, 0),   # primera muestra: línea base, no se cuenta
    (3, 3, 0),
    (3, 5, 2),
    (5, 0, 0),      # reinicio del controlador sin errores nuevos
    (5, 2, 2),      # reinicio con 2 errores desde entonces
])
def test_error_counter_never_decreases(previous, current, expected):
    increment = error_increment(previous, current)
    assert increment == expected
    assert increment >= 0


@pytest.mark.parametrize('raw', [
    'no es json',
    '',
    '[]',
    '{"battery": 50}',
    '{"battery": "50", "errors": 0}',
    '{"battery": NaN, "errors": 0}',
    '{"battery": 150, "errors": 0}',
    '{"battery": 50, "errors": -1}',
    '{"battery": 50, "errors": true}',
])
def test_malformed_status_is_rejected(raw):
    assert RobotMonitor._parse_status(raw) is None


def test_valid_status_is_parsed():
    raw = json.dumps({'battery': 19.0, 'errors': 3})
    assert RobotMonitor._parse_status(raw) == (19.0, 3)
