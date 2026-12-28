# What Has Been Tried

Phoenix has no testnet, so using this client to trade means using real money. This page says what
has been called for real and what has not, as of December 28, 2026.

## Works Against the Live API

- Every public read of `exchange`, `trader` and `history`.
- Nine of the ten WebSocket channels, with messages.
- Logging in with a wallet's key, renewing the session and logging out.
- The API's instruction builders, `trader.build_*`, except the collateral swap.

## Works on Mainnet

Orders have run on mainnet once, on December 28, 2026, in small sizes and only in SOL:

- giving a separate key the right to trade, signed in a browser wallet;
- with that key: a limit order and its cancel, a market order that filled, and a reduce-only market
  order that closed the position;
- following each transaction to its receipt, and reading its events;
- reading the account with `contract.views`.

A withdrawal by that key was refused in a simulation on mainnet, with `IncorrectAuthority`.

## Works Against Phoenix's Programs on a Local Copy

The real programs, with copies of the public mainnet accounts, in a local Solana virtual machine:

- registering, depositing, withdrawing and transferring;
- limit and market orders, cancels, conditional orders, stop losses and TWAP orders;
- a separate trading key, which was refused a withdrawal;
- reading receipts, and the views of `contract.views`.

There, Phoenix's signature on a registration was not checked, and only the first order of a TWAP ran,
since a service of Phoenix sends the others.

## Never Done on Mainnet

**Nothing else has been sent to mainnet by this client:** no registration, deposit, withdrawal or
transfer, no conditional or TWAP order, no isolated margin, and no market but SOL. Fees, network
congestion and real nodes may behave differently from the local copy. Begin with an amount you can
lose, and check each step in the [Phoenix app](https://phoenix.trade) or in a Solana explorer.

These calls change an account and have not been made:

- `exchange.submit_register_trader` and `invite.activate`, which open an account
- `notifications.ack` and `notifications.ack_up_to`

These were not seen to succeed, because they need a wallet with a Phoenix account or another kind of login:

- `trader.build_collateral_swap`
- `notifications.list` and the messages of `streams.notifications`
- `auth.login_privy`, `auth.service_challenge` and `auth.login_service`

## Never Seen in a Reply

Some types come from Phoenix's documentation or its official SDK, because no reply had them. If one
is wrong, the call raises `ValidationError`; pass `validate=False` to get the data as it came.

- Splines, Phoenix's on-chain market makers, in `trader.state`, `streams.trader_state` and `exchange.orderbook`
- Most changes in `streams.exchange`: only those of the collateral assets were seen
- The `events` of `streams.spot_collateral_stats`, and the `terminalEvents` and `completedEvents` of `streams.twap`
- Backstop liquidations, and any entry in `history.corrections`
