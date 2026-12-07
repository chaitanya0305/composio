---
'@composio/python-sdk': patch
---

`tools.get(user_id, tools=[...])` and `get_raw_composio_tools(tools=[...])` now return every requested slug. They followed only the first page of `GET /api/v3/tools`, which holds 20 tools by default, so a list of more than 20 slugs silently lost the rest.
