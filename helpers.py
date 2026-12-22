import time, functools, logging
from typing import Any, Callable

from models import Place, Organization, Seance
from utils import dt, dec, lst, fk, flt

LOG = logging.getLogger("events_parser")
LOG.setLevel(logging.INFO)
if not LOG.handlers:
    h = logging.StreamHandler(); h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")); LOG.addHandler(h)


def log_calls(f: Callable) -> Callable:
    @functools.wraps(f)
    def w(*a, **kw):
        t0 = time.time()
        try:
            r = f(*a, **kw); LOG.info("CALL %s -> %r (%.3f s)", f.__name__, r, time.time() - t0); return r
        except Exception as exc:
            LOG.exception("RAISED %s -> %s (%.3f s)", f.__name__, type(exc).__name__, time.time() - t0); raise
    return w


def retry_on_io(n: int = 3, delay: float = 0.5, exc=(OSError, IOError)):
    def dec(f: Callable) -> Callable:
        @functools.wraps(f)
        def w(*a, **kw):
            last = None
            for i in range(1, n + 1):
                try: return f(*a, **kw)
                except exc as e: last = e; time.sleep(delay * (2 ** (i - 1))) if i < n else None
            raise last
        return w
    return dec


def _place(raw: Any) -> Place | None:
    if not isinstance(raw, dict):
        return None
    c = raw.get('coords') or {}

    mp = raw.get('mapPosition') or (raw.get('address') or {}).get('mapPosition') or {}
    coords = mp.get('coordinates') or []
    # guards: coords[0] существует при len>=1, coords[1] — при len>=2
    lat = (c.get('lat') or c.get('latitude')
           or (coords[0] if len(coords) > 0 else None)
           or raw.get('latitude') or raw.get('lat'))
    lon = (c.get('lon') or c.get('longitude')
           or (coords[1] if len(coords) > 1 else None)
           or raw.get('longitude') or raw.get('lon'))
    addr = (raw.get('address') or {})
    address_str = (addr.get('fullAddress') or addr.get('street') or '')
    return Place(id=str(raw.get('id','')), name=str(raw.get('name','')),
        address=str(address_str),
        latitude=flt(lat), longitude=flt(lon),
        tags=lst(fk(raw,'tags','tag')), gallery=lst(fk(raw,'gallery','galleries')),
        recommendations=lst(fk(raw,'recommendations','recommendation')),
        external_info=dict(raw.get('externalInfo') or raw.get('external_info') or {}),
        video_hostings=lst(fk(raw,'videoHostings','videoHosting','video_hostings')),
        ticket_report=str(raw.get('ticketReport')) if raw.get('ticketReport') is not None else None)

def _org(raw: Any) -> Organization | None:
    if not isinstance(raw, dict): return None
    return Organization(id=str(raw.get('id','')), name=str(raw.get('name','')),
        subordination_ids=lst(fk(raw,'subordinationIds','subordinationids')),
        locale_ids=lst(fk(raw,'localeIds','localeids')))


def _seance(raw: Any) -> Seance | None:
    if not isinstance(raw, dict): return None
    return Seance(id=str(raw.get('id','')), start=dt(raw.get('start')), end=dt(raw.get('end')),
        raw_price_min=str(raw.get('priceMin')) if raw.get('priceMin') is not None else None,
        raw_price_max=str(raw.get('priceMax')) if raw.get('priceMax') is not None else None,
        price_min=dec(raw.get('priceMin')), price_max=dec(raw.get('priceMax')))
