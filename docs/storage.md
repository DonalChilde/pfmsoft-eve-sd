# Query SQLite data

```bash
eve-sd db releases --db ./data/sde.db
eve-sd db release --db ./data/sde.db
eve-sd db datasets --db ./data/sde.db
eve-sd db schema --db ./data/sde.db --dataset types
eve-sd db count --db ./data/sde.db --dataset types
eve-sd db get --db ./data/sde.db --dataset types --key 34
eve-sd db records --db ./data/sde.db --dataset types --limit 10 --offset 0
```

Queries default to the current release. For a retained historical snapshot,
add `--release RELEASE_ID` to `release`, `datasets`, `schema`, `count`, `get`,
or `records`. `db get` converts the key to the dataset's declared integer or
string type and exits with an error if the record is missing. `db records`
returns ordered `[key, record]` pairs; its default page size is 100.
