from abc import ABC, abstractmethod
import json
import pathlib

from rich.console import Console
from rich.table import Table

from models import Event

class OutputStrategy(ABC):
    @abstractmethod
    def render(self, events: list[Event]) -> str: ...

class OutputFactory:
    @staticmethod
    def create(fmt: str) -> OutputStrategy:
        match fmt:
            case "console": return ConsoleStrategy()
            case "html":    return HtmlStrategy()
            case "json":    return JsonStrategy()
            case "rich":    return RichStrategy()
            case "map": return MapStrategy()
            case _: raise ValueError(f"Неизвестный формат: {fmt}")

class ConsoleStrategy(OutputStrategy):
    def render(self, events: list[Event]) -> str:
        return "\n".join([f"Загружено событий: {len(events)}"] + [f"- {e.name} ({e.category}), {e.date_start}, место: {e.place.name if e.place else ''}, сеансов: {len(e.seances)}" for e in events])

class HtmlStrategy(OutputStrategy):
    def render(self, events: list[Event]) -> str:
        rows = "".join(f"<tr><td>{e.id}</td><td>{e.name}</td><td>{e.category}</td></tr>" for e in events)
        return f"<html><body><h1>События: {len(events)}</h1><table border='1'>{rows}</table></body></html>"

class JsonStrategy(OutputStrategy):
    def render(self, events: list[Event]) -> str:
        return json.dumps({"count": len(events), "events": [{"id": e.id, "name": e.name, "category": e.category, "seances": len(e.seances)} for e in events]}, ensure_ascii=False, indent=2)

class RichStrategy(OutputStrategy):
    def render(self, events: list[Event]) -> str:
        console = Console(); table = Table(title=f"События: {len(events)}")
        table.add_column("ID", style="cyan"); table.add_column("Название", style="green"); table.add_column("Категория", style="magenta"); table.add_column("Сеансов", justify="right")
        for e in events: table.add_row(e.id, e.name, e.category, str(len(e.seances)))
        console.print(table)
        return f"[rich] выведено {len(events)} строк"

HERE = pathlib.Path(__file__).resolve().parent

class MapStrategy(OutputStrategy):
    MAX_ON_MAP = 250

    def render(self, events: list[Event]) -> str:
        valid = [e for e in events
                 if e.place and e.place.latitude is not None
                 and e.place.longitude is not None]
        shown = valid[:self.MAX_ON_MAP]

        def place_images(place):
            if not place:
                return []
            urls = place.gallery or []
            if not urls and place.external_info:
                urls = place.external_info.get("gallery") or []
            return [str(u).strip() for u in urls if str(u).strip()][:6]

        payload = json.dumps([
            {"lat": e.place.latitude, "lng": e.place.longitude,
             "name": e.name, "city": e.location or "",
             "seances": len(e.seances),
             "images": place_images(e.place),
             "caption": (e.place.name or e.name)
                        + ((" · " + e.place.address) if e.place and e.place.address else "")
                        + ((" · " + ", ".join(e.place.tags[:3])) if e.place and e.place.tags else "")}
            for e in shown
        ], ensure_ascii=False)

        russia_path = HERE / "russia.geojson"
        if not russia_path.exists():
            raise FileNotFoundError(
                f"Нет {russia_path}. Скачай границы России в GeoJSON и положи рядом со strategy.py: "
                "https://raw.githubusercontent.com/johan/world.geo.json/master/countries/RUS.geo.json"
            )
        russia_geojson = russia_path.read_text(encoding="utf-8")

        html = (HERE / "map.html").read_text(encoding="utf-8")
        html = html.replace("__EVENTS_JSON__", payload)
        html = html.replace("__EVENTS_COUNT__", str(len(valid)))
        html = html.replace("__RUSSIA_GEOJSON__", russia_geojson)
        return html
