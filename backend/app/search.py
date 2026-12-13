import re

# convierte una busqueda como las de scryfall en un filtro de mongo
# t:creature o:"draw a card" cmc<=3  ->  {"$and": [...]}

TOKEN = re.compile(r'-?\(|\)|-?!?(?:[a-z]+(?:!=|<=|>=|[:=<>]))?(?:"[^"]*"?|[^\s()"]+)', re.IGNORECASE)
FILTER = re.compile(r"([a-z]+)(!=|<=|>=|[:=<>])(.*)", re.IGNORECASE | re.DOTALL)
MAX_DEPTH = 10

TEXT_FIELDS = {
    "name": "name",
    "o": "oracle_text",
    "oracle": "oracle_text",
    "t": "type_line",
    "type": "type_line",
}
NUMBER_FIELDS = {
    "cmc": "cmc",
    "mv": "cmc",
    "manavalue": "cmc",
    "pow": "power",
    "power": "power",
    "tou": "toughness",
    "toughness": "toughness",
    "usd": "price_usd",
    "eur": "price_eur",
}
COLOR_FIELDS = {
    "c": "colors",
    "color": "colors",
    "colors": "colors",
    "id": "color_identity",
    "identity": "color_identity",
    "ci": "color_identity",
}
COLOR_NAMES = {
    "white": "w",
    "blue": "u",
    "black": "b",
    "red": "r",
    "green": "g",
    "colorless": "c",
}
OPERATORS = {":": "$eq", "=": "$eq", "!=": "$ne", "<": "$lt", "<=": "$lte", ">": "$gt", ">=": "$gte"}


def contains(text):
    # escape para que no nos cuelen una expresion regular
    return {"$regex": re.escape(text), "$options": "i"}


def only_colors(field, colors):
    # que no tenga ningun color fuera de estos
    return {field: {"$not": {"$elemMatch": {"$nin": colors}}}}


def color_filter(field, operator, value):
    value = value.lower()
    if value in ["m", "multicolor"]:
        return {f"{field}.1": {"$exists": True}}

    value = COLOR_NAMES.get(value, value)
    if not re.fullmatch("c|[wubrg]+", value):
        return None
    colors = []
    for letter in "WUBRG":
        if letter in value.upper():
            colors.append(letter)

    exact = {field: {"$size": len(colors)}}
    if colors:
        exact[field]["$all"] = colors

    # en scryfall c: es "al menos estos" e id: es "como mucho estos"
    if operator == ":":
        if not colors:
            operator = "="
        elif field == "colors":
            operator = ">="
        else:
            operator = "<="

    if operator == "=":
        return exact
    if operator == "!=":
        return {"$nor": [exact]}
    if operator == "<=":
        return only_colors(field, colors)
    if operator == "<":
        return {"$and": [only_colors(field, colors), {"$nor": [exact]}]}
    at_least = {}
    if colors:
        at_least = {field: {"$all": colors}}
    if operator == ">=":
        return at_least
    return {"$and": [at_least, {"$nor": [exact]}]}


def commander_filter():
    # criatura, vehiculo o nave legendaria, o que lo ponga en el texto
    front = "^[^/]*Legendary[^/]*(Creature|Vehicle|Spacecraft)"
    return {"$or": [{"type_line": {"$regex": front}}, {"oracle_text": contains("can be your commander")}]}


def parse_term(term):
    """Filtro de un solo trozo, None si no lo entendemos."""
    if term.startswith("!"):
        name = term[1:].replace('"', "")
        return {"name": {"$regex": f"^{re.escape(name)}$", "$options": "i"}}

    match = FILTER.fullmatch(term)
    if match is None:
        return {"name": contains(term.replace('"', ""))}

    key = match[1].lower()
    operator = match[2]
    value = match[3].replace('"', "").strip()
    if not value:
        return None

    if key in TEXT_FIELDS and operator in [":", "="]:
        return {TEXT_FIELDS[key]: contains(value)}
    if key in ["kw", "keyword"] and operator in [":", "="]:
        return {"keywords": {"$regex": f"^{re.escape(value)}$", "$options": "i"}}
    if key in ["art", "atag", "arttag"] and operator in [":", "="]:
        # las etiquetas van en minusculas y con guiones
        return {"art_tags": value.lower().replace(" ", "-")}
    if key in NUMBER_FIELDS and re.fullmatch(r"\d+(\.\d+)?", value):
        return {NUMBER_FIELDS[key]: {OPERATORS[operator]: float(value)}}
    if key in COLOR_FIELDS:
        return color_filter(COLOR_FIELDS[key], operator, value)
    if key == "is" and value.lower() == "commander":
        return commander_filter()
    return None


def join(operator, conditions):
    if len(conditions) == 1:
        return conditions[0]
    return {operator: conditions}


def parse_group(tokens, ignored, depth):
    # va sacando trozos hasta que se cierra el parentesis o se acaban
    options = []
    conditions = []
    while tokens:
        token = tokens.pop(0)
        if token == ")":
            break
        if token.lower() == "or":
            if conditions:
                options.append(join("$and", conditions))
            conditions = []
            continue
        if token.lower() == "and":
            continue

        negative = token.startswith("-") and len(token) > 1
        if token in ["(", "-("]:
            condition = parse_group(tokens, ignored, depth + 1)
            if depth >= MAX_DEPTH:
                condition = None
        else:
            text = token
            if negative:
                text = token[1:]
            condition = parse_term(text)
            if condition is None:
                ignored.append(token)

        if condition is None:
            continue
        if negative:
            condition = {"$nor": [condition]}
        conditions.append(condition)

    if conditions:
        options.append(join("$and", conditions))
    if not options:
        return None
    return join("$or", options)


def parse_search(text):
    """Devuelve el filtro y la lista de trozos que no hemos entendido."""
    tokens = TOKEN.findall(text)
    ignored = []
    conditions = []
    while tokens:
        # si sobra algun ) seguimos con lo que queda
        condition = parse_group(tokens, ignored, 0)
        if condition is not None:
            conditions.append(condition)
    if not conditions:
        return None, ignored
    return join("$and", conditions), ignored
