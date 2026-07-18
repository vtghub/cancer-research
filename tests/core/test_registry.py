from __future__ import annotations

import pytest

from cancer_research.core.registry import Registry


class _Base:
    pass


def test_register_and_get() -> None:
    registry: Registry[_Base] = Registry("thing")

    @registry.register("foo")
    class Foo(_Base):
        pass

    assert registry.get("foo") is Foo
    assert registry.names() == ["foo"]


def test_last_registered_wins() -> None:
    registry: Registry[_Base] = Registry("thing")

    @registry.register("foo")
    class FooV1(_Base):
        pass

    @registry.register("foo")
    class FooV2(_Base):
        pass

    assert registry.get("foo") is FooV2


def test_get_missing_raises_with_available_names() -> None:
    registry: Registry[_Base] = Registry("thing")
    registry.register("foo")(_Base)

    with pytest.raises(KeyError, match="foo"):
        registry.get("bar")
