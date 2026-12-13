import pytest

from app.search import contains, parse_search


# lo que escribe el usuario y el filtro que tiene que salir
@pytest.mark.parametrize("text, expected", [
    ("sol", {"name": contains("sol")}),
    ("sol ring", {"$and": [{"name": contains("sol")}, {"name": contains("ring")}]}),
    ('o:"draw a card"', {"oracle_text": contains("draw a card")}),
    ("-t:creature", {"$nor": [{"type_line": contains("creature")}]}),
    ("cmc<=3", {"cmc": {"$lte": 3.0}}),
    ("t:elf or t:goblin", {"$or": [{"type_line": contains("elf")}, {"type_line": contains("goblin")}]}),
    (
        "(t:elf or t:goblin) pow>2",
        {"$and": [
            {"$or": [{"type_line": contains("elf")}, {"type_line": contains("goblin")}]},
            {"power": {"$gt": 2.0}},
        ]},
    ),
    # con : valen tambien las que tienen mas colores
    ("c:wu", {"colors": {"$all": ["W", "U"]}}),
    (
        'o:"vigilance" colors:ug -art:dragon',
        {"$and": [
            {"oracle_text": contains("vigilance")},
            {"colors": {"$all": ["U", "G"]}},
            {"$nor": [{"art_tags": "dragon"}]},
        ]},
    ),
    ("c=wu", {"colors": {"$all": ["W", "U"], "$size": 2}}),
])
def test_syntax(text, expected):
    condition, ignored = parse_search(text)
    assert condition == expected
    assert ignored == []


def test_unknown_filters_are_ignored():
    condition, ignored = parse_search("ring foo:bar cmc:tres")
    assert condition == {"name": contains("ring")}
    assert ignored == ["foo:bar", "cmc:tres"]


@pytest.mark.parametrize("text", ["", "()", ")(", '"', "((((", "-", "or", "o:", 'o:"', "!", "a" * 300, "(a " * 100])
def test_strange_text_does_not_break(text):
    parse_search(text)
