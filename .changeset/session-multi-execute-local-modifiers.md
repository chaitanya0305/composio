---
'@composio/core': patch
'@composio/slim': patch
---

When a session has local (custom) tools, `session.tools({ beforeExecute, afterExecute })` now runs both modifiers once around the whole `COMPOSIO_MULTI_EXECUTE_TOOL` call, local items included. This matches the Python SDK. Before, a call whose items were all local skipped both modifiers, and in a call that mixed local and remote items the modifiers only saw the remote half.
