# inventory

A small, dependency-free toolkit for processing plain-text order files:

- `inventory.parser` parses `SKU, QUANTITY, UNIT_PRICE` order lines.
- `inventory.pricing` applies discounts and tax with cent-level rounding.
- `inventory.stock` tracks on-hand and reserved stock per SKU.
- `inventory.report` summarizes revenue and units sold.
- `inventory.shipping` quotes shipping by weight tier and zone, with free shipping over a threshold.
- `inventory.tax` computes sales tax per region and product category.
- `inventory.coupons` validates and applies percentage and fixed-amount coupons.

## Running the tests

```sh
python -m pytest -q
```

Only the standard library and `pytest` are required.
