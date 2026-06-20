"""HTTP client for the Env Vault API."""
import os
import json
from pathlib import Path
from typing import Optional
import urllib.request
import urllib.error


class VaultClient:
    """Simple HTTP client for Env Vault API."""

    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip("/")
        self.token: Optional[str] = None
        self.config_dir = Path.home() / ".env-vault"

    def _request(self, method: str, path: str, body: dict = None) -> dict:
        url = f"{self.base_url}{path}"
        data = json.dumps(body).encode() if body else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            detail = e.read().decode()
            try:
                detail = json.loads(detail).get("detail", detail)
            except json.JSONDecodeError:
                pass
            raise RuntimeError(f"API Error ({e.code}): {detail}")

    def login(self, email: str, password: str):
        data = self._request("POST", "/api/auth/login", {"email": email, "password": password})
        self.token = data["access_token"]
        # Save token
        self.config_dir.mkdir(parents=True, exist_ok=True)
        (self.config_dir / "token").write_text(self.token)
        print(f"  ✅ Logged in as {email}")
        return data

    def register(self, email: str, password: str, name: str):
        data = self._request("POST", "/api/auth/register", {
            "email": email, "password": password, "name": name
        })
        self.token = data["access_token"]
        self.config_dir.mkdir(parents=True, exist_ok=True)
        (self.config_dir / "token").write_text(self.token)
        print(f"  ✅ Registered and logged in as {email}")
        return data

    def load_token(self):
        token_path = self.config_dir / "token"
        if token_path.exists():
            self.token = token_path.read_text().strip()

    def list_projects(self) -> list:
        return self._request("GET", "/api/projects")

    def create_project(self, name: str, description: str = "") -> dict:
        return self._request("POST", "/api/projects", {"name": name, "description": description})

    def list_environments(self, project_id: str) -> list:
        return self._request("GET", f"/api/projects/{project_id}/envs")

    def get_vars(self, project_id: str, env_name: str) -> dict:
        return self._request("GET", f"/api/projects/{project_id}/envs/{env_name}/vars")

    def put_vars(self, project_id: str, env_name: str, encrypted_data: str, nonce: str, tag: str, key_id: str):
        return self._request("PUT", f"/api/projects/{project_id}/envs/{env_name}/vars", {
            "encrypted_data": encrypted_data,
            "nonce": nonce,
            "tag": tag,
            "key_id": key_id,
        })

    def get_history(self, project_id: str, env_name: str) -> list:
        return self._request("GET", f"/api/projects/{project_id}/envs/{env_name}/history")
