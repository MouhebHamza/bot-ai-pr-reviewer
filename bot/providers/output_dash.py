# File: bot/providers/output_dash.py
import requests
import threading

DASHBOARD_URL = "http://127.0.0.1:8888"

class LocalDashboardProvider:
    def __init__(self, session_id: str, repo_name: str, base_branch: str, head_branch: str = None):
        self.session_id = session_id
        self.repo_name = repo_name
        self.base_branch = base_branch
        self.head_branch = head_branch or "Working Tree"
        
        self._fire_and_forget({
            "status": "idle",
            "repo_name": repo_name,
            "base_branch": base_branch,
            "head_branch": self.head_branch
        })

    def _fire_and_forget(self, payload: dict):
        payload["session_id"] = self.session_id
        def send():
            try:
                requests.post(f"{DASHBOARD_URL}/api/update", json=payload, timeout=1.0)
            except requests.exceptions.RequestException:
                pass 
        # Background thread so it doesn't block the AI
        threading.Thread(target=send, daemon=True).start()

    def update_status(self, status: str):
        self._fire_and_forget({"status": status})

    def push_thought(self, thought: str):
        self._fire_and_forget({"thought": thought})

    def update_cost(self, cost: float):
        self._fire_and_forget({"cost": cost})
        
    def set_diff(self, raw_diff: str):
        self._fire_and_forget({"raw_diff": raw_diff})
        
    def set_commits(self, commits: list):
        self._fire_and_forget({"commits": commits})

    def set_results(self, results: dict):
        # SYNCHRONOUS: We must ensure this arrives before the script exits
        try:
            requests.post(f"{DASHBOARD_URL}/api/update", json={
                "session_id": self.session_id,
                "results": results, 
                "status": "completed"
            }, timeout=3.0)
        except requests.exceptions.RequestException:
            pass

    def finish_session(self):
        # SYNCHRONOUS: Tell the server to save the file to disk before we exit
        try:
            requests.post(f"{DASHBOARD_URL}/api/finish", json={
                "session_id": self.session_id
            }, timeout=3.0)
        except requests.exceptions.RequestException:
            pass