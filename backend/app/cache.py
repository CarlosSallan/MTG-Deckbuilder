import time

# lo que solo cambia con la carga diaria lo guardamos un rato en memoria asi no vamos a atlas en cada peticion
TTL = 10 * 60
MAX_ITEMS = 100

items = {}


def get(key):
    item = items.get(key)
    if item is None:
        return None
    value, until = item
    if time.monotonic() > until:
        del items[key]
        return None
    return value


def put(key, value):
    if key not in items and len(items) >= MAX_ITEMS:
        # fuera el que lleva mas tiempo
        oldest = next(iter(items))
        del items[oldest]
    items[key] = (value, time.monotonic() + TTL)


def clear():
    items.clear()
