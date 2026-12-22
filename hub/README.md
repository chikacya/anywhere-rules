# Community plugin catalog

`community.json` is a manually maintained catalog of third-party native Anywhere modules. Add a plugin only with its author's permission. Installation and updates use the author's original HTTPS `.amod` URL; do not mirror or modify the module here.

The version 1 JSON object has a `version` of `1` and a `plugins` array. Each entry contains these nonempty, trimmed strings:

| Field | Meaning |
| --- | --- |
| `id` | Stable, unique lowercase identifier using letters, digits, dots and hyphens; retain it when metadata or URLs change. |
| `name` | Plugin display name. |
| `author` | Author attribution. |
| `homepage` | HTTPS project homepage. |
| `description` | Short plugin description. |
| `url` | Author's HTTPS subscription URL whose path ends in `.amod`; query parameters are allowed. |
| `icon` | Optional HTTPS image URL. The Hub uses its own logo when this field is omitted or the image cannot be loaded. |

All URLs must have a host, contain no credentials or fragment, and contain no whitespace. Run `python3 scripts/build_hub_catalog.py` to validate the catalog and rebuild the existing Hub catalogs. The generator validates `community.json` without rewriting it; changing the file also triggers the Hub catalog workflow.

## Proposing a plugin

The author or a maintainer acting with the author's permission can open a pull request adding an entry to `hub/community.json`. Include the permission record or link, the project homepage, and confirmation that the subscription URL is maintained by the author. The catalog workflow validates the entry on the pull request; a maintainer reviews the listing and merges it. The module remains hosted and updated by its author. Existing IDs should not be changed when a link or display name changes.
