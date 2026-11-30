"""Small lit 3D models of things for the screens: the pack, trading, crafting, and the row of
things at the bottom of the picture."""
from panda3d.core import NodePath

from .items import ICON_POSE, item_node

_FIT = {}               # item -> (scale that fits it into a square of 1, its middle)


def icon_pose(item, size, copy=False):
    """An item's model turned to its best side and scaled to fit a square of `size`, without its look.
    With copy the mesh is the caller's own, to be flattened together with others."""
    hpr, tilt, fit = ICON_POSE.get(item, ((0, 0, 0), 0, 0.8))
    holder = NodePath("icon")
    # the mesh node is shared by every knife (or axe, or arrow) in the game: it must not be turned
    # itself, or the one in the ranger's hand turns with it
    model = holder.attachNewNode("pose")
    if copy:
        # a copy of the node itself: a NodePath made of the shared node would look for its way up to
        # the root, find several, and warn "has N parents; choosing arbitrary path to root"
        model.attachNewNode(item_node(item).copySubgraph())
    else:
        model.attachNewNode(item_node(item))
    model.setHpr(*hpr)
    holder.setR(tilt)
    if item not in _FIT:
        lo, hi = holder.getTightBounds()
        ext = max(hi[0] - lo[0], hi[2] - lo[2], 1e-4)
        center = ((lo[0] + hi[0]) * 0.5, (lo[1] + hi[1]) * 0.5, (lo[2] + hi[2]) * 0.5)
        _FIT[item] = (fit / ext, center)
    scale, center = _FIT[item]
    s = scale * size
    outer = NodePath("icon_fit")
    holder.reparentTo(outer)
    holder.setScale(s)
    holder.setPos(-center[0] * s, -center[1] * s, -center[2] * s)
    return outer


def icon_look(gfx, node):
    """What makes the models below `node` small lit pictures on a screen."""
    node.setShader(gfx.shaders.get("icon"))
    node.setTexture(gfx.tex.white)
    node.setDepthTest(True)
    node.setDepthWrite(True)
    node.setTwoSided(True)


def icon_model(gfx, item, size):
    """A small lit 3D model of an item, scaled to fit a square of `size`."""
    outer = icon_pose(item, size)
    icon_look(gfx, outer)
    return outer
