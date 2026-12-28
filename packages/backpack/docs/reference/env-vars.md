# Environment Variables

| Variable | Argument | Needed for |
| --- | --- | --- |
| `BACKPACK_API_SECRET` | `api_secret` | everything but public data |

`Backpack.new()` reads it when `api_secret` is not passed. With `public=True` it is not read. See
[API Keys Setup](../api-keys.md).
