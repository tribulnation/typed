# Environment Variables

`Bitstamp.new()` reads these variables when you do not pass `api_key` and `api_secret`:

| Variable | Used by | Contents |
|---|---|---|
| `BITSTAMP_API_KEY` | `Bitstamp.new()` | API key |
| `BITSTAMP_API_SECRET` | `Bitstamp.new()` | API secret |
| `BITSTAMP_SANDBOX_API_KEY` | `Bitstamp.new(sandbox=True)` | API key of the sandbox |
| `BITSTAMP_SANDBOX_API_SECRET` | `Bitstamp.new(sandbox=True)` | API secret of the sandbox |

- `Bitstamp.new(public=True)` reads none of them.
- An argument takes precedence over its variable.
- The sandbox never falls back to the production variables, so a production key is not sent there by accident.
- If a value is missing, `Bitstamp.new()` raises `AuthError`.

## Using a `.env` File

The client does not read `.env` files. Load them first, for example with `python-dotenv`:

```bash
# .env
BITSTAMP_API_KEY="your_api_key"
BITSTAMP_API_SECRET="your_api_secret"
```

```python
from dotenv import load_dotenv
from typed_bitstamp import Bitstamp

load_dotenv()

async with Bitstamp.new() as client:
  ...
```

Keep the file out of git.
