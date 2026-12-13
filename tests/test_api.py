import unittest
from fastapi.testclient import TestClient
from api.main import app

class TestAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_list_agents_empty(self):
        response = self.client.get("/agents")
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.json(), list)
        self.assertEqual(len(response.json()), 0)

    def test_get_nonexistent_agent(self):
        response = self.client.get("/agents/unknown")
        self.assertEqual(response.status_code, 404)

if __name__ == "__main__":
    unittest.main()
