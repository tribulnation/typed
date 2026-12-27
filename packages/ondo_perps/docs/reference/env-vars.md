# Environment Variables

`OndoPerps.new()` reads these variables when you pass no credentials.

| Production | Sandbox | Argument |
| --- | --- | --- |
| `ONDO_PERPS_API_KEY` | `ONDO_PERPS_SANDBOX_API_KEY` | `api_key` |
| `ONDO_PERPS_API_SECRET` | `ONDO_PERPS_SANDBOX_API_SECRET` | `api_secret` |

```bash
# .env
ONDO_PERPS_API_KEY="your_api_key"
ONDO_PERPS_API_SECRET="your_api_secret"
```

- The key and the secret go together: one without the other raises `AuthError`.
- If you pass any credential, a `token` included, the environment is not read at all.
- With `public=True` nothing is read.

See [Authenticated Setup](../authenticated-setup.md) for where the values come from.
