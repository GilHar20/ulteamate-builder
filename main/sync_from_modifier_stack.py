'''
Operator to sync a building from the modifier stack and collaetion hierarchy.
Useful for moving .blend files between computers without worrying about the addon being installed.
Or in any case were the addon is disabled, possibly in a version jump without backwards compatibility.

It will try to build the entire property group structure from scratch.
'''


import re
import bpy

from ..utilities import gn_sockets
from . import operators



# Returned for a socket that does not exist, to tell it apart from an empty one (None)
_MISSING = object()

_UTM_MODIFIERS = ("Construct_GN", "CurveAttributes_GN", "CurveElements_GN", "ElementID_GN", "LinkFloor_GN")

_FLOOR_ID_FROM_NAME = re.compile(r"_Floor(\d+)(?:_|$)")
_CURVE_ATTRIBUTE_FIELDS = (
    ("Socket_10", "main_inset"),
    ("Socket_24", "floor_inset"),
    ("Socket_25", "ceiling_inset"),
    ("Socket_4", "height"),
    ("Socket_5", "floor_ceiling"),
    ("Socket_15", "thickness"),
    ("Socket_16", "direction_bottom"),
    ("Socket_17", "direction_top"),
    ("Socket_19", "top_material"),
    ("Socket_20", "sides_material"),
    ("Socket_21", "bottom_material"),
)

_CURVE_ELEMENT_GROUPS = (
    ("main_elements", "main_elements"),
    ("corner_elements", "corner_elements"),
)
_CURVE_ELEMENT_GROUP_NAMES = frozenset(name for name, _ in _CURVE_ELEMENT_GROUPS)


def _set_or_log(pg, prop_name, value, label, failures):
    if value is _MISSING or not gn_sockets.set_pg_property(pg, prop_name, value):
        failures.append(f"{label}: {prop_name} not found")


def _prepare_curve_element_groups(curve):
    """Reset nested UTMBUILDER_PG_utm_elements_group pointers on a curve."""
    for group_attr, type_name in _CURVE_ELEMENT_GROUPS:
        group = getattr(curve, group_attr)
        if group is None:
            continue
        group.element_type = type_name
        group.objects.clear()
        group.active_element_index = 0


def _sync_curve_from_modifiers(curve, curve_obj, failures):
    curve_label = f"Floor {curve.floor_ID} / Curve {curve.ID}"
    _prepare_curve_element_groups(curve)
    curve.segments.clear()
    curve.active_segment_index = 0

    segment_settings = []
    # Modifiers are ordered main elements first, then corner elements. The socket switches the type
    element_type = "main_elements"

    for modifier in curve_obj.modifiers:
        if modifier.type != "NODES":
            continue

        if gn_sockets._is_kind(modifier, "CurveAttributes_GN"):
            for _socket_id, field_name in _CURVE_ATTRIBUTE_FIELDS:
                value = gn_sockets._get_socket_value(modifier, field_name, default=_MISSING)
                if value is None:
                    continue
                _set_or_log(curve, field_name, value, curve_label, failures)

            curve_id = gn_sockets._get_socket_value(modifier, "ID")
            if isinstance(curve_id, int):
                curve.ID = curve_id

        elif gn_sockets._is_kind(modifier, "CurveElements_GN"):
            socket_element_type = gn_sockets._get_socket_value(modifier, "element_type")
            if socket_element_type in _CURVE_ELEMENT_GROUP_NAMES:
                element_type = socket_element_type
            else:
                failures.append(f"{curve_label} / {modifier.name}: element type not found, used {element_type}")
            element_object = gn_sockets._get_socket_value(modifier, "object")
            if element_object is None and not gn_sockets._get_socket_value(modifier, "is_empty"):
                failures.append(f"{curve_label} / {modifier.name}: object not found, element skipped")
                continue
            elements = getattr(curve, element_type)
            if elements is None:
                continue
            elements.element_type = element_type
            element = elements.objects.add()
            element.ID = len(elements.objects) - 1
            element.element_type = element_type
            element.host_curve = curve_obj
            element.object = element_object
            element_label = f"{curve_label} / {element_type} {element.ID}"
            for prop_name in ("is_empty", "empty_bounds", "up_stretched", "correct_uv"):
                value = gn_sockets._get_socket_value(modifier, prop_name)
                _set_or_log(element, prop_name, value, element_label, failures)

        elif gn_sockets._is_kind(modifier, "ElementID_GN"):
            segment_settings.append({
                "ID": gn_sockets._get_socket_value(modifier, "segment_index"),
                "is_split": gn_sockets._get_socket_value(modifier, "is_split"),
                "fit_method": gn_sockets._get_socket_value(modifier, "fit_method"),
                "fixed_number": gn_sockets._get_socket_value(modifier, "fixed_number"),
                "select_method": gn_sockets._get_socket_value(modifier, "select_method"),
                "select_per_segment": gn_sockets._get_socket_value(modifier, "select_per_segment"),
                "sequence_offset": gn_sockets._get_socket_value(modifier, "sequence_offset"),
                "random_index": gn_sockets._get_socket_value(modifier, "random_index"),
                "element_index": gn_sockets._get_socket_value(modifier, "element_index"),
            })

    operators._sync_segments_to_curves(curve)

    for index, settings in enumerate(segment_settings):
        if index >= len(curve.segments):
            break
        segment = curve.segments[index]
        segment.ID = index
        if isinstance(settings.get("ID"), int):
            segment.ID = settings["ID"]
        segment_label = f"{curve_label} / Segment {index}"
        for prop_name in ("is_split", "fit_method", "fixed_number", "select_method",
                          "select_per_segment", "sequence_offset", "random_index", "element_index"):
            _set_or_log(segment, prop_name, settings.get(prop_name), segment_label, failures)


