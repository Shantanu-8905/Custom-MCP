import json
import secrets
import time
from pathlib import Path

import httpx
from google.auth.exceptions import GoogleAuthError, RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from mcp.server.mcpserver.exceptions import ToolError

SERVICES = {
    "calendar": {"name": "Google Calendar", "scope": "https://www.googleapis.com/auth/calendar.readonly"},
    "gmail": {"name": "Gmail", "scope": "https://www.googleapis.com/auth/gmail.readonly"},
}
CLIENT_PATH = Path("credentials.json")
REDIRECT_URL = "http://localhost:8000/google/callback"
LOGIN_SECONDS = 600
waiting_logins: dict[str, tuple[str, Flow, float]] = {}


class LoginProblem(Exception):
    pass


def token_path(service: str) -> Path:
    return Path(f"token_{service}.json")


def is_ready() -> bool:
    return CLIENT_PATH.exists()


def is_connected(service: str) -> bool:
    return token_path(service).exists()


def start_login(service: str) -> str:
    try:
        flow = Flow.from_client_secrets_file(
            str(CLIENT_PATH), [SERVICES[service]["scope"]], redirect_uri=REDIRECT_URL, autogenerate_code_verifier=True
        )
    except (OSError, ValueError) as error:
        raise LoginProblem("credentials.json is missing or is not the file from Google.") from error

    now = time.time()
    for old in [state for state, login in waiting_logins.items() if now - login[2] > LOGIN_SECONDS]:
        del waiting_logins[old]
    state = secrets.token_urlsafe(32)
    url, _ = flow.authorization_url(access_type="offline", prompt="consent select_account", state=state)
    waiting_logins[state] = (service, flow, now)
    return url


def finish_login(state: str, code: str) -> str:
    login = waiting_logins.pop(state, None)
    if login is None or time.time() - login[2] > LOGIN_SECONDS:
        raise LoginProblem("That sign-in has expired. Click Connect again.")
    service, flow, _ = login
    try:
        flow.fetch_token(code=code)
    except Exception as error:
        raise LoginProblem("Google did not complete the sign-in. Click Connect again.") from error
    if not flow.credentials.refresh_token:
        raise LoginProblem("Google did not give lasting access. Click Connect again.")
    token_path(service).write_text(flow.credentials.to_json())
    return service


def disconnect(service: str) -> None:
    path = token_path(service)
    if not path.exists():
        return
    token = json.loads(path.read_text()).get("refresh_token")
    path.unlink()
    if token and not any(is_connected(other) for other in SERVICES):
        try:
            httpx.post("https://oauth2.googleapis.com/revoke", data={"token": token}, timeout=10)
        except httpx.RequestError:
            pass


def get_access_token(service: str) -> str:
    name = SERVICES[service]["name"]
    path = token_path(service)
    if not path.exists():
        raise ToolError(f"{name} is not connected. Ask the user to open Connections in the app and connect it.")

    credentials = Credentials.from_authorized_user_file(str(path))
    if not credentials.valid:
        try:
            credentials.refresh(Request())
        except RefreshError as error:
            path.unlink(missing_ok=True)
            raise ToolError(f"The {name} sign-in has expired. Ask the user to connect it again in Connections.") from error
        except GoogleAuthError as error:
            raise ToolError("Could not reach Google") from error
        path.write_text(credentials.to_json())
    return credentials.token
