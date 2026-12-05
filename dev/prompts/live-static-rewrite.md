# Live Static Rewrite

Eve online is changing the way it offers access to the SDE, and this will lead to a complete rewrite of eve-sd.

use python 3.15

The SDE is now available over HTTP, instead of as a downloaded zip file. It also now has a defined schema for each dataset. This will make some things much easier, like generating TypedDicts for each dataset, and reporting on the schema of the datasets. The data is now offered in JSONL/JSON and FlatBuffer, but not YAML. Eve-sd will use the JSON version.


some references:
- https://developers.eveonline.com/blog/the-sde-over-http-static-data-dynamically - a blog post about the change.
- https://developers.eveonline.com/docs/services/static-data/ - The official documentation.
- https://sde.evetech.net - lists the tenants. See example at dev/prompts/example-data/tenants.json
- https://sde.evetech.net/tranquility/ - lists the releases, newest first. See example at dev/prompts/example-data/latest.json
- https://sde.evetech.net/tranquility/latest/ - shows the current release: its build number, its release date, and every table with its links. see example at dev/prompts/example-data/release-metadata.json
- dev/prompts/example-data/sde-download-progress.sh  - a bash script to download the latest full sde with schemas.
- dev/tmp/sde - depending on the dev machine, you might find a full copy of the new SDE here.



eve-sd should be able to:
- download the complete sde, with an output format like the above bash scripts.
- provide an api and a cli to a database that contains the downloaded SDE datasets and schemas.
  - the api and cli should provide equivilant functionality for the most part. To achieve this, it seems like the api functions should come first, and then be called by the cli commands.
- The SDE datasets should be available as individual records indexed by "x-sde-key" (from the datasets schema) Most keys will be ints, but some might be strings, as the current implementation shows. This should be verified by scanning all the schemas. I already see one case with _sde.schema.json, and another with translationLanguages.
- Some datasets include a `published` field, and a common operation is to load only the published records. I expect that the individual records will be stored as a JSON binary string, so maybe we can have a separate table to list published/notpublished records? If it is too complicated, we can do the published filtering after the dataset load.
- Not all datasets change with each release. If the version field matches between two releases, the old data is still current. I envision downloading one full set of data, then only downloading the updated datasets when a new release drops. Queries should return only the newest version of the dataset. Old versions dont necessarily have to be purged by the new data automatically. This incremental download might allow us to see datasets in the past if we keep the old data. If we keep the data, we should include the ability to purge the old when we dont need it any more, and just leave the most recent datasets. 
- We should detect datasets that have been removed. This does not happen often. The manifest should be a reliable measure of the SDE state for that release.
- Dataset records in the database should be matched to their release, version, release date, and build number and datasetName.
- eve-sd should be able to report on the freshness of the datasets in a db, compared to the latest available datasets.
- The full release-metadata for releases in the db should be stored in the db. 
- eve-sd should be able to generate Frozen Typed Dict and frozen dataclass definitions for the datasets.

Things eve-sd no longer needs to do:
- scan datasets to determine the schema.
- generate a markdown report on the schemas.
- there is only one input format JSONL/JSON, and one serialization format JSON byte strings. the records will be serialized/deserialized via msgspec.