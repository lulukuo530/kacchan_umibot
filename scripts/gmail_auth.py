"""一次性：開瀏覽器授權 Gmail 唯讀，把 refresh token 存到 GMAIL_TOKEN_FILE。"""

import os
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

from umibot.gmail import SCOPES

flow = InstalledAppFlow.from_client_secrets_file(os.environ["GMAIL_OAUTH_CLIENT_FILE"], SCOPES)
creds = flow.run_local_server(port=0)
token = Path(os.environ["GMAIL_TOKEN_FILE"])
token.touch(mode=0o600)
token.write_text(creds.to_json())
print(f"已存到 {token}")
