---
'@composio/core': patch
'@composio/slim': patch
'@composio/python-sdk': patch
---

`toolkits.authorize()` now starts the connection with a Connect Link (`connected_accounts.link()`) instead of the legacy `POST /api/v3/connected_accounts` endpoint. That endpoint returns `400` for Composio-managed OAuth auth configs, which is the auth config `authorize()` creates when the toolkit has none, so the call failed for OAuth toolkits. The returned connection request is unchanged: send the user to its `redirect_url` and wait with `wait_for_connection()` / `waitForConnection()`.
