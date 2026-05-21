"""
AURA Load Test Suite
Run with: locust -f locustfile.py --host=http://localhost:5000
Or for headless: locust -f locustfile.py --host=http://localhost:5000 --headless -u 100 -r 10 -t 60s

NOTE: Start server with: python run_waitress.py (NOT python run.py)
"""
import random
import string
from locust import HttpUser, task, between, events
from locust.runners import logger
from locust.contrib.fasthttp import FastHttpUser

BASE_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
}


def random_string(length=8):
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))


class AURAUser(FastHttpUser):
    wait_time = between(1, 3)
    max_retries = 3

    def on_start(self):
        self.audit_id = None
        self.user_id = None
        self.token = self._login()
        if self.token:
            BASE_HEADERS["Authorization"] = f"Bearer {self.token}"

    def _login(self):
        response = self.client.post("/api/v1/auth/login", json={
            "username": "admin.super",
            "password": "ChangeMe!"
        }, headers=BASE_HEADERS)
        if response.status_code == 200:
            return response.json().get("token")
        return None

    @task(10)
    def get_dashboard(self):
        # No /dashboard/stats route — list audits serves as the dashboard proxy
        self.client.get("/api/v1/audits", headers=BASE_HEADERS)

    @task(8)
    def list_audits(self):
        self.client.get("/api/v1/audits", headers=BASE_HEADERS)

    @task(5)
    def create_audit(self):
        payload = {
            "name": f"Load Test Audit {random_string()}",
            "auditCode": f"LT-{random_string(6).upper()}",
            "auditType": random.choice([
                "iso_27001", "iso_20000", "iso_27701", "iso_22301",
                "pci_dss", "swift_csp", "cib_payments", "consumer_commercial",
                "hr_audit", "tech_infrastructure", "tech_operations",
                "operational_audit", "retail_banking"
            ]),
            "department": random.choice(["IT", "Finance", "Operations", "Risk"]),
            "description": "Load test audit",
            "scope": "Test scope",
            "startDate": "2026-01-01",
            "targetCompletionDate": "2026-03-31",
        }
        with self.client.post("/api/v1/audits", json=payload, headers=BASE_HEADERS, catch_response=True) as resp:
            if resp.status_code in (200, 201):
                data = resp.json()
                self.audit_id = data.get("id")
                resp.success()
            else:
                resp.failure(f"Create audit failed: {resp.status_code} {resp.text[:200]}")

    @task(6)
    def get_audit_details(self):
        if self.audit_id:
            self.client.get(f"/api/v1/audits/{self.audit_id}", headers=BASE_HEADERS)

    @task(4)
    def create_meeting(self):
        if not self.audit_id:
            return
        payload = {
            "audit_id": self.audit_id,
            "meeting_type": random.choice(["pre_scoping", "kickoff", "comments_discussion"]),
            "title": f"Load Test Meeting {random_string()}",
            "meeting_date": "2026-01-15T10:00:00",
        }
        self.client.post("/api/v1/meetings", json=payload, headers=BASE_HEADERS)

    @task(3)
    def get_meetings(self):
        if self.audit_id:
            self.client.get(f"/api/v1/meetings?audit_id={self.audit_id}", headers=BASE_HEADERS)

    @task(3)
    def list_evidence(self):
        if self.audit_id:
            self.client.get(f"/api/v1/evidence?audit_id={self.audit_id}", headers=BASE_HEADERS)

    @task(2)
    def get_findings(self):
        if self.audit_id:
            self.client.get(f"/api/v1/findings?audit_id={self.audit_id}", headers=BASE_HEADERS)

    @task(2)
    def get_approval_status(self):
        if self.audit_id:
            self.client.get(f"/api/v1/meetings/approvals/check/{self.audit_id}/planning", headers=BASE_HEADERS)

    @task(1)
    def get_fieldwork_progress(self):
        if self.audit_id:
            self.client.get(f"/api/v1/fieldwork/progress/{self.audit_id}", headers=BASE_HEADERS)

    @task(1)
    def get_templates(self):
        self.client.get("/api/v1/templates", headers=BASE_HEADERS)