def _first_curve_attributes_modifier(curves_collection):
    for obj in curves_collection.objects:
        if obj.type != "CURVE":
            continue
        for modifier in obj.modifiers:
            if gn_sockets._is_kind(modifier, "CurveAttributes_GN"):
                return modifier
    return None


def _floor_array_from_collection(curves_collection):
    modifier = _first_curve_attributes_modifier(curves_collection)
    if modifier is None:
        return 1
    value = gn_sockets._get_socket_value(modifier, "array")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    return 1


def _floor_visibility_from_collection(curves_collection):
    modifier = _first_curve_attributes_modifier(curves_collection)
    if modifier is None:
        return True
    value = gn_sockets._get_socket_value(modifier, "floor_visibility")
    if value is None:
        return True
    return bool(value)


def _floor_curves_sorted(floor_collection):
    curves = []
    for obj in floor_collection.objects:
        if obj.type != "CURVE":
            continue
        for modifier in obj.modifiers:
            if gn_sockets._is_kind(modifier, "CurveAttributes_GN"):
                curves.append(obj)
                break
    return sorted(curves, key = lambda obj: obj.location.z)


def _find_link_floor(floor_collection):
    for obj in floor_collection.objects:
        for modifier in obj.modifiers:
            if gn_sockets._is_kind(modifier, "LinkFloor_GN"):
                return obj, modifier
    return None, None


def _floors_ordered(floors_collection):
    """Floor order follows collection names (build_*_FloorN), not world Z. Linked floors are detected by LinkFloor_GN"""

    ordered = []
    for curves_collection in floors_collection.children:
        if not curves_collection.objects:
            continue

        match = _FLOOR_ID_FROM_NAME.search(curves_collection.name)
        floor_name_id = int(match.group(1)) if match else 10 ** 9
        instance_obj, link_modifier = _find_link_floor(curves_collection)
        if link_modifier is not None:
            ordered.append((
                "linked",
                curves_collection,
                [],
                instance_obj,
                link_modifier,
                floor_name_id,
            ))
            continue

        curves = _floor_curves_sorted(curves_collection)
        if not curves:
            continue

        ordered.append((
            "source",
            curves_collection,
            curves,
            None,
            None,
            floor_name_id,
        ))

    ordered.sort(key = lambda item: (item[5], item[1].name))
    return ordered


def _find_floors_collection(base_object, construct_modifier):
    floors_collection = gn_sockets._get_socket_value(construct_modifier, "floors_collection")
    if floors_collection is not None:
        return floors_collection, False

    candidates = []
    for parent_collection in base_object.users_collection:
        for child in parent_collection.children:
            if "_Floors" in child.name and child not in candidates:
                candidates.append(child)
    if len(candidates) == 1:
        return candidates[0], True
    if len(candidates) > 1:
        return None, False

    building_name = base_object.name.split("_Constructor")[0]
    floors_collection = bpy.data.collections.get(building_name + "_Floors")
    if floors_collection is not None:
        return floors_collection, True
    return None, False


def _find_modifier_without_node_group(objects):
    """Return (object, modifier) for the first ULTEAMMATE modifier whose node group is missing, else (None, None)."""
    for obj in objects:
        for modifier in obj.modifiers:
            if not any(gn_sockets._is_kind(modifier, marker) for marker in _UTM_MODIFIERS):
                continue
            if modifier.node_group is None or modifier.node_group.is_missing:
                return obj, modifier
    return None, None


