def _resolve_building_object(context):
    if not context.view_layer.objects.active:
        return None
    active_object = context.view_layer.objects.active
    if not active_object.utm_building.is_utm_building:
        if not active_object.parent:
            return None
        if not active_object.parent.utm_building.is_utm_building:
            return None
        else:
            building = active_object.parent.utm_building
            return active_object.parent, building
    
    building = active_object.utm_building
    return active_object, building


def _is_utm_building(obj):
    if obj is None:
        return False
    building = getattr(obj, "utm_building", None)
    if building is None:
        return False
    return bool(getattr(building, "is_utm_building", False))


def _resolver_floor(building):
    floors = building.floors
    active_floor_index = building.active_floor_index
    active_floor = floors[active_floor_index]
    return floors, active_floor_index, active_floor


def _resolve_curve(floor):
    curves = floor.curves
    active_curve_index = curves.active_curve_index
    active_curve = curves[active_curve_index]
    return curves, active_curve_index, active_curve


def _resolve_segment(curve):
    segemnts = curve.segments
    active_segment_index = curve.active_segment_index
    active_segment = curve[active_segment_index]
    return segemnts, active_segment_index, active_segment


def _resolve_curve(curve, element_type):
    elements_group = getattr(curve, element_type)
    active_element_index = elements_group.active_element_index
    active_element = elements_group[active_element_index]
    return elements_group, active_element_index, active_element