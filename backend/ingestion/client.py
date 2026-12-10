"""Serialized, cached Action API requests. Every HTTP attempt spends budget."""

import asyncio
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import httpx
from backend.storage.store import Store

WIKIPEDIA = "https://en.wikipedia.org/w/api.php"
WIKIDATA = "https://www.wikidata.org/w/api.php"


class BudgetExceeded(RuntimeError):
    pass


class OfflineMiss(RuntimeError):
    pass


class UpstreamError(RuntimeError):
    pass


class WikimediaClient:
    def __init__(
        self,
        store: Store,
        *,
        offline=False,
        budget=40,
        interval=None,
        retries=3,
        transport=None,
        sleep=asyncio.sleep,
        pacing_state=None,
    ):
        self.store, self.offline = store, offline
        self.budget, self.requests, self.cache_hits = budget, 0, 0
        self.interval = max(
            0,
            float(
                interval
                if interval is not None
                else os.getenv("ALEPH_REQUEST_INTERVAL", "1")
            ),
        )
        self.retries, self.sleep = retries, sleep
        self.lock = asyncio.Lock()
        self.pacing_state = pacing_state if pacing_state is not None else {}
        self.last_retrieved_at = None
        contact = os.getenv(
            "ALEPH_CONTACT", "local research prototype; contact not configured"
        )
        self.http = httpx.AsyncClient(
            timeout=30,
            transport=transport,
            follow_redirects=False,
            headers={
                "User-Agent": f"ALEPH-Genesis/0.1 ({contact})",
                "Accept": "application/json",
            },
        )

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.http.aclose()

    @staticmethod
    def retry_after(value):
        if not value:
            return 0.0
        try:
            return max(0, float(value))
        except ValueError:
            try:
                return max(
                    0,
                    (
                        parsedate_to_datetime(value) - datetime.now(timezone.utc)
                    ).total_seconds(),
                )
            except (ValueError, TypeError):
                return 0.0

    async def request(self, endpoint: str, params: dict):
        if endpoint not in {WIKIPEDIA, WIKIDATA}:
            raise ValueError("Only official Wikimedia endpoints are allowed")
        params = {"format": "json", "formatversion": 2, "maxlag": 5, **params}
        key = hashlib.sha256(
            json.dumps([endpoint, params], sort_keys=True).encode()
        ).hexdigest()
        # Lock plus cache check deduplicates simultaneous identical requests.
        async with self.lock:
            cached = self.store.cache_entry(key)
            if cached is not None:
                self.cache_hits += 1
                self.last_retrieved_at = cached["retrieved_at"]
                return cached["body"]
            if self.offline:
                raise OfflineMiss(
                    "Response is not cached; disable offline mode to import it"
                )
            for attempt in range(self.retries + 1):
                if self.requests >= self.budget:
                    raise BudgetExceeded(
                        f"HTTP request budget ({self.budget}) exhausted"
                    )
                pause = self.interval - (
                    time.monotonic() - self.pacing_state.get("last_request", 0.0)
                )
                if pause > 0:
                    await self.sleep(pause)
                self.requests += 1
                self.pacing_state["last_request"] = time.monotonic()
                response = None
                try:
                    response = await self.http.get(endpoint, params=params)
                    if response.status_code == 429 or response.status_code >= 500:
                        raise UpstreamError(
                            f"Wikimedia returned HTTP {response.status_code}"
                        )
                    response.raise_for_status()
                    body = response.json()
                    if "error" in body:
                        if body["error"].get("code") in {
                            "maxlag",
                            "ratelimited",
                            "readonly",
                        }:
                            raise UpstreamError(str(body["error"]))
                        raise ValueError(f"Wikimedia API error: {body['error']}")
                    self.store.cache_put(key, body)
                    self.last_retrieved_at = self.store.cache_entry(key)["retrieved_at"]
                    return body
                except (httpx.TransportError, UpstreamError) as error:
                    if attempt == self.retries:
                        raise UpstreamError(str(error)) from error
                    delay = max(
                        2**attempt,
                        self.retry_after(response.headers.get("Retry-After"))
                        if response is not None
                        else 0,
                    )
                    await self.sleep(delay)
                except (httpx.HTTPStatusError, json.JSONDecodeError) as error:
                    raise UpstreamError(str(error)) from error
        raise UpstreamError("No response")

    async def search(self, query: str, continuation: int = 0):
        data = await self.request(
            WIKIPEDIA,
            {
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": 10,
                "sroffset": continuation,
                "srnamespace": 0,
            },
        )
        return {
            "results": data.get("query", {}).get("search", []),
            "continue": data.get("continue"),
        }

    async def article(self, title: str):
        params = {
            "action": "query",
            "titles": title,
            "redirects": 1,
            "prop": "info|extracts|links|pageprops|revisions",
            "inprop": "url",
            "exintro": 1,
            "explaintext": 1,
            "plnamespace": 0,
            "pllimit": "max",
            "rvprop": "ids|timestamp",
        }
        result, links, redirects, seen = None, {}, [], set()
        continuation = {}
        while True:
            data = await self.request(WIKIPEDIA, {**params, **continuation})
            pages = data.get("query", {}).get("pages", [])
            if not pages or "missing" in pages[0] or "invalid" in pages[0]:
                raise ValueError(f"Wikipedia article not found: {title}")
            current = pages[0]
            # Keep the initial revision/extract snapshot while collecting link pages.
            result = {
                **{k: v for k, v in current.items() if k != "links"},
                **(result or {}),
            }
            result.setdefault("retrieved_at", self.last_retrieved_at)
            for link in current.get("links", []):
                links[link["title"]] = link
            redirects.extend(data.get("query", {}).get("redirects", []))
            continuation = data.get("continue", {})
            if not continuation.get("plcontinue"):
                break
            continuation = {
                "plcontinue": continuation["plcontinue"],
                "continue": continuation.get("continue", "||"),
            }
            marker = json.dumps(continuation, sort_keys=True)
            if marker in seen:
                raise UpstreamError("Repeated continuation token")
            seen.add(marker)
        return {**result, "links": list(links.values()), "redirects": redirects}

    async def entity(self, qid: str):
        data = await self.request(
            WIKIDATA,
            {
                "action": "wbgetentities",
                "ids": qid,
                "props": "info|labels|descriptions|claims",
                "languages": "en",
            },
        )
        entity = data.get("entities", {}).get(qid, {})
        return (
            {**entity, "_aleph_retrieved_at": self.last_retrieved_at} if entity else {}
        )
