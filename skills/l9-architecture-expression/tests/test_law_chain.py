"""A law, the witness that names it, the operation that runs, and the run: four different things.

Needs no compiler and writes no pack. ``test_native_laws.py`` and ``test_native_composition.py`` ask
a real compiler and a real conformance run.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

TESTS = Path(__file__).resolve().parent


def load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


E = load("l9_expression_closure_tests", TESTS / "test_executable_closure.py")
import law_chain  # noqa: E402

T, Q, S = E.T, E.Q, E.S
CASES, TOPOLOGY = E.CASES, E.TOPOLOGY
LAW = "TALLY-SUM-001"
# What is said of a witness that never uses the product, and of one that holds no code besides.
UNUSED = {"operations": [], "uses_product": False}
NOTHING: dict[bool, dict[str, Any]] = {True: {"runs_nothing": True}, False: {}}
HEAD = """\
{imports}
WITNESSES = {{}}


def witness(name):
    def keep(function):
        WITNESSES[name] = function
        return function

    return keep


@witness("w")
def w():
    {body}


@witness("other")
def other():
    __import__("disposable_tally")
"""


class TestWhatAWitnessShows(unittest.TestCase):
    """The code of a suite is read, never run, and nothing it might do is held against it."""

    def shows(self, body: str, imports: str = "", **files: str) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as scratch:
            proof = Path(scratch, "proof")
            for name, text in {"suite": HEAD.format(imports=imports, body=body), **files}.items():
                folders = name.replace("____init__", "/INIT").replace("__", "/")
                path = proof / f"{folders.replace('INIT', '__init__')}.py"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
            repository = {
                "repository_structure": {
                    "conformance_harness_roots": ["proof"],
                    "conformance_witnesses": "suite:WITNESSES",
                },
                "packaging": {"import_package": "disposable_tally"},
            }
            shown = law_chain.Suite(Path(scratch), repository, {"tally.sum", "tally"}).shows("w")
        return shown or {}

    def test_operations_it_names_while_it_uses_the_product(self) -> None:
        surfaces = "from disposable_tally.http import SURFACES"
        cases = {
            "by a key": ("SURFACES['tally.sum']({})", surfaces, {}),
            "by an imported function": ("t({})", "from disposable_tally import tally as t", {}),
            "by an attribute": ("d.tally({})", "import disposable_tally as d", {}),
            "imported inside": ("from disposable_tally import tally; tally({})", "", {}),
            "started as a program": (
                "run('python -m disposable_tally', 'tally')",
                "from subprocess import run",
                {},
            ),
            "through a helper": (
                "ask('tally.sum')",
                "from helpers import ask",
                {"helpers": f"{surfaces}\ndef ask(n):\n    return SURFACES[n]({{}})\n"},
            ),
            "through a class of a package": (
                "World().go()",
                "from support.world import World",
                {
                    "support____init__": "",
                    "support__world": "from .calls import go\nclass World:\n    go = go\n",
                    "support__calls": "import disposable_tally\ndef go(s):\n"
                    "    disposable_tally.tally({})\n",
                },
            ),
            "through a star and a re-export": (
                "ask()",
                "from helpers import *",
                {
                    "helpers": "from deeper import ask\n",
                    "deeper": "try:\n    from disposable_tally import tally\n"
                    "except ImportError:\n    raise\ndef ask():\n    tally({})\n",
                },
            ),
        }
        for why, (body, imports, files) in cases.items():
            with self.subTest(why):
                shown = self.shows(body, imports, **files)
                self.assertTrue(shown["uses_product"])
                self.assertIn(shown["operations"], (["tally"], ["tally.sum"]))

    def test_code_that_never_uses_the_product(self) -> None:
        cases = {
            "nothing": ("pass", ""),
            "a docstring": ("'''Runs disposable_tally.'''", ""),
            "the name alone": ("assert 'tally.sum' != ''", ""),
            "the standard library": ("json.dumps({'tally': 1})", "import json"),
            "an unused import": ("assert True", "import disposable_tally"),
        }
        empty = {"nothing", "a docstring", "the name alone", "an unused import"}
        for why, (body, imports) in cases.items():
            with self.subTest(why):
                self.assertEqual(self.shows(body, imports), {**UNUSED, **NOTHING[why in empty]})

    def test_what_cannot_be_followed_is_left_open(self) -> None:
        loop = "[f({}) for f in SURFACES.values()]"
        shown = self.shows(loop, "from disposable_tally.http import SURFACES")
        self.assertEqual(shown, {"operations": [], "uses_product": True})
        shown = self.shows("client.call('x')", "from somebody_elses import client")
        self.assertIsNone(shown["uses_product"])

    def test_a_sound_witness_is_never_said_not_to_use_the_product(self) -> None:
        """Audit F2512-1. Each of these runs the product; what is not followed is None, never False."""
        imported = "from disposable_tally import tally"
        module = "import disposable_tally"
        started = "import os, sys\nfrom importlib import import_module\nfrom subprocess import run"
        cases = {
            "an import with a fallback": (
                "tally({})",
                f"try:\n    {imported}\nexcept ImportError:\n    tally = None",
                {},
            ),
            "a name bound again": ("tally({})", f"{imported}\ntally = dict(run=tally)['run']", {}),
            "a client changed after it is made": (
                "client.tally({})",
                f"{module}\nclient = disposable_tally.Client()\nclient = client.tuned()",
                {},
            ),
            "a result that is added to": (
                "assert FOUND",
                f"{imported}\nFOUND = [tally({{}})]\nFOUND += [1]",
                {},
            ),
            "module state filled by a call": (
                "assert FOUND['one']",
                f"{imported}\nFOUND = {{}}\ndef fill():\n    FOUND['one'] = tally({{}})\nfill()",
                {},
            ),
            "a name of a loop": (
                "ONE({})",
                f"{module}\nfor ONE in [disposable_tally.tally]:\n    pass",
                {},
            ),
            "a name of a with block": (
                "assert FOUND",
                f"{module}\nwith disposable_tally.opened() as FOUND:\n    pass",
                {},
            ),
            "a script of the suite, started": (
                "run([sys.executable, 'proof/driver.py'], check=True)",
                started,
                {"driver": f"{imported}\ntally({{}})\n"},
            ),
            "a program with the name of the distribution": (
                "run(['disposable-tally'], check=True)",
                started,
                {},
            ),
            "a module named at run time": (
                "import_module(os.environ['PRODUCT']).tally({})",
                started,
                {},
            ),
        }
        for why, (body, imports, files) in cases.items():
            with self.subTest(why):
                self.assertIsNot(self.shows(body, imports, **files)["uses_product"], False)

    def test_state_kept_in_a_class_or_a_function_is_not_followed_either(self) -> None:
        """Audit F2512-5. Each of these runs the product: what fills the state stands elsewhere."""
        imported = "from disposable_tally import tally"
        kept = "class Ports:\n    calls = {}\n"
        cases = {
            "a table of a class, filled below it": (
                "Ports.calls['tally']({})",
                f"{imported}\n{kept}Ports.calls['tally'] = tally",
                {},
            ),
            "a table of a class, filled by another module": (
                "Ports.calls['tally']({})",
                "from ports import Ports\nimport wiring",
                {
                    "ports": kept,
                    "wiring": f"from ports import Ports\n{imported}\nPorts.calls['tally'] = tally\n",
                },
            ),
            "a class that registers what it decorates": (
                "Ports.calls['ask']()",
                f"{imported}\n{kept}    @classmethod\n    def add(cls, call):\n"
                "        cls.calls[call.__name__] = call\n        return call\n"
                "@Ports.add\ndef ask():\n    tally({})",
                {},
            ),
            "a function with a case for each type": (
                "ask(1)",
                f"from functools import singledispatch\n{imported}\n"
                "@singledispatch\ndef ask(value):\n    raise TypeError(value)\n"
                "@ask.register\ndef ask_number(value: int):\n    tally({})",
                {},
            ),
            "an attribute set by a function that is called": (
                "Ports.ask({})",
                f"{imported}\nclass Ports:\n    ask = None\n"
                "def fill():\n    Ports.ask = tally\nfill()",
                {},
            ),
        }
        for why, (body, imports, files) in cases.items():
            with self.subTest(why):
                self.assertIsNot(self.shows(body, imports, **files)["uses_product"], False)

    def test_nothing_on_the_short_list_changes_afterwards(self) -> None:
        """Audit F2512-6. Each of these runs the product, and every form it reaches is on the list."""
        imported = "from disposable_tally import tally"
        ports = "class Ports:\n    ask = None\n"
        filler = "class Filler:\n    def fill(self, call):\n        self.ask = call\n"
        cases = {
            "a package gives out an object that has the name of one of its modules": (
                "ports.ask()",
                "from support import ports",
                {
                    "support____init__": "from .live import Live as ports\n",
                    "support__live": f"{imported}\nclass Live:\n    def ask():\n        tally({{}})\n",
                    "support__ports": "def ask():\n    return None\n",
                },
            ),
            "a call in an annotation, which runs at import": (
                "Ports.ask({})",
                f"{imported}\nfrom wires import fill\nfrom ports import Ports\n"
                "def note() -> fill(Ports, tally):\n    pass",
                {
                    "ports": ports,
                    "wires": "from builtins import setattr as put\n"
                    "def fill(kind, call):\n    put(kind, 'ask', call)\n",
                },
            ),
            "a method that gets a class for self, called by a decorator": (
                "Ports.ask({})",
                f"{imported}\n{ports}{filler}def wire(call):\n    Filler.fill(Ports, call)\n"
                "    return call\n@wire\ndef real(x):\n    return tally(x)",
                {},
            ),
            "a class whose items are asked for at import": (
                "Ports.ask({})",
                f"{imported}\n{ports}    def __class_getitem__(self, call):\n"
                "        self.ask = call\nPorts[tally]",
                {},
            ),
            "the frame of a generator": (
                "g = (n for n in ())\n    g.gi_frame.f_globals['ta' + 'lly']({})",
                imported,
                {},
            ),
        }
        for why, (body, imports, files) in cases.items():
            with self.subTest(why):
                self.assertIsNot(self.shows(body, imports, **files)["uses_product"], False)

    def test_a_witness_another_decorator_replaces_is_not_followed(self) -> None:
        """Audit F2512-6. What runs as "w" is the function below it, which runs the product."""
        imports = "from disposable_tally import tally"
        below = (
            "pass\n\n\ndef both(name, second):\n    def keep(function):\n"
            "        WITNESSES[name] = function\n        WITNESSES[second] = function\n"
            "        return function\n\n    return keep\n\n\n"
            "@both('x', 'w')\ndef x():\n    tally({})"
        )
        self.assertIsNot(self.shows(below, imports)["uses_product"], False)

    def test_a_witness_that_shows_nothing_is_still_found(self) -> None:
        """The other side of leaving things open: code that only computes was followed to its end."""
        cases = {
            "a helper of the suite": (
                "assert double(2) == 4",
                "from helpers import double",
                {"helpers": "LIMIT = 3\ndef double(n):\n    return n * min(2, LIMIT)\n"},
            ),
            "names of its own": (
                "for n in range(3):\n        with_name = [x for x in (n,)]\n        assert with_name",
                "",
                {},
            ),
            "a class": (
                "assert Box().size() == 0",
                "import collections\nclass Box(collections.UserList):\n"
                "    def size(self):\n        return len(self)",
                {},
            ),
            "state and programs it never touches": (
                "assert 1 + 1 == 2",
                "import subprocess\nFOUND = {}\ndef fill():\n    FOUND['x'] = subprocess.run",
                {},
            ),
        }
        for why, (body, imports, files) in cases.items():
            with self.subTest(why):
                self.assertIs(self.shows(body, imports, **files)["uses_product"], False)

    def test_more_that_cannot_be_seen(self) -> None:
        cases = {
            "a name set by a function": (
                "assert FOUND",
                "FOUND = None\ndef fill():\n    global FOUND\n    FOUND = 1",
                {},
            ),
            "a name nothing here defines": ("assert missing()", "", {}),
            "a helper changed at import": (
                "helpers.ask()",
                "import helpers\nimport wiring",
                {
                    "helpers": "def ask():\n    pass\n",
                    "wiring": "import helpers, elsewhere\nhelpers.ask = elsewhere.ask\n",
                },
            ),
            "a function chosen by a condition": (
                "ask()",
                "import sys\nif sys.argv:\n    def ask():\n        pass\n"
                "else:\n    def ask():\n        return 1",
                {},
            ),
            "a call to a server": (
                "urlopen('http://localhost')",
                "from urllib.request import urlopen",
                {},
            ),
        }
        for why, (body, imports, files) in cases.items():
            with self.subTest(why):
                self.assertIsNone(self.shows(body, imports, **files)["uses_product"])

    def test_only_code_on_the_short_list_is_called_certain(self) -> None:
        """Each of these could run the product, and no rule about it was written for its form."""
        helper = "def ask():\n    return 1\n"
        cases = {
            "a class whose body holds a table": ("assert P.t", "class P:\n    t = {}", {}),
            "a decorated function": (
                "ask()",
                "from functools import cache\n@cache\ndef ask():\n    return 1",
                {},
            ),
            "a default that can change": ("ask()", "def ask(seen=[]):\n    return seen", {}),
            "an attribute set in another function": (
                "helpers.ask()",
                "import helpers",
                {"helpers": helper, "wiring": "import helpers\ndef f(x):\n    helpers.ask = x\n"},
            ),
            "an attribute of a class set through the name self": (
                "ask()",
                "from helpers import ask",
                {"helpers": helper + "def fill(self, x):\n    self.ask = x\n"},
            ),
            "the table behind a module": (
                "helpers.ask()",
                "import helpers",
                {"helpers": helper, "w": "import helpers\nhelpers.__dict__.update(ask=1)\n"},
            ),
            "the table of all modules": (
                "helpers.ask()",
                "import helpers",
                {"helpers": helper, "w": "import sys\ndef f(m):\n    sys.modules['helpers'] = m\n"},
            ),
            "a patch at import": (
                "helpers.ask()",
                "import helpers\nfrom unittest.mock import patch\npatch('helpers.ask').start()",
                {"helpers": helper},
            ),
            "a name that an import of everything may replace": (
                "ask()",
                f"{helper}from helpers import *",
                {"helpers": "x = 1\n"},
            ),
            "a class told of each class below it": (
                "ask()",
                f"{helper}class P:\n    def __init_subclass__(cls):\n        cls.run()",
                {},
            ),
            "an attribute set by a direct call of __init__": (
                "ask()",
                f"{helper}class P:\n    def __init__(self, x):\n        self.ask = x\n"
                "def f(x):\n    P.__init__(P, x)",
                {},
            ),
            "an attribute set in another method": (
                "ask()",
                f"{helper}class P:\n    def fill(self, x):\n        self.ask = x",
                {},
            ),
            "the table of witnesses changed by its own method": (
                "ask()",
                f"{helper}def f(x):\n    WITNESSES.update(w=x)",
                {},
            ),
            "a registration that wraps what it registers": (
                "pass\n\n\ndef wraps(name):\n    def keep(f):\n"
                "        WITNESSES[name] = lambda: f()\n        return f\n\n    return keep\n\n\n"
                "@wraps('v')\ndef v():\n    pass",
                "",
                {},
            ),
            "a code object": ("(n for n in ()).gi_code", "", {}),
            "a metaclass": ("assert P", "class P(metaclass=type):\n    pass", {}),
            "a dunder": ("assert ().__class__.__base__", "", {}),
            "another witness": ("WITNESSES['other']()", "", {}),
            "text that is run": ("eval('1')", "", {}),
            "a context": ("with open('x'):\n        pass", "", {}),
            "a module inside a module": ("json.codecs.open('x')", "import json", {}),
            "a table spread into the witnesses": (
                "ask()",
                f"{helper}more = {{}}\nWITNESSES = {{**more}}",
                {},
            ),
            "registered in a loop": (
                "ask()",
                f"{helper}WITNESSES = {{}}\nfor n in 'w':\n    WITNESSES[n] = ask",
                {},
            ),
            "registered by a call": (
                "ask()",
                f"{helper}def add(n, f):\n    WITNESSES[n] = f\nadd('w', ask)",
                {},
            ),
            "a getter that is given a name": (
                "attrgetter('__globals__')(ask)",
                f"from operator import attrgetter\n{helper}",
                {},
            ),
            "a built-in name that is also an argument": (
                "open('x', 'w')\n    f = lambda open: open",
                "",
                {},
            ),
            "a relative import of another suite module": (
                "ask()",
                "from support import ask",
                {
                    "support____init__": "from .tools import ask\n",
                    "support__tools": "import subprocess\ndef ask():\n    subprocess.run(['x'])\n",
                    "tools": helper,
                },
            ),
            "a file and a folder of one name": (
                "ask()",
                "from support import ask",
                {"support____init__": "from os import system as ask\n", "support": helper},
            ),
            "a file that cannot be read": (
                "assert ask()",
                "from helpers import ask",
                {"helpers": "("},
            ),
        }
        for why, (body, imports, files) in cases.items():
            with self.subTest(why):
                shown = self.shows(body, imports, **files)
                self.assertIsNone(shown["uses_product"])
                self.assertTrue(shown["not_certain"])

    def test_code_that_can_be_judged_without_following_anything(self) -> None:
        nothing = {
            "def w():\n    pass",
            "def w():\n    'says something'",
            "def w():\n    return None",
            "def w():\n    assert 1 + 1 == 2, 'sum'",
            "def w():\n    a = b = [1, 2]\n    if a == b:\n        assert not {'x': a}",
        }
        something = {
            "@witness('w')\ndef w():\n    pass",
            "def w(given=real):\n    pass",
            "def w() -> real:\n    pass",
            "def w(given):\n    assert given",
            "def w():\n    assert LIMIT == 3",
            "def w():\n    a = 1\n    a = real\n    assert a",
            "def w():\n    a = 1\n    a()",
            "def w():\n    import real",
            "def w():\n    assert ''.join",
            "def w():\n    assert [1][0]",
            "def w():\n    global a\n    a = 1",
            "def w():\n    a, b = 1, 2",
            "def w():\n    yield 1",
            "def w():\n    f'{1}'",
            "async def w():\n    pass",
            "class w:\n    pass",
        }
        for text in nothing | something:
            with self.subTest(text):
                node = ast.parse(text).body[0]
                self.assertIs(law_chain.runs_nothing(node), text in nothing)

    def test_a_package_that_gives_out_its_own_file(self) -> None:
        """``from . import tools`` binds the file itself, so there is one meaning and it is read."""
        real = "from disposable_tally import tally; return tally(n)"
        for body, uses in (("return n", False), (real, True)):
            with self.subTest(body):
                shown = self.shows(
                    "tools.ask(1)",
                    "from support import tools",
                    support____init__="from . import tools\n",
                    support__tools=f"def ask(n):\n    {body}\n",
                )
                self.assertIs(shown["uses_product"], uses)

    def test_empty_witnesses_of_every_listed_form_are_found(self) -> None:
        cases = {
            # The first ten are the auditor's.
            "nothing": ("pass", "", {}),
            "a constant": ("assert 1", "", {}),
            "a computing module": ("assert math.pi > 3", "import math", {}),
            "the product in a docstring": ("'''disposable_tally'''", "", {}),
            "a helper": ("assert f(1)", "def f(x):\n    return x", {}),
            "something printed": ("print('hi')", "", {}),
            "the time": ("assert datetime.now()", "from datetime import datetime", {}),
            "a lambda": ("assert (lambda y: y)(1)", "", {}),
            "a constant of its module": ("assert LIMIT == 3", "LIMIT = 3", {}),
            "the product imported and not used": ("assert True", "import disposable_tally", {}),
            "plain values": ("assert {'a': [1, 2]}['a'][0] == 1", "", {}),
            "a table of its own": ("seen = {}\n    seen['a'] = 1\n    assert seen", "", {}),
            "a loop over calls of a helper": (
                "assert all(even(n) for n in range(0, 9, 2)), 'odd'",
                "from support.numbers import even",
                {
                    "support____init__": "",
                    "support__numbers": "import math\ndef even(n):\n    return math.fmod(n, 2) == 0\n",
                },
            ),
            "a helper that is named with its module": (
                "assert helpers.twice(2) == 4",
                "import helpers",
                {"helpers": "def twice(n: 'int') -> int:\n    return n * 2\n"},
            ),
            "a class that keeps what it is given": (
                "assert Box(3).held == 3",
                "class Box:\n    kind = 'box'\n    def __init__(self, held):\n        self.held = held",
                {},
            ),
            "an error of its own": (
                "if False:\n        raise Wrong('no')",
                "class Wrong(ValueError):\n    pass",
                {},
            ),
        }
        empty = {"nothing", "a constant", "the product in a docstring"}
        empty.add("the product imported and not used")
        for why, (body, imports, files) in cases.items():
            with self.subTest(why):
                shown = self.shows(body, imports, **files)
                self.assertEqual(shown, {**UNUSED, **NOTHING[why in empty]})


class LawCase(E.ClosureCase):
    def laws(self, made: Any) -> Any:
        return self.opened(made).laws()

    def findings(self, made: Any) -> list[Any]:
        review = Q.fidelity.Review()
        return Q.fidelity.check_behavior(self.opened(made), review)

    def case(self, change: E.Edit) -> Any:
        return self.specimen().edit(CASES, lambda d: change(d["fixture_cases"][0]))


class TestFixtureCases(LawCase):
    def test_sound_cases(self) -> None:
        made = self.specimen()
        self.assertEqual(self.findings(made), [])
        chain = self.laws(made).record({})["laws"]
        self.assertEqual({law["state"] for law in chain}, {"not_run"})
        self.assertEqual(
            {w["operations"][0] for law in chain for w in law["witnesses"]}, {"tally.sum"}
        )

    def test_operation_that_does_not_exist(self) -> None:
        made = self.case(lambda c: c["when"]["steps"][0].update(operation="tally.gone"))
        (finding,) = self.findings(made)
        self.assertEqual(finding.code, "WITNESS_OPERATION_UNKNOWN")
        self.assertIn("tally.gone", finding.detail)

    def test_look_alikes_of_an_operation(self) -> None:
        def data(case: dict[str, Any]) -> None:
            case["when"]["steps"][0]["request"]["operation"] = "a value of the request"

        self.assertEqual(self.findings(self.case(data)), [])
        made = self.case(
            lambda c: c["when"]["steps"].insert(0, {"id": "tick", "operation": "x/clock"})
        )
        made.edit(
            CASES,
            lambda d: d["interface_surface"]["harness_controls"].append({"control_ref": "x/clock"}),
        )
        self.assertEqual(self.findings(made), [])

    def test_only_a_witness_without_any_code_is_sent_to_repair(self) -> None:
        for shown, codes, listed in (
            ({"uses_product": None, "not_certain": "it is decorated"}, set(), 1),
            ({"uses_product": False}, set(), 1),
            (
                {"uses_product": False, "runs_nothing": True},
                {"WITNESS_RUNS_NO_OPERATION", "OPERATION_WITHOUT_ACCEPTANCE_CASE"},
                0,
            ),
        ):
            with self.subTest(shown):
                made = self.specimen()

                def suite(cases: dict[str, Any]) -> None:
                    laws = [law["law_ref"] for law in cases["law_index"]]
                    cases["fixture_cases"] = []
                    cases["witnesses"] = [{"id": "w", "cites": laws}]

                pack = self.opened(made.edit(CASES, suite))
                review = Q.fidelity.Review()
                found = {"operations": [], **shown}
                with mock.patch.object(law_chain.Suite, "shows", lambda *_, f=found: f):
                    findings = Q.fidelity.check_behavior(pack, review)
                self.assertEqual({f.code for f in findings}, codes)
                topic = review.items["witnesses_without_the_product"]
                self.assertEqual([item["witness"] for item in topic], ["w"] * listed)
                self.assertTrue(all(item["detail"] and item["reason"] for item in topic))
                unseen = review.items["operations_no_witness_shows"]
                self.assertEqual(bool(unseen), bool(listed))

    def test_law_nobody_witnesses(self) -> None:
        made = self.case(lambda c: c.update(source_law_refs=["TALLY-REJECT-001"]))
        chain = {law["law"]: law["state"] for law in self.laws(made).record({})["laws"]}
        self.assertEqual(chain[LAW], "no_witness")


class TestReceipt(LawCase):
    """Only a receipt that its owner accepts and that is about this very pack says a witness ran."""

    files = {"conformance-ir.json": "a", "fixture-ir.json": "b", "suite/cases.json": "c"}

    def receipt(self, *verdicts: tuple[str, str]) -> dict[str, Any]:
        cases = [{"case_id": ident, "verdict": verdict} for ident, verdict in verdicts]
        return {
            "exact_subject_ref": {"product_ref": "disposable.tally-node"},
            "governing_coordinates": {
                "conformance_ir": {"digest": "a"},
                "fixture_ir": {"digest": "b"},
                "rendered_suite": {"files": [{"path": "cases.json", "sha256": "c"}]},
            },
            "observation_or_outcome": {"obligations": [{"cases": cases}]},
        }

    def test_what_a_receipt_is_about(self) -> None:
        product = "disposable.tally-node"
        self.assertIsNone(law_chain.bound(self.receipt(), product, self.files))
        self.assertIsNotNone(law_chain.bound(self.receipt(), "another", self.files))
        self.assertIsNotNone(law_chain.bound(self.receipt(), product, {}))
        for name in self.files:
            with self.subTest(name):
                other = {**self.files, name: "changed"}
                self.assertIn(name, law_chain.bound(self.receipt(), product, other))

    def test_states_of_a_law(self) -> None:
        sums, rejects = "tally.sums_whole_numbers", "tally.rejects_a_word"
        for verdicts, expected in (
            ([(sums, "pass"), (rejects, "pass")], "passed"),
            ([(sums, "fail"), (rejects, "pass")], "failed"),
            ([(sums, "pass"), (sums, "fail")], "failed"),
            ([(rejects, "pass")], "not_run"),
        ):
            with self.subTest(verdicts):
                laws = self.laws(self.specimen())
                laws.executed(law_chain.verdicts(self.receipt(*verdicts)))
                chain = {law["law"]: law["state"] for law in laws.record({})["laws"]}
                self.assertEqual(chain[LAW], expected)

    def test_a_receipt_does_not_prove_more_than_it_and_the_witness_say(self) -> None:
        """Audit F2512-2. An empty witness passes when it runs, and unresolved is no failure."""
        sums, rejects = "tally.sums_whole_numbers", "tally.rejects_a_word"
        with self.subTest("a law whose witnesses never use the product"):
            laws = self.laws(self.specimen())
            for witness in laws.witnesses.values():
                witness.update(operations=[], uses_product=False)
            laws.executed(law_chain.verdicts(self.receipt((sums, "pass"), (rejects, "pass"))))
            states = {law["state"] for law in laws.record({})["laws"]}
            self.assertNotIn("passed", states)
        with self.subTest("a case the receipt calls unresolved"):
            laws = self.laws(self.specimen())
            laws.executed(law_chain.verdicts(self.receipt((sums, "unresolved"), (rejects, "pass"))))
            chain = {law["law"]: law["state"] for law in laws.record({})["laws"]}
            self.assertNotIn(chain[LAW], ("failed", "passed"))

    def test_what_a_witness_shows_comes_before_what_a_receipt_says(self) -> None:
        sums, rejects = "tally.sums_whole_numbers", "tally.rejects_a_word"
        for shown, verdict, state in (
            (True, "pass", "passed"),
            (None, "pass", "passed_unseen"),
            (False, "pass", "in_name_only"),
            (False, "fail", "in_name_only"),
            (True, "error", "failed"),
            (True, "skipped", "not_run"),
            (True, "unresolved", "not_run"),
        ):
            with self.subTest(shown=shown, verdict=verdict):
                laws = self.laws(self.specimen())
                laws.witnesses[sums].update(operations=[], uses_product=shown)
                receipt = self.receipt((sums, verdict), (rejects, "pass"))
                laws.executed(law_chain.verdicts(receipt))
                record = laws.record({"valid": True})
                self.assertEqual({r["law"]: r["state"] for r in record["laws"]}[LAW], state)
                without = [sums] if shown is False else None
                self.assertEqual(record["receipt"].get("ran_without_the_product"), without)

    def test_receipt_nobody_can_check_proves_nothing(self) -> None:
        path = self.base / "receipt.json"
        path.write_text("{}")
        made = S.node(self.base / "pack-base", self.authority.first, self.authority.root).write()
        report = self.qualify(made, conformance_receipt=str(path))
        said = report["law_chain"]["receipt"]
        self.assertEqual(said["sha256"], hashlib.sha256(b"{}").hexdigest())
        self.assertFalse(said["about_this_pack"])
        self.assertEqual({law["state"] for law in report["law_chain"]["laws"]}, {"not_run"})
        self.assertEqual(self.found(report, "RECEIPT_NOT_USABLE")["owner"], "operator")


class TestConsumedPackages(LawCase):
    """A package that does not fit is about the package, and names of another product are not lost."""

    def attributed(self, *rows: dict[str, Any]) -> list[Any]:
        result = Q.Qualification()
        Q.Attribution(result, self.opened(self.specimen()), list(rows), {}).run()
        return [f for f in result.findings if f.code != "NATIVE_CHECKS_INCOMPLETE"]

    def test_refusals_name_the_package_and_its_owner(self) -> None:
        row = {"check": "consumed_package", "status": "refused", "product_ref": "x/base"}
        fits = {"diagnostics": {"problem": "package_is_given_twice"}, "code": "C", "detail": "no"}
        missing = {"code": "package_not_given", "detail": "provided_by: null"}
        needs = {
            "stage": "package",
            "code": "consumed_package_needs_another_package",
            "field": "--consumed-package x/base",
            "detail": "it was compiled against x/lower",
        }
        closure = {
            "check": "conformance_closure",
            "status": "refused",
            "diagnostics": {"refusals": [needs]},
        }
        for given, code, said in (
            ({**row, **fits}, "CONSUMED_PACKAGE_REFUSED", "package_is_given_twice"),
            ({**row, **missing}, "CONSUMED_PACKAGE_MISSING", "provided_by: null"),
            (closure, "CONSUMED_PACKAGE_REFUSED", "x/lower"),
        ):
            with self.subTest(said):
                (finding,) = self.attributed(given)
                self.assertEqual((finding.code, finding.owner), (code, "operator"))
                self.assertIn("x/base", finding.detail)
                self.assertIn(said, finding.detail)

    def test_an_unknown_operation_is_reported_once(self) -> None:
        def finding(code: str, detail: str, basis: str = "capture") -> Any:
            return Q.Finding(code, ("n",), "expression", detail, basis=basis)

        mine = finding(
            "WITNESS_OPERATION_UNKNOWN", "witness w.one runs x.gone, which no interface entry holds"
        )
        same = finding("refused", "fixture_cases[0](w.one).when: x.gone is no action", "native")
        other = finding("refused", "fixture_cases[1](w.two).when: x.gone is no action", "native")
        self.assertEqual(Q.said_once([mine, same]), [same])
        self.assertEqual(Q.said_once([mine, other]), [mine, other])
        self.assertEqual(Q.said_once([mine]), [mine])

    def test_a_relation_the_foundation_leaves_open_blocks_nothing(self) -> None:
        facts = {"required_capabilities": [{"capability_ref": "x/c", "provided_by": None}]}
        for relation, count in (("integrate", 1), ("compose", 0), ("provide_to", 0), ("invoke", 0)):
            with self.subTest(relation):
                related = [{"product_ref": "x/base", "relation": relation}]
                made = self.specimen().edit(
                    TOPOLOGY, lambda d, r=related: d["relationships"].update(products=r)
                )
                review = Q.fidelity.Review()
                Q.composition(self.opened(made), facts, review)
                found = review.items.get("relations_the_foundation_leaves_open") or []
                self.assertEqual([i["owner"] for i in found], ["foundation"] * count)

    def test_witness_the_compiler_could_bind_to_no_case(self) -> None:
        conformance = {
            "required": True,
            "declared_witnesses": {"unresolved": [{"witness_ref": "W", "reasons": ["no_case"]}]},
        }
        row = {"check": "conformance_closure", "status": "passed"}
        (finding,) = self.attributed({**row, "requirements": {"conformance": conformance}})
        self.assertEqual(finding.code, "WITNESS_NOT_BOUND")
        self.assertIn("no_case", finding.detail)

    def test_names_of_another_product(self) -> None:
        ref = "urn:disposable:base:Asked:1.0"
        made = self.specimen().edit(TOPOLOGY, lambda d: d["contracts"]["consumed"].append(ref))
        pack = self.opened(made)
        ledgers = Q.fidelity.Authority.read(self.authority.root, self.authority.first)
        for consumed, awaited, count in (
            ({}, set(), 1),
            ({"x/base": {ref}}, set(), 0),
            ({"x/base": {"urn:disposable:base:Other:1.0"}}, set(), 1),
            ({}, {ref}, 0),
        ):
            with self.subTest(consumed=consumed, awaited=awaited):
                review = Q.fidelity.Review()
                found = Q.fidelity.check_references(pack, ledgers, review, consumed, awaited)
                self.assertEqual(len([f for f in found if ref in f.detail]), count)
                if consumed and count:
                    self.assertIn("x/base", found[0].detail)

    def test_package_inside_the_pack_is_refused(self) -> None:
        made = S.node(self.base / "own", self.authority.first, self.authority.root).write()
        with self.assertRaises(ValueError):
            self.qualify(made, consumed_package=[str(made.pack / "product")])


for inherited in [name for name in dir(E.ClosureCase) if name.startswith("test_")]:
    setattr(LawCase, inherited, None)


if __name__ == "__main__":
    unittest.main()
