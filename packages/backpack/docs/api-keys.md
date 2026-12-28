# API Keys Setup

Market data needs no key: use `Backpack.new(public=True)`. For your account, create an API key in
Backpack's settings and store its secret:

```bash
# .env
BACKPACK_API_SECRET="your_api_secret"
```

```python
from dotenv import load_dotenv
from typed_backpack import Backpack

load_dotenv()

async with Backpack.new() as client:
  account = await client.account.get()
  print(account['futuresMakerFee'], account['futuresTakerFee'])
```

The secret is all the client needs. It is a private key, and the API key that Backpack shows beside
it is its public half, so the client derives it. The secret signs requests on your machine and is
never sent. You can also pass it as `api_secret`.

## Region

Accounts registered at eu.backpack.exchange use their own host:

```python
from typed_backpack import Backpack

client = Backpack.new(region='eu')
```

Both regions share one address for streams.
