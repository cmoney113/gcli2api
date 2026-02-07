
import httpx
import os
import json
from typing import Optional, List, Dict, Any, Union

class ApiClient:
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip('/')
        self.token = token
        self.headers = {"Authorization": f"Bearer {token}"}
        self.client = httpx.Client(base_url=self.base_url, headers=self.headers, timeout=30.0)

    def update_base_url(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        self.client.base_url = self.base_url

    def update_token(self, token: str):
        self.token = token
        self.headers["Authorization"] = f"Bearer {token}"
        self.client.headers.update(self.headers)

    def check_connection(self) -> bool:
        try:
            r = self.client.head("/keepalive", timeout=2.0)
            return r.status_code == 200
        except:
            return False

    def get_creds_status(self, offset: int = 0, limit: int = 50, mode: str = "geminicli",
                         status_filter: str = "all", error_code_filter: str = "all",
                         cooldown_filter: str = "all", preview_filter: str = "all") -> Dict[str, Any]:
        params = {
            "offset": offset,
            "limit": limit,
            "mode": mode,
            "status_filter": status_filter,
            "error_code_filter": error_code_filter,
            "cooldown_filter": cooldown_filter,
            "preview_filter": preview_filter
        }
        r = self.client.get("/creds/status", params=params)
        r.raise_for_status()
        return r.json()

    def upload_creds(self, file_path: str, mode: str = "geminicli") -> Dict[str, Any]:
        filename = os.path.basename(file_path)
        with open(file_path, "rb") as f:
            files = {"files": (filename, f, "application/json" if filename.endswith(".json") else "application/zip")}
            params = {"mode": mode}
            r = self.client.post("/creds/upload", files=files, params=params)
            r.raise_for_status()
            return r.json()

    def cred_action(self, filename: str, action: str, mode: str = "geminicli") -> Dict[str, Any]:
        data = {"filename": filename, "action": action}
        params = {"mode": mode}
        r = self.client.post("/creds/action", json=data, params=params)
        r.raise_for_status()
        return r.json()

    def cred_batch_action(self, filenames: List[str], action: str, mode: str = "geminicli") -> Dict[str, Any]:
        data = {"filenames": filenames, "action": action}
        params = {"mode": mode}
        r = self.client.post("/creds/batch-action", json=data, params=params)
        r.raise_for_status()
        return r.json()

    def fetch_email(self, filename: str, mode: str = "geminicli") -> Dict[str, Any]:
        params = {"mode": mode}
        r = self.client.post(f"/creds/fetch-email/{filename}", params=params)
        r.raise_for_status()
        return r.json()

    def refresh_all_emails(self, mode: str = "geminicli") -> Dict[str, Any]:
        params = {"mode": mode}
        # This might take a while, increase timeout
        r = self.client.post("/creds/refresh-all-emails", params=params, timeout=120.0)
        r.raise_for_status()
        return r.json()

    def deduplicate_emails(self, mode: str = "geminicli") -> Dict[str, Any]:
        params = {"mode": mode}
        r = self.client.post("/creds/deduplicate-by-email", params=params)
        r.raise_for_status()
        return r.json()

    def verify_project(self, filename: str, mode: str = "geminicli") -> Dict[str, Any]:
        params = {"mode": mode}
        r = self.client.post(f"/creds/verify-project/{filename}", params=params, timeout=60.0)
        r.raise_for_status()
        return r.json()

    def test_credential(self, filename: str, mode: str = "geminicli") -> Dict[str, Any]:
        params = {"mode": mode}
        r = self.client.post(f"/creds/test/{filename}", params=params, timeout=60.0)
        # Note: 429 might be returned as a valid status code in the response body structure
        # or as HTTP status. The API route returns JSON even for errors.
        # But httpx raise_for_status raises on 4xx/5xx.
        # We should check if we want to handle exceptions manually.
        # The backend route returns JSONResponse with status_code=status_code.
        # So if test fails with 403, we get 403.
        # Let's catch HTTPError and try to return json if present
        try:
            r.raise_for_status()
        except httpx.HTTPStatusError as e:
            # Try to return the error JSON
            try:
                return e.response.json()
            except:
                raise e
        return r.json()

    def get_credential_errors(self, filename: str, mode: str = "geminicli") -> Dict[str, Any]:
        params = {"mode": mode}
        r = self.client.get(f"/creds/errors/{filename}", params=params)
        r.raise_for_status()
        return r.json()
