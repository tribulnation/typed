# Environment Variables

| Variable | Required | Description |
|---|---|---|
| `KUCOIN_API_KEY` | for authenticated use | KuCoin API key. |
| `KUCOIN_API_SECRET` | for authenticated use | KuCoin API secret. |
| `KUCOIN_API_PASSPHRASE` | for authenticated use | KuCoin API passphrase, set when the key was created. |

All three fall back to a constructor argument of the same name
(`KuCoin.new(api_key=..., api_secret=..., api_passphrase=...)`), and all three are
skipped entirely for a `KuCoin.new(public=True)` client. None are read from anywhere but
the environment or the constructor call — keep them in an untracked `.env` file or your
process's own secret store.

## Dedicated Hosts

| Variable | Description |
| --- | --- |
| `KUCOIN_HOSTS` | Hostnames KuCoin assigned your account (e.g. a colocation setup) in place of the public ones, as comma-separated `connection=hostname` pairs. |

Connections: `rest` (`api.kucoin.com`, Classic and UTA REST), `futures_rest`
(`api-futures.kucoin.com`), `broker_rest` (`api-broker.kucoin.com`), `spot_ws` and
`futures_ws` (the Classic Spot/Margin and Futures WebSockets: the host the bullet token
names is replaced, its path and token kept), `uta_private_ws` (`wsapi-push.kucoin.com`),
`trade_ws` and `uta_trade_ws` (Classic and UTA order entry, both `wsapi.kucoin.com`
publicly). Connections left out keep the public host. The constructor's `hosts` argument
(`KuCoin.new(hosts={'futures_rest': '...'})`) takes precedence; an unknown connection name
is a `ValueError`.

## HTTP Proxy Environment

| Variable | Description |
| --- | --- |
| `HTTP_PROXY` | Proxy URL for HTTP destinations. |
| `HTTPS_PROXY` | Proxy URL for HTTPS destinations. |
| `ALL_PROXY` | Fallback proxy URL when a scheme-specific variable is absent. |
| `NO_PROXY` | Comma-separated hosts or URLs that bypass environment proxies. |

HTTPX reads these by default. See [HTTP Timeouts and Proxies](async-usage.md#http-timeouts-and-proxies)
for explicit proxy configuration and `trust_env=False`.
