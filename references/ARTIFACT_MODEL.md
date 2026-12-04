# Artifact and cache model

Use artifact identity to avoid redundant work.

A durable artifact record should include:

```json
{
  "artifact_id": "reader-...",
  "type": "reader_artifact",
  "path": "...",
  "source": "doi:10.0000/example",
  "scope": "full-text",
  "producer": "nature-reader",
  "producer_version": {
    "source": "nature",
    "commit": "...",
    "tree_sha": "..."
  },
  "inputs": ["paper-..."],
  "sha256": "...",
  "created_at": "...",
  "tags": []
}
```

A cached artifact is reusable if its semantically relevant inputs and producer version remain compatible. Updating a producer does not force regeneration unless the new task requires the changed behavior or the user chooses to refresh.

Give `hub.py artifact` a `--source` (a DOI, stable paper identifier or absolute local source path) and optionally a `--scope` such as `full-text` or `table-2`. Add any upstream artifact IDs with repeatable `--input` flags. A route with the same `--source` and `--scope` can suggest matching prerequisites. DOI spellings normalize to one key. Prefer a local path when the exact source file matters, or use a versioned paper identifier for a particular revision.

The CLI checks the stored fingerprints of matched files and their local source, when recorded, and returns the matched record with its provenance. Directory records are checked for existence. The Agent still checks the content and capability version if the task depends on those details. Older entries without a source key remain readable and can be used after the Agent verifies their provenance.
