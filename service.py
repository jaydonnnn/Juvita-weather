"""Single-process service: one ingestion loop for all users, no phone API keys."""
from __future__ import annotations
import asyncio
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import logging
import os
from pathlib import Path
import sqlite3
import threading
import time
import httpx
import json
from fastapi import FastAPI, HTTPException, Query, Request, Response
from knmi import RadarRun, iso

UTC = timezone.utc
log = logging.getLogger('juvita.rain')
BASE = 'https://api.dataplatform.knmi.nl/open-data/v1/datasets/radar_forecast/versions/2.0/files'

class Store:
    def __init__(self, directory):
        self.directory = Path(directory); self.directory.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.run = None; self.fetched_at = None; self.filename = None
        self.retry_at = datetime.min.replace(tzinfo=UTC)
        self.last_error = None
        self.fallback_cache = {}
        self.db = sqlite3.connect(self.directory/'state.sqlite', check_same_thread=False)
        self.db.execute('CREATE TABLE IF NOT EXISTS quota (hour TEXT PRIMARY KEY, used INTEGER NOT NULL)')
        self.db.commit()
        path = self.directory/'latest.h5'
        if path.exists():
            try:
                self.run = RadarRun.read(path)
                self.fetched_at = datetime.fromtimestamp(path.stat().st_mtime, UTC)
                self.filename = (self.directory/'filename').read_text()
            except Exception:
                self.last_error = 'Cached run could not be restored'

    def reserve(self):
        # Each attempted KNMI request counts, including failures. 900/hour is
        # below the registered free 1000/hour quota; paid sources are disabled.
        hour = datetime.now(UTC).strftime('%Y-%m-%dT%H')
        with self.lock, self.db:
            self.db.execute('INSERT OR IGNORE INTO quota VALUES (?, 0)', (hour,))
            used = self.db.execute('SELECT used FROM quota WHERE hour=?', (hour,)).fetchone()[0]
            if used >= 900: raise RuntimeError('Free quota hard stop')
            self.db.execute('UPDATE quota SET used=used+1 WHERE hour=?', (hour,))
            self.db.execute('DELETE FROM quota WHERE hour < ?', ((datetime.now(UTC)-timedelta(days=2)).strftime('%Y-%m-%dT%H'),))

    def ingest(self):
        now = datetime.now(UTC)
        if now < self.retry_at: return
        key = os.environ.get('KNMI_API_KEY')
        if not key:
            self.last_error = 'KNMI_API_KEY is not configured'; return
        try:
            with httpx.Client(timeout=60, follow_redirects=False) as client:
                def api(url, params=None):
                    self.reserve()
                    response = client.get(url, params=params, headers={'Authorization':key})
                    if response.status_code == 429:
                        try: wait = max(300, int(response.headers.get('Retry-After', '3600')))
                        except ValueError: wait = 3600
                        self.retry_at = now+timedelta(seconds=wait)
                    response.raise_for_status()
                    return response.json()
                files = api(BASE, {'maxKeys':1,'sorting':'desc','orderBy':'filename'})['files']
                filename = files[0]['filename']
                if filename == self.filename: return
                url = api(BASE+'/'+filename+'/url')['temporaryDownloadUrl']
                if not url.startswith('https://'): raise ValueError('Expected HTTPS download')
                # Signed object URL needs no KNMI Authorization header.
                temporary = self.directory/'incoming.h5'
                with client.stream('GET', url) as response:
                    response.raise_for_status(); count = 0
                    with temporary.open('wb') as output:
                        for chunk in response.iter_bytes():
                            count += len(chunk)
                            if count > 150_000_000: raise ValueError('Unexpectedly large radar file')
                            output.write(chunk)
                candidate = RadarRun.read(temporary)
                if candidate.issued_at > now+timedelta(minutes=5) or now-candidate.issued_at > timedelta(minutes=20):
                    raise ValueError('New radar run is stale or future dated')
                with self.lock:
                    if self.run and candidate.issued_at < self.run.issued_at: return
                    temporary.replace(self.directory/'latest.h5')
                    (self.directory/'filename').write_text(filename)
                    self.run = candidate; self.filename = filename; self.fetched_at = datetime.now(UTC)
                    self.last_error = None
        except Exception as error:
            # Never log keys, signed URLs, or user coordinates.
            self.last_error = type(error).__name__
            self.retry_at = max(self.retry_at, now+timedelta(minutes=5))
            log.warning('KNMI ingestion failed: %s', self.last_error)

    def point(self, lat, lon):
        with self.lock:
            now = datetime.now(UTC)
            if not self.run or now-self.run.issued_at > timedelta(minutes=20) or self.run.dates[-1] <= now:
                raise HTTPException(503, 'No fresh radar forecast', headers={'Retry-After':'300'})
            try: return self.run.forecast(lat, lon, self.fetched_at)
            except ValueError: raise HTTPException(422, 'No radar coverage for this location')

    async def point_with_fallback(self, lat, lon):
        try:
            return self.point(lat, lon)
        except HTTPException as error:
            if error.status_code not in (422, 503):
                raise
        # Open-Meteo supplies 15-minute precipitation amounts. Convert each
        # preceding 15-minute amount to the graph's mm/hour intensity scale.
        key = (round(lat, 3), round(lon, 3))
        now = datetime.now(UTC)
        cached = self.fallback_cache.get(key)
        if cached and cached[0] > now:
            return cached[1]
        try:
            params = {'latitude': lat, 'longitude': lon, 'minutely_15': 'precipitation',
                      'forecast_days': 1, 'timezone': 'UTC'}
            async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
                response = await client.get('https://api.open-meteo.com/v1/forecast', params=params)
                response.raise_for_status()
                payload = response.json()['minutely_15']
            times, values = payload['time'], payload['precipitation']
            intervals = []
            for stamp, value in zip(times, values):
                end = datetime.fromisoformat(stamp).replace(tzinfo=UTC)
                if end <= now or end > now + timedelta(hours=3):
                    continue
                amount = round(max(0.0, float(value or 0.0)), 5)
                intervals.append({'start': iso(end-timedelta(minutes=15)), 'end': iso(end),
                                  'amountMM': amount, 'intensityMMPerHour': round(amount*4, 5)})
            if not intervals:
                raise ValueError('Open-Meteo returned no future intervals')
            result = {'latitude': lat, 'longitude': lon, 'source': 'Open-Meteo 15 min', 'kind': 'model',
                      'issuedAt': iso(now), 'fetchedAt': iso(now), 'validUntil': intervals[-1]['end'],
                      'resolutionMinutes': 15,
                      'attribution': 'Open-Meteo · CC BY 4.0',
                      'attributionURL': 'https://open-meteo.com/', 'intervals': intervals}
            with self.lock:
                self.fallback_cache[key] = (now + timedelta(minutes=10), result)
            return result
        except Exception as error:
            log.warning('Open-Meteo fallback failed: %s', type(error).__name__)
            raise HTTPException(503, 'No fresh precipitation forecast', headers={'Retry-After':'300'})

