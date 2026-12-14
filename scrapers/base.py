"""Utilitaires communs, gestion des délais, User-Agent et structures de résultats."""

from dataclasses import dataclass, field
import random
import time
from typing import Callable, Optional
import requests

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:132.0) Gecko/20100101 Firefox/132.0",
]


@dataclass
class ScrapeResult:
    source: str
    items: list[dict] = field(default_factory=list)
    warning: Optional[str] = None
    blocked: bool = False


ProgressCallback = Callable[[int, str], None]


def random_user_agent() -> str:
    return random.choice(USER_AGENTS)


def polite_delay(min_s: float = 0.8, max_s: float = 1.8) -> None:
    time.sleep(random.uniform(min_s, max_s))


def create_http_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": random_user_agent(),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
            "Accept-Language": "fr-TN,fr;q=0.9,en;q=0.8",
            "Connection": "keep-alive",
        }
    )
    return session
