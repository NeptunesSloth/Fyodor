from app.rules.selectors import Selector


def test_key_same_with_and_without_cache():
    a = Selector(types=("Creature",), controller="you")
    assert a.key() == 'sel:{"controller":"you","types":["Creature"]}'
    assert a.key() is a.key()  # cached
    b = Selector(types=["Creature"], controller="you")  # type: ignore[arg-type]  (unhashable: uncached, same text)
    assert b.key() == a.key()
