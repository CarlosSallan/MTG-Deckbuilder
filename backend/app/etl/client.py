import asyncio
import logging
import time

import httpx

logger = logging.getLogger("deckforge")

HEADERS = {"User-Agent": "DeckForge/0.1", "Accept": "*/*"}
TIMEOUT = httpx.Timeout(10, connect=3)
MAX_ATTEMPTS = 4


class SourceError(Exception):
    pass


def get_retry_after(response):
    # a veces nos dicen cuanto hay que esperar
    value = response.headers.get("Retry-After", "")
    if value.isdigit():
        return min(int(value), 60)
    return 0


class Source:
    def __init__(self, name, wait):
        self.name = name
        self.wait = wait  # segundos entre als preticiones 
        self.next_request = 0
        self.transport = None  # solo lo uso en los tests

    async def wait_turn(self):
        now = time.monotonic()
        if self.next_request < now:
            self.next_request = now
        pause = self.next_request - now
        self.next_request += self.wait
        await asyncio.sleep(pause)

    async def get(self, url):
        for attempt in range(MAX_ATTEMPTS):
            await self.wait_turn()
            pause = 0.5 * 2**attempt  # 0.5, 1, 2...

            try:
                async with httpx.AsyncClient(
                    headers=HEADERS, timeout=TIMEOUT, follow_redirects=True, transport=self.transport
                ) as client:
                    response = await client.get(url)
            except httpx.TransportError as e:
                error = type(e).__name__
            else:
                if response.status_code < 400:
                    return response
                error = f"HTTP {response.status_code}"
                if response.status_code < 500 and response.status_code != 429:
                    # es culpa nuestra, repetir no sirve
                    raise SourceError(f"{self.name}: {error}")
                pause = max(pause, get_retry_after(response))

            logger.warning("%s: %s, intento %s", self.name, error, attempt + 1)
            if attempt < MAX_ATTEMPTS - 1:
                await asyncio.sleep(pause)

        raise SourceError(f"{self.name}: {error} despues de {MAX_ATTEMPTS} intentos")
