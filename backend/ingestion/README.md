# Wikimedia ingestion contract

Documentation checked on 2026-12-09 before implementation:

- [Action API etiquette](https://www.mediawiki.org/wiki/API:Etiquette)
- [Wikimedia API rate limits](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits)
- [Maxlag](https://www.mediawiki.org/wiki/Manual:Maxlag_parameter)
- [Query](https://www.mediawiki.org/wiki/API:Query), [Links and continuation](https://www.mediawiki.org/wiki/API:Links), [TextExtracts](https://www.mediawiki.org/wiki/Extension:TextExtracts)
- [Wikidata data access and Action API](https://www.wikidata.org/wiki/Wikidata:Data_access)

Only `https://en.wikipedia.org/w/api.php` and `https://www.wikidata.org/w/api.php` are allowed. The client uses a descriptive `ALEPH-Genesis/0.1` User-Agent; set `ALEPH_CONTACT` to a real contact URL or email for your installation. No credentials or API keys are needed.

Requests are serialized and normally paced one second apart. `ALEPH_REQUEST_INTERVAL` configures the interval. Every HTTP attempt, including a retry, spends the job budget. Cache hits spend no network budget. HTTP 429/5xx, transport failures and retryable API errors use exponential backoff and honor Retry-After seconds or dates. `maxlag=5` is sent. The job has at most three retries per request and a maximum 300-attempt API budget; the default is 20. A very long Retry-After can make an import take a long time; it is never shortened to evade the server.

Each import is explicit: maximum 100 unique articles across the database, maximum 100 in a job, depth 0–3 and queue at most 100. The UI defaults to one article/depth zero/12 attempts. Article search accepts pagination offset. Link pagination follows `plcontinue`; revision history is not crawled. Redirect metadata and canonical IDs are stored. The cache key includes endpoint and canonical parameter serialization. Concurrent identical requests on a client resolve through the same cache/lock; API ingestion jobs are serialized.

Only known concepts/imported articles become graph targets. All outgoing link titles and all Wikidata statements remain in source metadata even when their targets are outside the local universe. Reconciliation resolves known aliases, revisits stored Wikidata statements independent of import order and replaces obsolete raw projections. It does not fetch every Wikidata target or property label.

Offline mode reads only cache. A missing response is reported, never silently replaced with fabricated content. Fully cached imported records are searchable/explorable without contacting Wikimedia. Reaching a budget returns a partial job report; complete earlier articles remain stored, while an incomplete current article stays only in the response cache.

Operate one local server worker. Do not run simultaneous standalone ingestion processes against the same database: the job ceiling and pacing are enforced by the single application process, not a distributed scheduler. Cache refresh/expiry, cancellation and durable background jobs are future work.
