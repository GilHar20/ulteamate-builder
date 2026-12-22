'''
Helper functions for the UTM Geometry Nodes modifiers.
Finds UTM modifiers on objects and curves by name or node group,
reads and writes their socket values, and converts enum values
between the modifier sockets and the PropertyGroups.
'''



_UTM_GN_CONSTRUCT = "UTM.Builder_Construct_GN"
_UTM_GN_LINK_FLOOR = "UTM.Builder_LinkFloor_GN"

_UTM_GN_MARKER = (
    "UTM.Builder_CurveAttributes_GN",
    "UTM.Builder_CurveElements_GN",
    "UTM.Builder_ElementID_GN",
)

CONSTRUCT_SOCKETS = {
    "floors_collection": "Socket_2",
}

CURVE_ATTRIBUTES_SOCKETS = {
    "floor_visibility": "Socket_18",
    "array": "Socket_3",
    "maximum_height": "Socket_23",
    "ID": "Socket_22",
    "main_inset": "Socket_10",
    "height": "Socket_4",
    "floor_ceiling": "Socket_5",
    "floor_inset": "Socket_24",
    "ceiling_inset": "Socket_25",
    "thickness": "Socket_15",
    "direction_bottom": "Socket_16",
    "direction_top": "Socket_17",
    "top_material": "Socket_19",
    "sides_material": "Socket_20",
    "bottom_material": "Socket_21",
}

SEGMENT_SOCKETS = {
    "segment_index": "Socket_2",
    "is_split": "Socket_10",
    "fit_method": "Socket_4",
    "fixed_number": "Socket_5",
    "select_method": "Socket_6",
    "select_per_segment": "Socket_7",
    "sequence_offset": "Socket_8",
    "random_index": "Socket_9",
    "element_index": "Socket_3",
}

CURVE_ELEMENTS_SOCKETS = {
    "object": "Socket_4",
    "element_type": "Socket_5",
    "up_stretched": "Socket_6",
    "is_empty": "Socket_9",
    "empty_bounds": "Socket_10",
    "correct_uv": "Socket_11",
}

LINK_FLOOR_SOCKETS = {
    "curves_collection": "Socket_2",
    "height_offset": "Socket_3",
    "floor_visibility": "Socket_4",
}


def _match_enum_item(enum_items, value):
    if enum_items is None or len(enum_items) == 0:
        return None
    if isinstance(value, int):
        if 0 <= value < len(enum_items):
            return enum_items[value]
        return None
    if not isinstance(value, str):
        return None
    raw = value.strip()
    upper = raw.upper()
    for item in enum_items:
        if item.identifier == raw or item.identifier.upper() == upper:
            return item
        if item.name == raw or item.name.upper() == upper:
            return item
    return None


def _coerce_for_socket_input(modifier, socket_id, value):
    """PropertyGroup / RNA value -> modifier socket value (e.g. BOTTOM -> Bottom)."""
    socket_inp = _socket_input(modifier, socket_id)
    if socket_inp is not None:
        enum_items = getattr(socket_inp, "enum_items", None)
        item = _match_enum_item(enum_items, value)
        if item is not None:
            return item.identifier
    if isinstance(value, str) and value.isascii() and value.isupper():
        return value.capitalize()
    return value


def coerce_value_for_pg_property(pg, prop_name, value):
    """Modifier socket value -> PropertyGroup enum identifier (e.g. Bottom -> BOTTOM)."""
    prop = pg.bl_rna.properties.get(prop_name)
    if prop is None or prop.type != "ENUM":
        return value
    item = _match_enum_item(prop.enum_items, value)
    if item is not None:
        return item.identifier
    return value


def set_pg_property(pg, prop_name, value):
    if value is None:
        return False
    value = coerce_value_for_pg_property(pg, prop_name, value)
    try:
        setattr(pg, prop_name, value)
    except (TypeError, ValueError):
        return False
    return True


_SOCKET_TABLES = (
    ("UTM.Builder_Construct_GN", CONSTRUCT_SOCKETS),
    ("UTM.Builder_CurveAttributes_GN", CURVE_ATTRIBUTES_SOCKETS),
    ("UTM.Builder_CurveElements_GN", CURVE_ELEMENTS_SOCKETS),
    ("UTM.Builder_ElementID_GN", SEGMENT_SOCKETS),
    ("UTM.Builder_LinkFloor_GN", LINK_FLOOR_SOCKETS),
)


