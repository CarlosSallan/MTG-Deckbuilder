from collections import OrderedDict
from datetime import datetime, timedelta, timezone

from app.etl.client import SourceError
from app.etl.edhrec import MAX_FAILS, get_slug, load_card, load_commander, load_names

RETRY_AFTER = timedelta(minutes=10)

# lo que falta por pedir a edhrec
pending = OrderedDict()
# lo que ha fallado hace poco, para no pedirlo todo el rato
failed = {}


def has_failed(key):
    if key not in failed:
        return False
    age = datetime.now(timezone.utc) - failed[key]
    return age < RETRY_AFTER


def add(kind, card, first=False):
    key = (kind, card["_id"])
    if key not in pending:
        if has_failed(key):
            return False
        pending[key] = get_slug(card["name"])
    if first:
        pending.move_to_end(key, last=False)
    return True


async def run(db, result):
    names = await load_names(db)
    fails = 0
    while pending:
        key = next(iter(pending))
        kind, card_id = key
        slug = pending[key]
        # si va bien lo quitamos de fallados
        failed[key] = datetime.now(timezone.utc)
        try:
            if kind == "commanders":
                await load_commander(db, card_id, slug, names)
            else:
                await load_card(db, card_id, slug, names)
            del failed[key]
            fails = 0
            result["fetched"] += 1
            result["stored"] += 1
        except SourceError as e:
            result["errors"].append(f"{slug}: {e}")
            fails += 1
        finally:
            del pending[key]

        if fails == MAX_FAILS:
            # esta caido, dejamos el resto para luego
            for other in pending:
                failed[other] = datetime.now(timezone.utc)
            pending.clear()
            raise SourceError("edhrec: demasiados fallos seguidos")
