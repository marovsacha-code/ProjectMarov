import json, argparse, os
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv

from models import Event, _V
from strategy import OutputFactory
from helpers import log_calls, retry_on_io, _place, _org, _seance
from utils import dt, dec, int_, lst, fk

class EventError(Exception): pass
class ParseError(EventError): pass
class FileReadError(EventError): pass

@log_calls
@retry_on_io(n=3, delay=0.5)
def parse_events(path: str) -> list[Event]:
    p = Path(path)
    if not p.exists(): raise FileReadError(f"Файл не найден: {path}")
    try: data = json.loads(p.read_text(encoding='utf-8'))
    except json.JSONDecodeError as exc: raise ParseError(f"Некорректный JSON в {path}: {exc}") from exc

    raw = data if isinstance(data, list) else (data.get('data') or {}).get('general') or (data.get('data') or {}).get('events') or [data] if isinstance(data, dict) else []
    if not isinstance(raw, list): raw = [raw] if isinstance(raw, dict) else []

    out: list[Event] = []
    for e in raw:
        if not isinstance(e, dict): continue
        g = e.get('data', {}).get('general', {}) if isinstance(e.get('data'), dict) else e
        org = _org(g.get('organization') or {})
        place = None
        pl = g.get('places')
        if isinstance(pl, list) and pl: place = _place(pl[0])
        if place is None: place = _place(fk(g, 'organizerPlace'))
        seances = [s for s in (_seance(x) for x in (g.get('seances') or [])) if s is not None]
        if not seances and isinstance(pl, list) and pl and isinstance(pl[0], dict):
            seances = [s for s in (_seance(x) for x in (pl[0].get('seances') or [])) if s is not None]
        pmin = fk(g, 'priceMin', 'price_min', 'minPrice', 'price'); pmax = fk(g, 'priceMax', 'price_max', 'maxPrice')
        is_free = g.get('isFree')
        try:
            v = _V(id=str(e.get('id') or g.get('id') or str(uuid4())), name=str(g.get('name','')), category=str(g.get('category','')),
                date_start=dt(fk(g,'dateStart','date_start','startDate')), date_end=dt(fk(g,'dateEnd','date_end','endDate')),
                location=str(g.get('location','')), price_min=dec(pmin), price_max=dec(pmax),
                raw_price_min=str(pmin) if pmin is not None else None, raw_price_max=str(pmax) if pmax is not None else None)
        except Exception as exc: raise ParseError(f"Pydantic-валидация провалена: {exc}") from exc
        out.append(Event(id=v.id, name=v.name, category=v.category,
            date_start=v.date_start, date_end=v.date_end,
            location=v.location, organization=org, age_limit=int_(fk(g,'ageLimit','age_limit','age')),
            description=str(g.get('description','')), tags=lst(g.get('tags')), seances=seances, place=place,
            raw_price_min=v.raw_price_min, raw_price_max=v.raw_price_max,
            price_min=v.price_min, price_max=v.price_max, is_free=is_free if isinstance(is_free, bool) else None))
    if not out: raise ParseError("В файле не найдено ни одного события")
    return out

def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Парсер событий из JSON")
    parser.add_argument("--file", default=os.getenv("EVENTS_FILE"), help="...")
    parser.add_argument("--format", choices=["console","html","json","rich", "map"], default="console")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    if not args.file: parser.error("--file обязателен (или задайте EVENTS_FILE в .env)")
    events = parse_events(args.file)
    if args.format == "map":
        out_path = pathlib.Path(args.file).with_suffix(".map.html")
        out_path.write_text(OutputFactory.create("map").render(events), encoding="utf-8")
        print(f"Карта сохранена: {out_path}")
    else:
        print(OutputFactory.create(args.format).render(events))
    if args.limit is not None: events = events[:args.limit]
    print(OutputFactory.create(args.format).render(events))

if __name__ == "__main__":
    main()

