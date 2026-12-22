import ast, json, os, pathlib, sys, tempfile, unittest, re
from decimal import Decimal

HERE = pathlib.Path(__file__).resolve().parent

def _read(name):
    p = HERE / name
    return p.read_text(encoding="utf-8") if p.exists() else ""

class Wiring(unittest.TestCase):
    def setUp(self):
        self.psrc = _read("parser.py")
        self.msrc = _read("models.py")
        self.ssrc = _read("strategy.py")
        self.hsrc = _read("helpers.py")
        self.usrc = _read("utils.py")
        if not self.psrc:
            self.fail("parser.py не найден в %s — положи test_wiring.py в ТУ ЖЕ папку, где parser.py" % HERE)

    def test_01_parser_uses_models_and_v_not_discarded(self):
        self.assertIn("from models import", self.psrc, "parser.py не импортирует models")
        self.assertIn("v = _V(", self.psrc, "_V не создаётся в parser (правка pydantic потеряна)")
        self.assertIn("Event(id=v.id", self.psrc, "Event не строится из v (правка pydantic потеряна)")
        self.assertNotIn("_ = _V(", self.psrc, "вернулась строка '_ = _V(' — результат валидации выбрасывается")

    def test_02_factory_four_distinct(self):
        from strategy import OutputFactory
        got = [OutputFactory.create(f) for f in ("console", "html", "json", "rich")]
        types = sorted(type(g).__name__ for g in got)
        self.assertEqual(types, ["ConsoleStrategy", "HtmlStrategy", "JsonStrategy", "RichStrategy"],
                         "фабрика вернула не 4 разных стратегии: %s" % types)
        for g in got:
            self.assertTrue(callable(getattr(g, "render", None)), "%s без callable render" % type(g).__name__)

    def test_03_helpers_retry_actually_retries(self):
        from helpers import retry_on_io
        calls = {"n": 0}
        @retry_on_io(n=3, delay=0)
        def flaky():
            calls["n"] += 1
            if calls["n"] < 3:
                raise OSError("раз")
            return "ок"
        self.assertEqual(flaky(), "ок")
        self.assertEqual(calls["n"], 3, "retry_on_io не сделал 3 попытки")
        calls["n"] = 0
        @retry_on_io(n=2, delay=0)
        def always_fails():
            calls["n"] += 1
            raise OSError("два")
        with self.assertRaises(OSError):
            always_fails()
        self.assertEqual(calls["n"], 2, "retry_on_io не упал после 2 попыток")

    def test_04_utils_work_on_data(self):
        from utils import dt, dec, lst, fk, flt
        self.assertEqual(dt("2026-12-22").year, 2026)
        self.assertIsNone(dt("абырвалг"), "dt не глотает мусор (должен вернуть None)")
        self.assertEqual(dec("12,5"), Decimal("12.5"))
        self.assertEqual(dec("бесплатно"), Decimal("0"))
        self.assertEqual(lst([{"name": " a "}, {"name": "b"}]), ["a", "b"])
        self.assertEqual(fk({"x": 1}, "y", "x"), 1)
        self.assertEqual(flt("3.14"), 3.14)

    def test_05_no_cyclic_imports(self):
        self.assertNotIn("import parser", self.ssrc, "strategy импортирует parser — цикл")
        self.assertNotIn("from parser", self.ssrc, "strategy импортирует parser — цикл")
        self.assertNotIn("import parser", self.hsrc, "helpers импортирует parser — цикл")
        self.assertNotIn("from parser", self.hsrc, "helpers импортирует parser — цикл")
        self.assertNotIn("import strategy", self.msrc, "models импортирует strategy — цикл models->strategy->models")
        self.assertNotIn("import helpers", self.msrc, "models импортирует helpers — цикл")

    def test_06_bodies_moved_out(self):
        moved = {
            "class Entity": ("models.py", self.msrc),
            "class _V(BaseModel)": ("models.py", self.msrc),
            "class Place(Entity)": ("models.py", self.msrc),
            "class Seance(Entity)": ("models.py", self.msrc),
            "class Organization(Entity)": ("models.py", self.msrc),
            "class Event(Entity)": ("models.py", self.msrc),
            "class OutputStrategy": ("strategy.py", self.ssrc),
            "def log_calls": ("helpers.py", self.hsrc),
            "def retry_on_io": ("helpers.py", self.hsrc),
            "def _place": ("helpers.py", self.hsrc),
            "def _org": ("helpers.py", self.hsrc),
            "def _seance": ("helpers.py", self.hsrc),
        }
        for body, (where, src) in moved.items():
            self.assertNotIn(body, self.psrc, "в parser.py осталось тело: %s (должно быть в %s)" % (body, where))
            self.assertIn(body, src, "%s не доехал в %s" % (body, where))

    def test_07_v_validation_survived_the_move(self):
        self.assertIn("v = _V(", self.psrc)
        self.assertIn("Event(id=v.id", self.psrc)
        self.assertNotIn("_ = _V(", self.psrc)

    def test_08_end_to_end_through_all_four_files(self):
        from parser import parse_events
        from strategy import OutputFactory
        sample = {"data": {"general": [{"id": "1", "name": "Тест", "category": "концерт",
            "dateStart": "2026-12-22", "priceMin": "12,5", "isFree": False,
            "places": [{"id": "p1", "name": "Зал", "coords": {"lat": 55.0, "lon": 37.0}}],
            "seances": [{"id": "s1", "start": "2026-12-22T19:00"}]}]}}
        tmp = None
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
                json.dump(sample, f); tmp = f.name
            events = parse_events(tmp)
            self.assertEqual(len(events), 1)
            e = events[0]
            self.assertEqual(e.name, "Тест")
            self.assertEqual(e.date_start.year, 2026, "dt (utils) не сработал на дате")
            self.assertEqual(str(e.price_min), "12.5", "dec (utils) не сработал на '12,5'")
            self.assertIsNotNone(e.place, "_place (helpers) вернул None на валидном places[0]")
            self.assertEqual(len(e.seances), 1, "_seance (helpers) не собрал сеанс")
            rendered_json = OutputFactory.create("json").render(events)
            self.assertIn("Тест", rendered_json, "strategy (json) не вывел событие")
            rendered_c = OutputFactory.create("console").render(events)
            self.assertIn("Загружено событий: 1", rendered_c, "strategy (console) не вывела заголовок")
        finally:
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)

if __name__ == "__main__":
    unittest.main(verbosity=2)