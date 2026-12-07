"""The player's pack: a fixed number of places holding stacks of items; four more for what he
wears (armour, amulet, boots, cloak); once he owns a herb bag, a row of small places that hold
herbs, berries, resin and linen only; and a belt. On the belt hang the knife, flint and steel, the
pipe and the water bottle, and the purse with his silver; the belt pouch holds two things to eat
or to tend a wound with, at hand without opening the pack. What is on the belt takes no place in
the pack and cannot be dropped. And the quiver: only the arrows in it can be shot (see QUIVER in
stats.py)."""
from .items import ITEMS
from .stats import BELT, HERB_BAG, QUICK_SLOTS, QUIVER, WEAR_SLOTS

SLOTS = 30
COLUMNS = 6
BAG_SLOTS = HERB_BAG["places"]
WORN = tuple(k for k, _label in WEAR_SLOTS)
QUICK = QUICK_SLOTS
QUIVER_PLACES = QUIVER["places"] + 1    # (the last place is the pouch for musket bullets)
BULLETS = QUIVER_PLACES - 1


def quick_fits(item):
    """Can a thing be kept at hand on the belt? Whatever is eaten, drunk or laid on a wound."""
    return ITEMS.get(item, {}).get("kind") in ("food", "remedy")


class Inventory:
    def __init__(self):
        self.slots = [None] * SLOTS          # each entry: [item id, count] or None
        self.bag = [None] * BAG_SLOTS        # the herb bag (used only when he owns one)
        self.bag_owned = False
        self.worn = {k: None for k in WORN}  # place -> item id or None
        self.belt = {k: False for k in BELT}  # which of the small things hang on the belt
        self.coins = 0                       # the silver in the purse
        self.quick = [None] * QUICK          # the belt pouch: [item id, count] or None
        self.quiver = [None] * QUIVER_PLACES  # the quiver: [kind of arrow, count] or None
        self.fighting = False                # somebody is after the ranger: no time to fill the quiver
        self.spill = []                      # what a loaded game had and the pack has no room for: [item, count]

    # ------------------------------------------------------------------ queries
    def _carried(self):
        return (self.slots + self.bag if self.bag_owned else self.slots) + self.quick + self.quiver

    # ---- the quiver
    def quiver_total(self):
        """How many arrows are in the quiver (not the bullets in its pouch)."""
        return sum(s[1] for s in self.quiver[:BULLETS] if s is not None)

    def quiver_count(self, item):
        return sum(s[1] for s in self.quiver if s is not None and s[0] == item)

    def quiver_kinds(self):
        """The kinds of arrow in the quiver (for the bow: not the crossbow's bolts, nor the bullets)."""
        return [s[0] for s in self.quiver[:BULLETS] if s is not None and s[0] != "bolt"]

    def bullets(self):
        """The bullets in the quiver's pouch."""
        s = self.quiver[BULLETS]
        return s[1] if s is not None else 0

    def pack_arrows(self):
        """How many arrows lie in the pack (both kinds together; those in the quiver not counted)."""
        return sum(s[1] for s in self.slots if s is not None and ITEMS[s[0]]["kind"] == "ammo")

    def arrow_room(self, item):
        """How many more arrows of a kind he can carry: in the quiver (unless he is in a fight) and in the pack."""
        room = max(0, QUIVER["pack"] - self.pack_arrows())
        if not self.fighting:
            room += self.quiver_room(item)
        return room

    def quiver_room(self, item):
        """How many more arrows of a kind the quiver takes (none, if it has no place for the kind): up to so
        many in all, but of each kind always up to QUIVER["each"], however full it is. For bullets, how
        many more its pouch takes (the quiver has a pouch for them besides its arrows)."""
        kind = ITEMS.get(item, {}).get("kind")
        if kind == "bullet":
            return max(0, QUIVER["bullets"] - self.bullets())
        if kind != "ammo":
            return 0
        if not any(s is None or s[0] == item for s in self.quiver[:BULLETS]):
            return 0
        return max(0, QUIVER["holds"] - self.quiver_total(), QUIVER["each"] - self.quiver_count(item))

    def to_quiver(self, item, count):
        """Put arrows (or bullets) into the quiver. Returns how many found room in it."""
        n = min(count, self.quiver_room(item))
        if n <= 0:
            return 0
        if ITEMS[item]["kind"] == "bullet":
            if self.quiver[BULLETS] is None:
                self.quiver[BULLETS] = [item, n]
            else:
                self.quiver[BULLETS][1] += n
            return n
        for s in self.quiver[:BULLETS]:
            if s is not None and s[0] == item:
                s[1] += n
                return n
        self.quiver[self.quiver.index(None)] = [item, n]
        return n

    def fill_quiver(self, index, rows=None):
        """Arrows from a place of the pack into the quiver. Returns how many went in."""
        rows = self.slots if rows is None else rows
        s = rows[index]
        if s is None:
            return 0
        n = self.to_quiver(s[0], s[1])
        s[1] -= n
        if s[1] <= 0:
            rows[index] = None
        return n

    def from_quiver(self, k):
        """Back into the pack with what is in place k of the quiver. True if all of it found room."""
        s = self.quiver[k]
        if s is None:
            return False
        self.quiver[k] = None
        left = self._stow(s[0], s[1])
        if left:
            self.quiver[k] = [s[0], left]
        return left == 0

    def take_arrow(self, item, count=1):
        """Take arrows of a kind out of the quiver (to shoot them). Returns how many there were."""
        for k, s in enumerate(self.quiver):
            if s is not None and s[0] == item:
                n = min(count, s[1])
                s[1] -= n
                if s[1] <= 0:
                    self.quiver[k] = None
                return n
        return 0

    def count(self, item):
        """How many of a thing he carries (what he wears is not counted, what is on his belt is)."""
        if item == "coin":
            return self.coins
        return sum(s[1] for s in self._carried() if s is not None and s[0] == item) + (1 if self.belt.get(item) else 0)

    def has(self, item, count=1):
        return self.count(item) >= count

    def fits(self, item):
        """Would one more of this go into the pack (on to a stack that has room, into an empty place,
        on to the belt, into the purse)? Nothing is moved."""
        if item == "coin" or (item in self.belt and not self.belt[item]) or (item == "herb_bag" and not self.bag_owned):
            return True
        stack = ITEMS[item]["stack"]
        places = [self.quick, self.slots]
        if self.bag_owned and item in HERB_BAG["holds"]:
            places.append(self.bag)
        for rows in places:
            for s in rows:
                if s is not None and s[0] == item and s[1] < stack:
                    return True
        return any(s is None for s in self.slots) or (self.bag_owned and item in HERB_BAG["holds"]
                                                        and any(s is None for s in self.bag))

    def free_slots(self):
        return sum(1 for s in self.slots if s is None)

    def wearing(self, item):
        return item in self.worn.values()

    def owns(self, item):
        """Carried or worn."""
        return self.wearing(item) or self.count(item) > 0

    def factor(self, what):
        """What the worn things do together, for effects that are a part of the usual (see stats.py)."""
        v = 1.0
        for item in self.worn.values():
            if item is not None:
                v *= ITEMS[item].get("wear", {}).get(what, 1.0)
        return v

    def amount(self, what):
        """The same for effects that add up (protect, warm)."""
        return sum(ITEMS[item].get("wear", {}).get(what, 0.0) for item in self.worn.values() if item is not None)

    # ------------------------------------------------------------------ changes
    def add(self, item, count=1, to_quiver=False):
        """Add items; returns how many did not fit. Silver goes into the purse, a herb bag and the
        small things of the belt on to the belt, more of what is in the belt pouch into the pouch,
        and arrows into the quiver while it has room (but not in a fight, unless to_quiver says so:
        an arrow he pulls out of the ground goes back where it came from)."""
        if item not in ITEMS or count <= 0:
            return count
        if item == "coin":
            self.coins += count
            return 0
        if ITEMS[item]["kind"] in ("ammo", "bullet") and (to_quiver or not self.fighting):
            count -= self.to_quiver(item, count)
            if count <= 0:
                return 0
        if item == "herb_bag" and not self.bag_owned:
            self.bag_owned = True
            count -= 1
            if count <= 0:
                return 0
        if item in self.belt and not self.belt[item]:
            self.belt[item] = True              # on to the belt with it
            count -= 1
            if count <= 0:
                return 0
        return self._stow(item, count)

    def _stow(self, item, count):
        """Into the pack (the herb bag, the belt pouch) with it. Returns how many did not fit."""
        stack = ITEMS[item]["stack"]
        over = 0
        if ITEMS[item]["kind"] == "ammo":           # (the pack takes so many arrows and no more)
            over = max(0, count - max(0, QUIVER["pack"] - self.pack_arrows()))
            count -= over
        places = [self.slots]
        if self.bag_owned and item in HERB_BAG["holds"]:
            places = [self.bag, self.slots]
        for rows in [self.quick] + places:   # first on to stacks that are there already
            for s in rows:
                if count <= 0:
                    break
                if s is not None and s[0] == item and s[1] < stack:
                    n = min(count, stack - s[1])
                    s[1] += n
                    count -= n
        for rows in places:
            for i in range(len(rows)):
                if count <= 0:
                    break
                if rows[i] is None:
                    n = min(count, stack)
                    rows[i] = [item, n]
                    count -= n
        return count + over

    def _trim_arrows(self):
        """(A game saved when the pack took any number of arrows: what is more than it takes now is put
        down at his feet, see spill.)"""
        over = self.pack_arrows() - QUIVER["pack"]
        for i in range(len(self.slots) - 1, -1, -1):
            s = self.slots[i]
            if over <= 0:
                break
            if s is not None and ITEMS[s[0]]["kind"] == "ammo":
                n = min(over, s[1])
                s[1] -= n
                over -= n
                self.spill.append([s[0], n])
                if s[1] <= 0:
                    self.slots[i] = None

    def remove(self, item, count=1):
        """Remove items; returns how many were actually removed. (From the pack first, then from
        the belt pouch and the quiver, last from the belt.)"""
        if item == "coin":
            n = min(count, self.coins)
            self.coins -= n
            return n
        removed = 0
        for rows in (self.slots, self.bag, self.quick, self.quiver):
            for i in range(len(rows) - 1, -1, -1):
                s = rows[i]
                if s is None or s[0] != item or removed >= count:
                    continue
                n = min(count - removed, s[1])
                s[1] -= n
                removed += n
                if s[1] <= 0:
                    rows[i] = None
        if removed < count and self.belt.get(item):
            self.belt[item] = False
            removed += 1
        return removed

    def take_slot(self, index, count=None, rows=None):
        """Remove (part of) a stack by its place; returns (item, count) or None."""
        rows = self.slots if rows is None else rows
        s = rows[index]
        if s is None:
            return None
        n = s[1] if count is None else min(count, s[1])
        s[1] -= n
        item = s[0]
        if s[1] <= 0:
            rows[index] = None
        return item, n

    def swap(self, a, b):
        self.slots[a], self.slots[b] = self.slots[b], self.slots[a]

    # ---- at hand
    def to_quick(self, k, index, rows=None):
        """Put the stack in a place of the pack (or of the bag: rows) at hand, in place k of the two.
        What was at hand there goes into the pack. True if something moved."""
        rows = self.slots if rows is None else rows
        s = rows[index]
        if s is None or not quick_fits(s[0]):
            return False
        old = self.quick[k]
        if old is not None and old[0] == s[0]:
            n = min(s[1], ITEMS[s[0]]["stack"] - old[1])
            old[1] += n
            s[1] -= n
            if s[1] <= 0:
                rows[index] = None
            return n > 0
        rows[index] = None
        self.quick[k] = None
        if old is not None:
            left = self.add(old[0], old[1])
            if left:                            # (cannot happen: a place has just become free)
                self.quick[k] = [old[0], left]
                rows[index] = s
                return False
        self.quick[k] = [s[0], s[1]]
        return True

    def from_quick(self, k):
        """Back into the pack with what is at hand in place k. True if all of it found room."""
        s = self.quick[k]
        if s is None:
            return False
        self.quick[k] = None
        left = self.add(s[0], s[1])
        if left:
            self.quick[k] = [s[0], left]
        return left == 0

    def swap_quick(self):
        self.quick.reverse()

    def take_quick(self, k, count=1):
        """Take pieces from what is at hand in place k; returns (item, count) or None."""
        return self.take_slot(k, count, self.quick)

    # ---- wearing
    def wear(self, index):
        """Put on the thing in a place of the pack (what was worn there before goes into that place).
        Returns the item, or None if it cannot be worn."""
        s = self.slots[index]
        if s is None:
            return None
        item = s[0]
        place = ITEMS[item]["kind"]
        if place not in self.worn:
            return None
        old = self.worn[place]
        self.worn[place] = item
        s[1] -= 1
        if s[1] <= 0:
            self.slots[index] = None
        if old is not None:
            self.add(old, 1)
        return item

    def wear_item(self, item):
        """Put on one piece of a thing that lies in the pack, if its place is free. True if done."""
        place = ITEMS.get(item, {}).get("kind")
        if place not in self.worn or self.worn[place] is not None:
            return False
        for i, s in enumerate(self.slots):
            if s is not None and s[0] == item:
                self.wear(i)
                return True
        return False

    def take_off(self, place):
        """Back into the pack with it. Returns the item, or None if nothing was worn or there is no room."""
        item = self.worn.get(place)
        if item is None or self.add(item, 1) != 0:
            return None
        self.worn[place] = None
        return item

    def clear_carried(self):
        """Empty the pack and the bag; what is worn and what is on the belt stays."""
        self.slots = [None] * SLOTS
        self.bag = [None] * BAG_SLOTS

    def clear(self):
        self.clear_carried()
        self.bag_owned = False
        self.worn = {k: None for k in WORN}
        self.belt = {k: False for k in BELT}
        self.coins = 0
        self.quick = [None] * QUICK
        self.quiver = [None] * QUIVER_PLACES
        self.fighting = False

    def _to_quiver(self):
        """(A game saved before there was a quiver: the arrows in the pack go into it, as many as fit.)"""
        for i, s in enumerate(self.slots):
            if s is not None and ITEMS[s[0]]["kind"] == "ammo":
                self.fill_quiver(i)

    def _to_belt(self):
        """What lies in the pack although its place is on the belt goes there: the small things
        whose place on the belt is free, and all silver."""
        for item in BELT:
            if not self.belt[item]:
                for i, s in enumerate(self.slots):
                    if s is not None and s[0] == item:
                        s[1] -= 1
                        if s[1] <= 0:
                            self.slots[i] = None
                        self.belt[item] = True
                        break
        for rows in (self.slots, self.bag):
            for i, s in enumerate(rows):
                if s is not None and s[0] == "coin":
                    self.coins += s[1]
                    rows[i] = None

    # ------------------------------------------------------------------ saving
    def to_save(self):
        def rows(r):
            return [None if s is None else [s[0], s[1]] for s in r]
        return dict(slots=rows(self.slots), bag=rows(self.bag), bag_owned=self.bag_owned, worn=dict(self.worn),
                    belt=[k for k in BELT if self.belt[k]], coins=self.coins, quick=rows(self.quick),
                    quiver=rows(self.quiver))

    def from_save(self, data):
        self.clear()
        old = isinstance(data, list)            # a game saved before there were places for worn things
        slots = data if old else data.get("slots", [])
        for i, s in enumerate(slots[:SLOTS]):
            if s and s[0] in ITEMS and int(s[1]) > 0:
                self.slots[i] = [s[0], int(s[1])]
        if old:
            for item in ("armor", "amulet"):    # then the jerkin was worn simply by having it
                self.wear_item(item)
            self._to_belt()
            self.belt["pipe"] = True            # every ranger has his pipe
            self._to_quiver()
            self.spill = []
            self._trim_arrows()
            return
        self.bag_owned = bool(data.get("bag_owned"))
        later = []
        for i, s in enumerate(data.get("bag", [])):
            if s and s[0] in ITEMS and int(s[1]) > 0:
                if i < BAG_SLOTS and s[0] in HERB_BAG["holds"]:
                    self.bag[i] = [s[0], int(s[1])]
                else:                           # (a game saved when the bag was bigger, or held resin and linen)
                    later.append((s[0], int(s[1])))
        for place, item in data.get("worn", {}).items():
            if place in self.worn and item in ITEMS and ITEMS[item]["kind"] == place:
                self.worn[place] = item
        for k in data.get("belt", ()):
            if k in self.belt:
                self.belt[k] = True
        if "belt" not in data:                  # (saved before there was a belt)
            self.belt["pipe"] = True
        self.coins = max(0, int(data.get("coins", 0)))
        for i, s in enumerate(data.get("quick", [])[:QUICK]):
            if s and quick_fits(s[0]) and int(s[1]) > 0:
                self.quick[i] = [s[0], int(s[1])]
        self._to_belt()                         # (a game saved when bottle and silver still lay in the pack)
        for i, s in enumerate(data.get("quiver", [])[:QUIVER_PLACES]):
            if s and ITEMS.get(s[0], {}).get("kind") == "bullet" and int(s[1]) > 0:
                n = self.to_quiver(s[0], int(s[1]))
                if int(s[1]) > n:
                    later.append((s[0], int(s[1]) - n))
                continue
            if i >= BULLETS:
                continue
            if s and ITEMS.get(s[0], {}).get("kind") == "ammo" and int(s[1]) > 0:
                n = min(int(s[1]), self.quiver_room(s[0])) if self.quiver[i] is None else 0
                if n > 0:
                    self.quiver[i] = [s[0], n]
                if int(s[1]) > n:               # (a game saved when the quiver held more: into the pack with the rest)
                    later.append((s[0], int(s[1]) - max(n, 0)))
        if "quiver" not in data:
            self._to_quiver()
        self.spill = []
        self._trim_arrows()
        for item, count in later:               # what the bag no longer holds goes into the pack
            left = self._stow(item, count)
            if left:
                self.spill.append([item, left])
