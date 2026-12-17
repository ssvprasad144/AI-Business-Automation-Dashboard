from django.contrib.auth import get_user_model
from django.test import TestCase
from .models import Workflow

class AccessTests(TestCase):
    def test_private_records(self):
        Workflow.objects.create(name="private",trigger="manual")
        for path in ["workflows", "steps", "activity", "executions"]:
            self.assertEqual(self.client.get(f"/api/{path}/").status_code,403)
        self.assertEqual(self.client.post("/api/workflows/",{}).status_code,403)
        self.assertEqual(self.client.get("/api/dashboard/").json()["workflows"],[])
        user = get_user_model().objects.create_user(username="operator",is_staff=True)
        self.client.force_login(user)
        self.assertEqual(self.client.get("/api/dashboard/").json()["workflows"][0]["name"],"private")

    def test_demo_is_ephemeral(self):
        self.assertEqual(self.client.post("/api/demo/lead/",{"enquiry":"sample"}).status_code,200)
        self.assertFalse(Workflow.objects.exists())