def _get_socket_identifier(modifier, property_name: str):
    # Match by modifier name first, then by node group name (the modifier may have been renamed)
    node_group = getattr(modifier, "node_group", None)
    for name in (modifier.name, node_group.name if node_group else ""):
        for marker, sockets in _SOCKET_TABLES:
            if marker in name:
                return sockets[property_name]
    raise KeyError(
        "Unknown modifier %r or property %r" % (modifier.name, property_name)
    )


def _socket_input(modifier, socket_id):
    """Return None if modifier missing, no node group, or socket not exist."""
    if modifier is None:
        return None
    return getattr(modifier.properties.inputs, socket_id, None)


def _is_kind(modifier, marker):
    """True if the modifier is a Geometry Nodes modifier whose name or node group name contains marker."""
    if modifier is None or modifier.type != "NODES":
        return False
    if marker in modifier.name:
        return True
    return modifier.node_group is not None and marker in modifier.node_group.name


def _correct_named(modifier, marker):
    """Return modifier only if it is the expected kind of UTM modifier, else None."""
    if not _is_kind(modifier, marker):
        return None
    return modifier


def _get_socket_value(modifier, property_name: str, default=None):
    if modifier is None:
        return default
    socket_id = _get_socket_identifier(modifier, property_name)
    socket_input = _socket_input(modifier, socket_id)
    if socket_input is None:
        print(f"UTM Builder: '{property_name}' ({socket_id}) is missing on modifier '{modifier.name}'. The asset library may be outdated.")
        return default
    return socket_input.value


def _set_socket_value(modifier, property_name: str, value):
    if modifier is None:
        return False
    socket_id = _get_socket_identifier(modifier, property_name)
    socket_input = _socket_input(modifier, socket_id)
    if socket_input is None:
        print(f"UTM Builder: '{property_name}' ({socket_id}) is missing on modifier '{modifier.name}'. The asset library may be outdated.")
        return False
    new_value = _coerce_for_socket_input(modifier, socket_id, value)
    socket_input.value = new_value
    return True




def _is_utm_modifier(modifier):
    return any(_is_kind(modifier, marker) for marker in _UTM_GN_MARKER)


def construct_modifier(obj):
    """Return the Construct modifier, by modifier name first, then by node group name. None if not found."""
    if obj is None:
        return None
    # Prefer a name match, so a renamed copy elsewhere in the stack does not win
    for modifier in obj.modifiers:
        if modifier.type == "NODES" and _UTM_GN_CONSTRUCT in modifier.name:
            return modifier
    for modifier in obj.modifiers:
        if _is_kind(modifier, _UTM_GN_CONSTRUCT):
            return modifier
    return None


def filter_all_curve_modifiers(curve_pg, index=None):
    curve_obj = curve_pg.curve_object
    if curve_obj is None:
        return [] if index is None else None
    modifiers = [mod for mod in curve_obj.modifiers if _is_utm_modifier(mod)]
    if index is None:
        return modifiers
    if 0 <= index < len(modifiers):
        return modifiers[index]
    return None


def curve_attributes_modifier(curve_pg):
    return _correct_named(filter_all_curve_modifiers(curve_pg, 0), "UTM.Builder_CurveAttributes_GN")


def _element_counts(curve_pg):
    main = curve_pg.main_elements.objects if curve_pg.main_elements else ()
    corner = curve_pg.corner_elements.objects if curve_pg.corner_elements else ()
    return len(main), len(corner)


def curve_elements_modifier(curve_pg, element_index, element_type):
    main_count, _ = _element_counts(curve_pg)
    base = 1
    if element_type == "corner_elements":
        base += main_count
    index = base + element_index
    return _correct_named(filter_all_curve_modifiers(curve_pg, index), "UTM.Builder_CurveElements_GN")


def element_id_modifier(curve_pg, segment_index):
    main_count, corner_count = _element_counts(curve_pg)
    index = 1 + main_count + corner_count + segment_index
    return _correct_named(filter_all_curve_modifiers(curve_pg, index), "UTM.Builder_ElementID_GN")


def link_floor_modifier(instance_obj):
    if instance_obj is None:
        return None
    for modifier in instance_obj.modifiers:
        if _is_kind(modifier, _UTM_GN_LINK_FLOOR):
            return modifier
    return None
