# Fake Documents

This folder contains fully fictional contact-center knowledge base documents for the demo.

## Schema

Each JSON file in `fake_docs/docs/` includes:

- `doc_id` (string, unique)
- `title`
- `doc_type` in `{policy, playbook, faq, script}`
- `product` in `{wealth, retail, markets}`
- `region` in `{IN, US, EU, UK}`
- `risk_level` in `{low, med, high}`
- `last_updated` (ISO date)
- `source` like `kb:kyc:001`
- `text` (fictional content)

No real bank documents or customer data are used.