class UTMBUILDER_OT_sync_from_modifier_stack(bpy.types.Operator):
    bl_idname = "utmbuilder.sync_from_modifier_stack"
    bl_label = "Sync from modifier stack"
    bl_description = "Sync the building from the outliner hierarchy and objects modifier to property groups"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}


    def execute(self, context):
        base_object = context.view_layer.objects.active
        if base_object is None:
            self.report({"ERROR"}, "No object selected for syncing")
            return {"CANCELLED"}

        construct_modifier = gn_sockets.construct_modifier(base_object)

        if construct_modifier is None:
            self.report({"ERROR"}, "Object does not have construct modifier!")
            return {"CANCELLED"}

        obj, modifier = _find_modifier_without_node_group([base_object])
        if modifier is not None:
            self.report({"ERROR"}, f"{obj.name} / {modifier.name}: node group is missing. Cannot sync")
            return {"CANCELLED"}

        building = base_object.utm_building
        building_collection = None
        floors_collection, restored = _find_floors_collection(base_object, construct_modifier)
        if floors_collection is None:
            self.report({"ERROR"}, "Floors collection is missing! Cannot proceed")
            return {"CANCELLED"}

        # Check every modifier first, so a missing node group stops Sync before the floors are cleared
        obj, modifier = _find_modifier_without_node_group(floors_collection.all_objects)
        if modifier is not None:
            self.report({"ERROR"}, f"{obj.name} / {modifier.name}: node group is missing. Cannot sync")
            return {"CANCELLED"}

        if restored:
            gn_sockets._set_socket_value(construct_modifier, "floors_collection", floors_collection)
            self.report({"INFO"}, f"Floors collection was empty, restored {floors_collection.name}")

        for collection in bpy.data.collections:
            if floors_collection.name in collection.children:
                building_collection = collection
        if building_collection is None:
            self.report({"ERROR"}, "Construct modifier has no building collection")
            return {"CANCELLED"}

        elements_collection = None
        for collection in building_collection.children:
            if "_Elements" in collection.name:
                elements_collection = collection

        if elements_collection is None:
            self.report({"ERROR"}, "Elements collection is missing! Cannot proceed")
            return {"CANCELLED"}

        building.is_utm_building = True
        building.name = building_collection.name
        building.building_collection = building_collection
        building.floors_collection = floors_collection
        building.elements_collection = elements_collection
            
        floors_ordered = _floors_ordered(floors_collection)

        source_index_by_collection = {}
        for idx, spec in enumerate(floors_ordered):
            if spec[0] == "source":
                source_index_by_collection[spec[1]] = idx

        failures = []
        building.floors.clear()
        for floor_index, floor_spec in enumerate(floors_ordered):
            kind = floor_spec[0]
            curves_collection = floor_spec[1]
            curve_objects = floor_spec[2]
            instance_obj = floor_spec[3]
            link_modifier = floor_spec[4]

            floor = building.floors.add()
            floor.ID = floor_index
            floor.curves_collection = curves_collection

            if kind == "linked":
                floor.is_linked = True
                floor.instance_object = instance_obj
                source_collection = gn_sockets._get_socket_value(link_modifier, "curves_collection")
                floor.linked_ID = source_index_by_collection.get(source_collection, -1)
                floor.array = 1
                visibility = gn_sockets._get_socket_value(link_modifier, "floor_visibility")
                floor.floor_visibility = True if visibility is None else bool(visibility)
                continue

            floor.is_linked = False
            floor.instance_object = None
            floor.array = _floor_array_from_collection(curves_collection)
            attributes_modifier = _first_curve_attributes_modifier(curves_collection)
            if attributes_modifier is not None and gn_sockets._get_socket_value(attributes_modifier, "array") is None:
                failures.append(f"Floor {floor_index}: array not found")
            floor.floor_visibility = _floor_visibility_from_collection(curves_collection)

            for curve_index, curve_obj in enumerate(curve_objects):
                curve = floor.curves.add()
                curve.main_elements.element_type = "main_elements"
                curve.corner_elements.element_type = "corner_elements"
                curve.ID = curve_index
                curve.floor_ID = floor_index
                curve.curve_object = curve_obj
                _sync_curve_from_modifiers(curve, curve_obj, failures)

            floor.active_curve_index = min(floor.active_curve_index, max(0, len(floor.curves) - 1))

        building.active_floor_index = 0

        context.view_layer.objects.active = base_object
        bpy.ops.utmbuilder.evaluate_building()

        if failures:
            print("ULTEAMMATE Sync: values not found, defaults used:")
            for line in failures:
                print("  " + line)

            def draw(menu, _context):
                for line in failures:
                    menu.layout.label(text = line, icon = 'ERROR')

            context.window_manager.popup_menu(draw, title = "Sync: values not found", icon = 'ERROR')
            self.report({"WARNING"}, "Synced %d floor(s), %d value(s) not found, defaults used" % (len(floors_ordered), len(failures)))
            return {"FINISHED"}

        self.report({"INFO"}, "Synced %d floor(s) from modifier stack" % len(floors_ordered))
        return {"FINISHED"}
