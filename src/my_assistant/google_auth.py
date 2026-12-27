from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from mcp.server.mcpserver.exceptions import ToolError

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]
CLIENT_PATH = Path("credentials.json")
TOKEN_PATH = Path("token.json")
LOGIN_HELP = "Google login needed. Run: uv run python -m my_assistant.google_auth"


def login() -> None:
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_PATH), SCOPES)
    credentials = flow.run_local_server(port=0)
    TOKEN_PATH.write_text(credentials.to_json())


def get_credentials() -> Credentials:
    if not TOKEN_PATH.exists():
        raise ToolError(LOGIN_HELP)

    credentials = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
    if not credentials.valid:
        try:
            credentials.refresh(Request())
        except RefreshError as error:
            raise ToolError(LOGIN_HELP) from error
        TOKEN_PATH.write_text(credentials.to_json())
    return credentials


if __name__ == "__main__":
    login()
    print("Google login saved")