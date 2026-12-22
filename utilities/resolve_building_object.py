'''
Safe lookups for the active building, floor, curve, segment and element.
Each resolver returns None instead of raising when the list is empty or the index is out of range.
'''


def _item_at(collection, index):
    """Return collection[index], or None if index is out of range (negative indices are rejected)."""
    if 0 <= index < len(collection):
        return collection[index]
    return None


def _resolve_building_object(context):
    if not context.view_layer.objects.active:
        return None
    active_object = context.view_layer.objects.active
    if active_object.utm_building.is_utm_building:
        building = active_object.utm_building
        return active_object, building

    # Resolve from curve object
    if not active_object.parent:
        return None
    if not active_object.parent.utm_building.is_utm_building:
        return None
    if active_object.type == 'CURVE':
        building = active_object.parent.utm_building
        return active_object.parent, building
    
    return None


def _is_utm_building(obj):
    if obj is None:
        return False
    building = getattr(obj, "utm_building", None)
    if building is None:
        return False
    return bool(getattr(building, "is_utm_building", False))


def _is_selectable(context, obj):
    if obj is None:
        return False
    try:
        return obj.visible_get(view_layer = context.view_layer)
    except (RuntimeError, ReferenceError):
        return False


def _is_in_view_layer(context, collection):
    """False when the collection, or one it sits in, is unticked in the Outliner."""
    layer_collections = [context.view_layer.layer_collection]
    while layer_collections:
        layer_collection = layer_collections.pop()
        if layer_collection.collection == collection and not layer_collection.exclude:
            return True
        layer_collections.extend(layer_collection.children)
    return False


def _resolve_floor(building, index=None):
    """Return (floors, index, floor). index defaults to the active floor; (None, None, None) if empty or out of range."""
    floors = building.floors
    if len(floors) == 0:
        return None, None, None
    active_floor_index = building.active_floor_index if index is None else index
    active_floor = _item_at(floors, active_floor_index)
    if active_floor is None:
        return None, None, None
    return floors, active_floor_index, active_floor


def _resolve_curve(floor, index=None):
    """Return (curves, index, curve). index defaults to the active curve; (None, None, None) if empty or out of range."""
    curves = floor.curves
    if len(curves) == 0:
        return None, None, None
    active_curve_index = floor.active_curve_index if index is None else index
    active_curve = _item_at(curves, active_curve_index)
    if active_curve is None:
        return None, None, None
    return curves, active_curve_index, active_curve


def _owner_curve(pg):
    if pg is None:
        return None
    try:
        path = pg.path_from_id()
    except ValueError:
        return None
    start = path.find(".curves[")
    if start == -1:
        return None
    end = path.find("]", start)
    try:
        return pg.id_data.path_resolve(path[:end + 1])
    except ValueError:
        return None


def _resolve_segment(curve, index=None):
    """Return (segments, index, segment). index defaults to the active segment; (None, None, None) if empty or out of range."""
    segemnts = curve.segments
    if len(segemnts) == 0:
        return None, None, None
    active_segment_index = curve.active_segment_index if index is None else index
    active_segment = _item_at(segemnts, active_segment_index)
    if active_segment is None:
        return None, None, None
    return segemnts, active_segment_index, active_segment


def _resolve_elements(curve, element_type, index=None):
    """Return (elements_group, index, element). index defaults to the active element; (None, None, None) if empty, unknown type or out of range."""
    elements_group = getattr(curve, element_type, None) if element_type else None
    if elements_group is None:
        return None, None, None
    if len(elements_group.objects) == 0:
        return None, None, None
    active_element_index = elements_group.active_element_index if index is None else index
    active_element = _item_at(elements_group.objects, active_element_index)
    if active_element is None:
        return None, None, None
    return elements_group, active_element_index, active_element