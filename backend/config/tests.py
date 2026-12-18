from unittest.mock import patch

from django.db import OperationalError
from django.test import TestCase
from rest_framework.test import APIClient


class HealthCheckTests(TestCase):
    def test_health_check_confirma_la_conexion_a_postgresql(self):
        response = APIClient().get("/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    @patch("config.health.connection.ensure_connection", side_effect=OperationalError("private database detail"))
    def test_health_check_no_expone_detalles_de_base_de_datos(self, _ensure_connection):
        response = APIClient().get("/health/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})
