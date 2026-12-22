from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

from pydantic import BaseModel
from utils import dt, dec, int_, lst, fk, flt

class Entity:
    def __eq__(self, o):
        if not isinstance(o, Entity) or not self.id or not o.id: return False
        return self.id == o.id
    def __hash__(self): return hash(self.id)


class _V(BaseModel):
    id: str = ""; name: str = ""; category: str = ""
    date_start: datetime | None = None; date_end: datetime | None = None; location: str | None = None
    price_min: Decimal | None = None; price_max: Decimal | None = None; raw_price_min: str | None = None; raw_price_max: str | None = None


@dataclass
class Place(Entity):
    id: str; name: str; address: str | None = None; latitude: float | None = None; longitude: float | None = None
    tags: list[str] = field(default_factory=list); gallery: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list); external_info: dict[str, Any] = field(default_factory=dict)
    video_hostings: list[str] = field(default_factory=list); ticket_report: str | None = None
    def __str__(self): return f"Place({self.name})"


@dataclass
class Seance(Entity):
    id: str; start: datetime | None = None; end: datetime | None = None
    price_min: Decimal | None = None; price_max: Decimal | None = None
    raw_price_min: str | None = None; raw_price_max: str | None = None
    def __post_init__(self):
        if isinstance(self.start, str): self.start = dt(self.start)
        if isinstance(self.end, str): self.end = dt(self.end)
        if isinstance(self.price_min, (str, int, float)): self.price_min = dec(self.price_min)
        if isinstance(self.price_max, (str, int, float)): self.price_max = dec(self.price_max)
    def __lt__(self, o):
        if not isinstance(o, Seance): return NotImplemented
        if self.start is None: return False
        if o.start is None: return True
        return self.start < o.start


@dataclass
class Organization(Entity):
    id: str; name: str; subordination_ids: list[str] = field(default_factory=list); locale_ids: list[str] = field(default_factory=list)


@dataclass
class Event(Entity):
    id: str; name: str; category: str
    date_start: datetime | None = None; date_end: datetime | None = None; location: str | None = None
    organization: Organization | None = None; age_limit: int | None = None; description: str | None = None
    tags: list[str] = field(default_factory=list); seances: list[Seance] = field(default_factory=list)
    place: Place | None = None; raw_price_min: str | None = None; raw_price_max: str | None = None
    price_min: Decimal | None = None; price_max: Decimal | None = None
    is_free: bool | None = None
    def __post_init__(self):
        self.price_min = self.price_min or dec(self.raw_price_min)
        self.price_max = self.price_max or dec(self.raw_price_max)
        if isinstance(self.date_start, str): self.date_start = dt(self.date_start)
        if isinstance(self.date_end, str): self.date_end = dt(self.date_end)
        if isinstance(self.age_limit, str): self.age_limit = int_(self.age_limit)
    def __str__(self): return f"Event({self.name}, {self.category})"
    def __add__(self, o):
        if not isinstance(o, Event): return NotImplemented
        return Event(id=str(uuid4()), name=self.name or o.name, category=self.category or o.category,
            date_start=self.date_start or o.date_start, date_end=self.date_end or o.date_end,
            location=self.location or o.location, organization=self.organization or o.organization,
            age_limit=self.age_limit if self.age_limit is not None else o.age_limit,
            description=self.description or o.description, tags=list(dict.fromkeys(self.tags + o.tags)),
            seances=list(self.seances) + [s for s in o.seances if s not in self.seances],
            place=self.place or o.place, raw_price_min=self.raw_price_min or o.raw_price_min,
            raw_price_max=self.raw_price_max or o.raw_price_max, price_min=self.price_min or o.price_min,
            price_max=self.price_max or o.price_max, is_free=self.is_free if self.is_free is not None else o.is_free)