store = Store(os.environ.get('RAIN_DATA_DIR', './data'))

@asynccontextmanager
async def lifespan(app):
    async def loop():
        while True:
            await asyncio.to_thread(store.ingest)
            await asyncio.sleep(300)
    task = asyncio.create_task(loop())
    yield
    task.cancel()
    try: await task
    except asyncio.CancelledError: pass

app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
requests = defaultdict(deque)

@app.middleware('http')
async def rate_limit(request: Request, call_next):
    # Behind a proxy, configure uvicorn trusted proxy IPs explicitly. Never
    # trust arbitrary X-Forwarded-For headers from the public internet.
    now = time.monotonic(); key = request.client.host if request.client else 'unknown'
    for host in list(requests):
        if not requests[host] or requests[host][-1] < now-60: del requests[host]
    queue = requests[key]
    while queue and queue[0] < now-60: queue.popleft()
    if len(queue) >= 30 or len(requests) > 10000:
        return Response(status_code=429, headers={'Retry-After':'60'})
    queue.append(now)
    response = await call_next(request)
    response.headers['Cache-Control'] = 'private, max-age=60' if response.status_code == 200 else 'no-store'
    return response

@app.get('/health')
def health():
    with store.lock:
        fresh = bool(store.run and datetime.now(UTC)-store.run.issued_at <= timedelta(minutes=20))
        return {'ready':fresh, 'source':'KNMI', 'issuedAt':iso(store.run.issued_at) if store.run else None,
                'lastError':store.last_error, 'paidProvidersEnabled':False}

@app.get('/v1/rain')
async def rain(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180)):
    return await store.point_with_fallback(lat, lon)
