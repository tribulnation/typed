# Environment Variables

`BingX.new()` reads these when you do not pass the argument:

| Variable | Argument | Meaning |
|---|---|---|
| `BINGX_API_KEY` | `api_key` | API key |
| `BINGX_API_SECRET` | `api_secret` | Its secret |

```bash
BINGX_API_KEY="your_api_key"
BINGX_API_SECRET="your_api_secret"
```

- Both are required, unless you use `BingX.new(public=True)`, which reads neither. If one is
  missing, `BingX.new()` raises `AuthError`.
- Each one is read on its own, and also when you pass an empty string or `None`. So a missing value
  in your configuration can silently use the key of the environment.
- Demo trading (`demo=True`) uses the same key and the same variables.
- The client does not read `.env` files. Load yours with `python-dotenv` or your process manager,
  and keep it out of git.
