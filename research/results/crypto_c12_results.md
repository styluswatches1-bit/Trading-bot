# Crypto backtest c12: do limit orders really save money?

Run 2026-12-11 17:10 UTC. Live 20/10 breakout, decided at the 00:00 UTC close. Market = 0.8% at the close price; ideal limit = 0.4% at the close price (c10's assumption); real limit = 0.4% only if hourly prices trade through the order within W hours, else a market order after W hours. Coinbase hourly prices. Pass rules were fixed in the script before it ran.



Not on Coinbase (skipped): TRX



## live (BTC/ETH/SOL)

- **market**: avg cost per trade 0.80% over 306 trades | 2019-2020 +235% (worst drop -34%, 2 coins) | 2021-2022 +119% (worst drop -42%, 2 coins) | 2023-now +392% (worst drop -34%, 3 coins)

- **ideal limit**: avg cost per trade 0.40% over 306 trades | 2019-2020 +281% (worst drop -33%, 2 coins) | 2021-2022 +140% (worst drop -41%, 2 coins) | 2023-now +519% (worst drop -31%, 3 coins)

- **real limit**: avg cost per trade 0.46% over 306 trades, limit filled 97% | 2019-2020 +258% (worst drop -36%, 2 coins) | 2021-2022 +140% (worst drop -41%, 2 coins) | 2023-now +491% (worst drop -32%, 3 coins)

- **W=2h**: avg cost per trade 0.51% over 306 trades, limit filled 93% | 2019-2020 +256% (worst drop -35%, 2 coins) | 2021-2022 +139% (worst drop -41%, 2 coins) | 2023-now +487% (worst drop -32%, 3 coins)

- **W=24h**: avg cost per trade 0.45% over 306 trades, limit filled 99% | 2019-2020 +264% (worst drop -36%, 2 coins) | 2021-2022 +140% (worst drop -41%, 2 coins) | 2023-now +494% (worst drop -31%, 3 coins)

- **BUF=0%**: avg cost per trade 0.43% over 306 trades, limit filled 99% | 2019-2020 +266% (worst drop -35%, 2 coins) | 2021-2022 +140% (worst drop -41%, 2 coins) | 2023-now +507% (worst drop -31%, 3 coins)

- **BUF=0.2%**: avg cost per trade 0.55% over 306 trades, limit filled 91% | 2019-2020 +256% (worst drop -36%, 2 coins) | 2021-2022 +140% (worst drop -41%, 2 coins) | 2023-now +458% (worst drop -32%, 3 coins)

- (a) cheaper per trade than market: PASS (0.46% vs 0.80%) | (b) more money than market in every period: PASS | (c) all neighbors cheaper than market: PASS

- Share of c10's ideal saving that survives real fills: 84%



## basket

- **market**: avg cost per trade 0.80% over 1617 trades | 2019-2020 +149% (worst drop -29%, 5 coins) | 2021-2022 +76% (worst drop -47%, 13 coins) | 2023-now +81% (worst drop -44%, 19 coins)

- **ideal limit**: avg cost per trade 0.40% over 1617 trades | 2019-2020 +183% (worst drop -27%, 5 coins) | 2021-2022 +94% (worst drop -42%, 13 coins) | 2023-now +127% (worst drop -40%, 19 coins)

- **real limit**: avg cost per trade 0.49% over 1617 trades, limit filled 97% | 2019-2020 +172% (worst drop -28%, 5 coins) | 2021-2022 +92% (worst drop -43%, 13 coins) | 2023-now +117% (worst drop -41%, 19 coins)

- **W=2h**: avg cost per trade 0.53% over 1617 trades, limit filled 94% | 2019-2020 +166% (worst drop -29%, 5 coins) | 2021-2022 +92% (worst drop -43%, 13 coins) | 2023-now +113% (worst drop -41%, 19 coins)

- **W=24h**: avg cost per trade 0.51% over 1617 trades, limit filled 98% | 2019-2020 +174% (worst drop -29%, 5 coins) | 2021-2022 +93% (worst drop -43%, 13 coins) | 2023-now +115% (worst drop -40%, 19 coins)

- **BUF=0%**: avg cost per trade 0.44% over 1617 trades, limit filled 99% | 2019-2020 +177% (worst drop -28%, 5 coins) | 2021-2022 +94% (worst drop -42%, 13 coins) | 2023-now +123% (worst drop -40%, 19 coins)

- **BUF=0.2%**: avg cost per trade 0.58% over 1617 trades, limit filled 92% | 2019-2020 +168% (worst drop -28%, 5 coins) | 2021-2022 +87% (worst drop -44%, 13 coins) | 2023-now +105% (worst drop -42%, 19 coins)

- (a) cheaper per trade than market: PASS (0.49% vs 0.80%) | (b) more money than market in every period: PASS | (c) all neighbors cheaper than market: PASS

- Share of c10's ideal saving that survives real fills: 78%



**c12 VERDICT: PASS** - limit orders keep a real saving after missed fills.

Research only: no bot, rule or fee setting was changed. Any change needs Wyatt's OK.
