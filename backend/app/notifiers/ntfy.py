import httpx

from .. import netguard
from ..netguard import UnsafeURLError
from .errors import NotifierError


def send(title: str, body: str, config: dict) -> None:
    topic = (config.get("topic") or "").strip()
    if not topic:
        raise NotifierError("ntfy topic is not set")

    server = (config.get("server") or "https://ntfy.sh").rstrip("/")
    # Bytes, because a plain str header may only hold ASCII ("À préparer").
    headers = {"Title": title.encode("utf-8")}
    access_token = (config.get("access_token") or "").strip()
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"

    try:
        resp = netguard.request("POST", f"{server}/{topic}", content=body.encode("utf-8"), headers=headers, timeout=10)
        resp.raise_for_status()
    except UnsafeURLError as e:
        raise NotifierError(f"ntfy server: {e}") from None
    except (httpx.HTTPError, httpx.InvalidURL) as e:
        raise NotifierError(f"ntfy error: {e}") from e
