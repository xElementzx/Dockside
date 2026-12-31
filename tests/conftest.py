import sys
from pathlib import Path

import pytest
from lupa import lua51

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
ADDON = ROOT / "Dockside"
FAKE_WOW = Path(__file__).resolve().parent / "fake_wow.lua"


class Addon:
    """Addon files loaded into one Lua 5.1 state, sharing `ns` as WoW does."""

    def __init__(self, files, fake_wow=False):
        self.lua = lua51.LuaRuntime(unpack_returned_tuples=True)
        self.ns = self.lua.table()
        if fake_wow:
            self.lua.execute(FAKE_WOW.read_text(encoding="utf-8"))
        for name in files:
            self.load(name)

    def load(self, name):
        source = (ADDON / name).read_text(encoding="utf-8")
        chunk = self.lua.eval("function(text, name) return assert(loadstring(text, name)) end")
        chunk(source, "@" + name)("Dockside", self.ns)

    def table(self, value):
        """A Lua table from nested dicts and lists."""
        if isinstance(value, dict):
            return self.lua.table_from({k: self.table(v) for k, v in value.items()})
        if isinstance(value, (list, tuple)):
            return self.lua.table_from([self.table(v) for v in value])
        return value


@pytest.fixture
def addon():
    return Addon
