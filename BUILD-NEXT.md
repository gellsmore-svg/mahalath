# Current direction

24 December 2026. This replaces every earlier tranche, which is in [`docs/history/`](docs/history).

- `main` now holds the scoped discovery of meanings (#30 and #31).
- [#32](https://github.com/gellsmore-svg/mahalath/pull/32) adds a sense profile and is separate.
- Issues #22 to #25 concern how grounded definitions are agreed and recorded.
- The product model is an open proposal, and its canonical records hold no Intent yet.

## Who uses this

It is a product in its own right. In the Digital Mind programme it is used by [Abigail](https://github.com/gellsmore-svg/Abigail), which develops understanding,
and it may be used by [Jethro](https://github.com/gellsmore-svg/Jethro), which represents and relates tasks. Several people and assistants work at once, so check the open
pull requests first and do not build something twice. Take up a change when a real use shows the need, and keep it general.

Each consumer names the exact revision it runs: [Abigail's](https://github.com/gellsmore-svg/Abigail/blob/main/src/abigail/data/suppliers.json),
[Jethro's](https://github.com/gellsmore-svg/Jethro/blob/main/suppliers.lock.json). Changing `main` here does not change them.
