"""One function per acceptance case. Each runs the product and states what it must answer."""

import asyncio

import disposable_lending
from store import PORT, Store

WITNESSES = {}


def witness(name):
    def keep(function):
        WITNESSES[name] = function
        return function

    return keep


def recorded(store, loan="one"):
    request = {"loan": loan, "member": "m"}
    return asyncio.run(disposable_lending.record_loan(request=request, ports={PORT: store}))


def read_back(store, loan="one"):
    request = {"loan": loan}
    return asyncio.run(disposable_lending.read_back_loan(request=request, ports={PORT: store}))


@witness("loan.over_the_limit")
def over_the_limit():
    store = Store(used=2)
    assert recorded(store).outcome == "full"
    assert (store.used, store.notices) == (2, {})


@witness("loan.recorded_once")
def recorded_once():
    store = Store(limit=1)
    assert recorded(store).value == {"loan": "one"}
    again = recorded(store)
    assert (again.outcome_class, again.value) == ("replay", {"loan": "one"})
    assert store.used == 1


@witness("loan.undecided_then_read_back")
def undecided_then_read_back():
    store = Store(lost=True)
    assert recorded(store).outcome == "undecided"
    assert read_back(store).outcome == "recorded"
    assert read_back(store, "two").outcome == "undecided"