class AURAAdmin(FastHttpUser):
    wait_time = between(2, 5)
    max_retries = 3

    def on_start(self):
        self.token = None
        self._login()
        if self.token:
            BASE_HEADERS["Authorization"] = f"Bearer {self.token}"
        else:
            self.environment.runner.quit()

    def _login(self):
        response = self.client.post("/api/v1/auth/login", json={
            "username": "admin.super",
            "password": "ChangeMe!"
        }, headers=BASE_HEADERS)
        if response.status_code == 200:
            self.token = response.json().get("token")

    @task(5)
    def get_all_users(self):
        self.client.get("/api/v1/users", headers=BASE_HEADERS)

    @task(3)
    def create_user(self):
        payload = {
            "email": f"loadtest_{random_string()}@ecobank.com",
            "username": f"load_{random_string()}",
            "firstName": "Load",
            "lastName": "Test",
            "password": "TempP@ss123",
            "role": random.choice(["auditor", "audit_head"]),
            "department": random.choice(["IT", "Finance", "Operations"]),
        }
        with self.client.post("/api/v1/users", json=payload, headers=BASE_HEADERS, catch_response=True) as resp:
            if resp.status_code in (200, 201):
                resp.success()
            else:
                resp.failure(f"Create user failed: {resp.status_code} {resp.text[:100]}")

    @task(2)
    def get_audit_plan(self):
        self.client.get("/api/v1/integrations/arat/audit-plan/2026", headers=BASE_HEADERS)

    @task(2)
    def get_capacity(self):
        self.client.get("/api/v1/integrations/arat/capacity/2026", headers=BASE_HEADERS)

    @task(1)
    def health_check(self):
        self.client.get("/health")


class AIHeavyUser(FastHttpUser):
    wait_time = between(5, 10)
    max_retries = 3

    def on_start(self):
        self.token = None
        self.audit_id = None
        self._login()
        if self.token:
            BASE_HEADERS["Authorization"] = f"Bearer {self.token}"
        else:
            self.environment.runner.quit()

    def _login(self):
        response = self.client.post("/api/v1/auth/login", json={
            "username": "admin.super",
            "password": "ChangeMe!"
        }, headers=BASE_HEADERS)
        if response.status_code == 200:
            self.token = response.json().get("token")

    @task(1)
    def ai_generate_scope_justification(self):
        if self.audit_id:
            # AI task — Ollama may not be running in CI; treat non-5xx as success
            with self.client.post(
                f"/api/v1/audits/{self.audit_id}/generate-scope-justification",
                json={"audit_type": "iso_27001"},
                headers=BASE_HEADERS,
                catch_response=True,
            ) as resp:
                if resp.status_code < 500:
                    resp.success()
                else:
                    resp.failure(f"Scope justification 5xx: {resp.status_code}")

    @task(1)
    def ai_generate_discussion_points(self):
        if self.audit_id:
            with self.client.post(
                f"/api/v1/chat/",
                json={
                    "message": "Generate discussion points for access control and data protection",
                    "audit_id": self.audit_id,
                },
                headers=BASE_HEADERS,
                catch_response=True,
            ) as resp:
                if resp.status_code < 500:
                    resp.success()
                else:
                    resp.failure(f"Discussion points 5xx: {resp.status_code}")

    @task(1)
    def get_report_list(self):
        self.client.get("/api/v1/reports", headers=BASE_HEADERS)

    @task(1)
    def get_system_stats(self):
        self.client.get("/api/v1/system/statistics", headers=BASE_HEADERS)


@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    logger.info("AURA Load Test Starting...")
    logger.info(f"Target: {environment.host}")


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    logger.info("AURA Load Test Completed")
    if environment.stats.total.fail_ratio > 0.05:
        logger.warning(f"High failure rate: {environment.stats.total.fail_ratio:.1%}")
