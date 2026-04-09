import unittest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
import json

# Import the app after setting up any necessary mocks or environment
# Mocking OTel and RabbitMQ related parts in main to avoid connection issues on host
with patch("opentelemetry.exporter.otlp.proto.http.trace_exporter.OTLPSpanExporter", return_value=AsyncMock()):
    from main import app

class TestInterpreterGateway(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("main.publish_task", new_callable=AsyncMock)
    def test_report_incident_endpoint_exists(self, mock_publish):
        response = self.client.post("/report-incident", json={"incident_details": "Test incident"})
        self.assertEqual(response.status_code, 202)
        self.assertIn("task_id", response.json())

    @patch("main.publish_task", new_callable=AsyncMock)
    def test_product_submission_schema_v2(self, mock_publish):
        # This will FAIL (Red) because IncidentReportRequest does not yet support the new product field.
        payload = {
          "product": {
            "object": {
              "description": "Sample Product Description",
              "primary_image": "http://absolute-url-to-image.png",
              "is_public": True,
              "structure": "standalone"
            }
          }
        }
        response = self.client.post("/report-incident", json=payload)
        
        # Pydantic validation should fail here in Red phase with 422 if not supported
        self.assertEqual(response.status_code, 202)
        self.assertIn("task_id", response.json())
        
        mock_publish.assert_called_once()
        args, _ = mock_publish.call_args
        # We expect the payload stringified or description in intent
        self.assertIn("Sample Product Description", str(args[1]))

if __name__ == "__main__":
    unittest.main()
