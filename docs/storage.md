# Query SQLite data

```bash
eve-sd db releases --db ./data/sde.db
eve-sd db release --db ./data/sde.db
eve-sd db datasets --db ./data/sde.db
eve-sd db schema --db ./data/sde.db --dataset types
eve-sd db count --db ./data/sde.db --dataset types
eve-sd db get --db ./data/sde.db --dataset types --key 34
eve-sd db records --db ./data/sde.db --dataset types --limit 10 --offset 0
eve-sd db get --db ./data/sde.db --dataset types --key 34 --localized fr
```

Queries default to the current release. For a retained historical snapshot,
add `--release RELEASE_ID` to `release`, `datasets`, `schema`, `count`, `get`,
or `records`. `db get` converts the key to the dataset's declared integer or
string type and exits with an error if the record is missing. `db records`
returns ordered `[key, record]` pairs; its default page size is 100.
Add `--localized LANGUAGE` to `db get` or `db records` to replace schema-
identified localized objects with strings. The selected language falls back
to English. If neither translation exists, a present optional field becomes
`null` in JSON and a required field becomes `"NotAvailable"`. Omitted fields
remain omitted. This operation checks localized values it uses but does not
validate the full record.
