# Working on Mahalath

Mahalath tells meanings apart: several senses of a term, in context, with their provenance. It is useful by itself. [Abigail](https://github.com/gellsmore-svg/Abigail) and
[Jethro](https://github.com/gellsmore-svg/Jethro) are among its present or intended consumers.

Read [BUILD-NEXT.md](BUILD-NEXT.md) for the current direction. It is the only one. [`docs/history/`](docs/history) holds earlier
directions, which explain decisions and give no instructions.

## Principles

- Offer candidate senses in context. Do not decide which one the speaker meant when the evidence leaves it open.
- Start from the latest `main` and open a pull request. Graham decides merges to `main`. Do not force-push or reset others' work.
- Change the product model only through SCL's model service. Never claim an approval that nobody gave.
- Say what was really run, and keep failed attempts. Add no unattended work or recurring model cost without being asked.

## Checks

```bash
python -m pip install -e ".[dev,web,hoglah]" "galeed @ git+https://github.com/gellsmore-svg/galeed" ruff
ruff check src tests
pytest -q
```
