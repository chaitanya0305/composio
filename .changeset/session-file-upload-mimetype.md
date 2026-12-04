---
'@composio/core': patch
'@composio/slim': patch
'@composio/python-sdk': patch
---

`session.experimental.files.upload()` now takes the MIME type of a local file, or of a buffer uploaded with a `remotePath` / `remote_path`, from the file name's extension. Before, those uploads were always sent as `application/octet-stream`. This is the same lookup that tool-execution uploads already use. An explicit `mimetype` still wins.
