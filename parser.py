import json
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field
from uuid import uuid4


@dataclass
class Place:
    id: str
    name: str
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    tags: List[str] = field(default_factory=list)
    gallery: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    external_info: Dict[str, Any] = field(default_factory=dict)
    video_hostings: List[str] = field(default_factory=list)
    ticket_report: Optional[str] = None

@dataclass
class Seance:
    id: str
    start: datetime
    end: Optional[datetime] = None
    price_min: Optional[Decimal] = None
    price_max: Optional[Decimal] = None
    raw_price_min: Optional[str] = None
    raw_price_max: Optional[str] = None

@dataclass
class Organization:
    id: str
    name: str
    subordination_ids: List[str] = field(default_factory=list)
    locale_ids: List[str] = field(default_factory=list)

@dataclass
class Event:
    id: str
    name: str
    category: str
    date_start: datetime
    date_end: Optional[datetime] = None
    location: Optional[str] = None
    organization: Optional[Organization] = None
    age_limit: Optional[int] = None
    description: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    seances: List[Seance] = field(default_factory=list)
    place: Optional[Place] = None
    raw_price_min: Optional[str] = None
    raw_price_max: Optional[str] = None
    price_min: Optional[Decimal] = None
    price_max: Optional[Decimal] = None


def _parse_datetime(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, (int, float)):

        return datetime.fromtimestamp(float(value))
    s = str(value).strip()
    if not s:
        return None

    try:
        return datetime.fromisoformat(s.replace('Z', '+00:00'))
    except Exception:
        pass

    formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%d.%m.%Y %H:%M:%S",
        "%d.%m.%Y %H:%M",
        "%d.%m.%Y",
        "%Y-%m-%d",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            continue
    return None

def _parse_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(str(value).strip())
    except Exception:
        return None

def _parse_decimal(value: Any) -> Optional[Decimal]:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    s = str(value).strip().replace(',', '.')
    if not s or s.lower() in {"бесплатно", "free", "0", "0.0", "0,0"}:
        return Decimal('0')
    try:
        return Decimal(s)
    except InvalidOperation:
        return None

def _ensure_list(x: Any) -> List[str]:
    if x is None:
        return []
    if isinstance(x, list):
        return [str(i).strip() for i in x if str(i).strip()]
    return [str(x).strip()] if str(x).strip() else []

# ---------- Парсер ----------

def parse_events_from_json(path: str) -> List[Event]:
    with open(path, encoding='utf-8') as f:
        data = json.load(f)


    events_raw = None
    if isinstance(data, list):
        events_raw = data
    elif isinstance(data, dict):
        # ищем по типичным путям
        if 'data' in data and isinstance(data['data'], dict):
            if 'events' in data['data']:
                events_raw = data['data']['events']
            elif 'event' in data['data']:
                events_raw = data['data']['event']
        if events_raw is None:

            events_raw = [data]
    if events_raw is None:
        events_raw = []

    events: List[Event] = []
    for e in events_raw:
        if not isinstance(e, dict):
            continue
        # Организация
        org_raw = e.get('organization') or {}
        org = Organization(
            id=str(org_raw.get('id', '')),
            name=str(org_raw.get('name', '')),
            subordination_ids=_ensure_list(org_raw.get('subordinationIds')),
            locale_ids=_ensure_list(org_raw.get('localeIds')),
        )

        # Место
        place_raw = e.get('place') or {}
        coords = place_raw.get('coords') or {}
        lat = coords.get('lat') or coords.get('latitude')
        lon = coords.get('lon') or coords.get('longitude')
        place = Place(
            id=str(place_raw.get('id', '')),
            name=str(place_raw.get('name', '')),
            address=str(place_raw.get('address', '')),
            latitude=float(lat) if lat is not None else None,
            longitude=float(lon) if lon is not None else None,
            tags=_ensure_list(place_raw.get('tags')),
            gallery=_ensure_list(place_raw.get('gallery')),
            recommendations=_ensure_list(place_raw.get('recommendations')),
            external_info=dict(place_raw.get('externalInfo') or {}),
            video_hostings=_ensure_list(place_raw.get('videoHostings')),
            ticket_report=str(place_raw.get('ticketReport')) if place_raw.get('ticketReport') is not None else None,
        )

        # Сеансы
        seances_raw = e.get('seances') or []
        seances: List[Seance] = []
        for s in seances_raw:
            if not isinstance(s, dict):
                continue
            start = _parse_datetime(s.get('start'))
            end = _parse_datetime(s.get('end'))
            seance = Seance(
                id=str(s.get('id', '')),
                start=start,
                end=end,
                raw_price_min=str(s.get('priceMin')) if s.get('priceMin') is not None else None,
                raw_price_max=str(s.get('priceMax')) if s.get('priceMax') is not None else None,
                price_min=_parse_decimal(s.get('priceMin')),
                price_max=_parse_decimal(s.get('priceMax')),
            )
            seances.append(seance)

        raw_pmin = e.get('priceMin') or e.get('price_min')
        raw_pmax = e.get('priceMax') or e.get('price_max')
        pmin = _parse_decimal(raw_pmin)
        pmax = _parse_decimal(raw_pmax)

        event = Event(
            id=str(e.get('id', str(uuid4()))),
            name=str(e.get('name', '')),
            category=str(e.get('category', '')),
            date_start=_parse_datetime(e.get('dateStart') or e.get('date_start')),
            date_end=_parse_datetime(e.get('dateEnd') or e.get('date_end')),
            location=str(e.get('location', '')),
            organization=org,
            age_limit=_parse_int(e.get('ageLimit') or e.get('age_limit')),
            description=str(e.get('description', '')),
            tags=_ensure_list(e.get('tags')),
            seances=seances,
            place=place,
            raw_price_min=str(raw_pmin) if raw_pmin is not None else None,
            raw_price_max=str(raw_pmax) if raw_pmax is not None else None,
            price_min=pmin,
            price_max=pmax,
        )
        events.append(event)
    return events

# ---------- Пример запуска (если файл events.json рядом) ----------

if __name__ == "__main__":
    path = Path(__file__).with_name("events.json")
    if not path.exists():
        print("Файл events.json не найден рядом со скриптом. Положите туда JSON с событиями.")
    else:
        events = parse_events_from_json(str(path))
        print(f"Загружено событий: {len(events)}")
        if events:
            e = events[0]
            print(f"Название: {e.name}")
            print(f"Категория: {e.category}")
            print(f"Дата начала: {e.date_start}")
            print(f"Организация: {e.organization.name if e.organization else ''}")
            print(f"Место: {e.place.name if e.place else ''}")
            print(f"Сеансов: {len(e.seances)}")
            if e.seances:
                s = e.seances[0]
                print(f"Первый сеанс: {s.start} — {s.end}, цены: {s.price_min}–{s.price_max}")