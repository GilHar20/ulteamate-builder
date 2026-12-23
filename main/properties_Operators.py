'''
Operators for editing the building structure: floors, curves, segments and elements.
Add, remove, reorder, copy, link, select, and the settings dialogs (single and batch).
The helper functions at the top are shared between these operators.
'''


import bpy
from . import operators
from ..utilities import find_node_group, gn_sockets, resolve_building_object as resolve



# ----------------
# Helper functions
# ----------------

def _pick_mesh_object(wm):
    selected = wm.utmbuilder_select_object
    if selected is None:
        return None, None
    if selected.type != "MESH":
        wm.utmbuilder_select_object = None
        return None, "Invalid element! Only mesh objects can be added"
    return selected, None


def _pick_curve_object(wm, base_object):
    curve_obj = wm.utmbuilder_select_object
    if curve_obj is None:
        return None, None
    if curve_obj.type != "CURVE":
        wm.utmbuilder_select_object = None
        return None, "Invalid element! Only curve objects can be assigned"

    curve_data = curve_obj.data
    if len(curve_data.splines) == 0:
        return None, "Curve data has no splines!"

    for spline in curve_data.splines:
        if spline.type == "BEZIER":
            count = len(spline.bezier_points)
        else:
            count = len(spline.points)
        if count <= 1:
            return None, "Curve data has no control points!"

    if curve_obj.parent and curve_obj.parent is not base_object:
        return None, "Curve already assigned to a different building!"
    return curve_obj, None


def _parent_curve_to_building(curve_obj, base_object, *, parent=True):
    if curve_obj is None:
        return
    mw = curve_obj.matrix_world.copy()
    curve_obj.parent = base_object if parent else None
    curve_obj.matrix_world = mw


def _renumber_floors(building, floors):
    for floor_index, floor in enumerate(floors):
        floor.ID = floor_index
        next_collection = floors[floor_index + 1].curves_collection if floor_index < len(floors) - 1 else None
        if next_collection is not None:
            next_collection.name += "temp"
        if floor.curves_collection is not None:
            floor.curves_collection.name = building.name + "_Floor" + str(floor.ID)
    operators._update_linked_IDs(floors)


def _create_floor_curves_collection(building, floor, floor_id=None):
    if floor_id is None:
        floor_id = floor.ID
    floor.curves_collection = bpy.data.collections.new(
        building.name + "_Floor_" + str(floor_id) + "_Curves",
    )
    floor.curves_collection.color_tag = building.floors_collection.color_tag
    building.floors_collection.children.link(floor.curves_collection)
    return floor.curves_collection


def _link_curve_to_floor_collection(curve_obj, floor):
    for collection in curve_obj.users_collection:
        collection.objects.unlink(curve_obj)
    if curve_obj.name not in floor.curves_collection.objects:
        floor.curves_collection.objects.link(curve_obj)


def _unlink_curve_from_floor_collection(curve_obj, floor, scene_collection):
    if floor.curves_collection is not None and curve_obj.name in floor.curves_collection.objects:
        floor.curves_collection.objects.unlink(curve_obj)
    if curve_obj.name not in scene_collection.objects:
        scene_collection.objects.link(curve_obj)


def _select_curve_object(context, curve_obj):
    if curve_obj is None:
        return "Curve row has no curve object"
    if not resolve._is_selectable(context, curve_obj):
        return "Curve is hidden or excluded from the view layer"

    if context.mode == 'EDIT_CURVE':
        bpy.ops.object.mode_set(mode = 'OBJECT')
        for obj in context.selected_objects:
            obj.select_set(False)
        context.view_layer.objects.active = curve_obj
        curve_obj.select_set(True)
        bpy.ops.object.mode_set(mode = 'EDIT')

    elif context.mode == 'OBJECT':
        for obj in context.selected_objects:
            obj.select_set(False)
        context.view_layer.objects.active = curve_obj
        curve_obj.select_set(True)
    return None


def _copy_all_curves_between_floors(source_floor, dest_floor):
    if len(source_floor.curves) == 0:
        return False
    same_floor = source_floor is dest_floor
    for source_index in range(len(source_floor.curves)):
        _copy_curve_to_floor(source_floor, source_index, dest_floor, same_floor=same_floor)
    return True


def _copy_curve_to_floor(source_floor, source_index, dest_floor, *, same_floor=False):
    obj = source_floor.curves[source_index].curve_object
    new_obj = obj.copy()
    new_obj.data = obj.data.copy()

    if same_floor:
        z_diff = 0.0
    else:
        z_diff = dest_floor.start_height - obj.location.z
    new_obj.location.z += z_diff

    # curves.add() can relocate memory: get source_curve only after it
    new_curve = dest_floor.curves.add()
    source_curve = source_floor.curves[source_index]
    new_curve.curve_object = new_obj
    _match_curve(source_curve, new_curve)

    dest_floor.curves_collection.objects.link(new_obj)
    _copy_elements_between_curves(source_curve, new_curve, "main_elements")
    _copy_elements_between_curves(source_curve, new_curve, "corner_elements")
    _copy_segments_between_curves(source_curve, new_curve)
    return new_curve


def _match_curve(source_curve, dest_curve):
    dest_curve.main_inset = source_curve.main_inset
    dest_curve.floor_inset = source_curve.floor_inset
    dest_curve.ceiling_inset = source_curve.ceiling_inset
    dest_curve.height = source_curve.height
    dest_curve.floor_ceiling = source_curve.floor_ceiling
    dest_curve.thickness = source_curve.thickness
    dest_curve.direction_bottom = source_curve.direction_bottom
    dest_curve.direction_top = source_curve.direction_top
    dest_curve.top_material = source_curve.top_material
    dest_curve.sides_material = source_curve.sides_material
    dest_curve.bottom_material = source_curve.bottom_material
    return


def _match_segments(original_segment, current_segment):
    current_segment.spline_ID = original_segment.spline_ID
    current_segment.is_split = original_segment.is_split
    current_segment.spline_factor = original_segment.spline_factor
    current_segment.fit_method = original_segment.fit_method
    current_segment.fixed_number = original_segment.fixed_number
    current_segment.select_method = original_segment.select_method
    current_segment.select_per_segment = original_segment.select_per_segment
    current_segment.sequence_offset = original_segment.sequence_offset
    current_segment.random_index = original_segment.random_index
    current_segment.element_index = original_segment.element_index
    return


def _copy_segments_between_curves(source_curve, dest_curve):
    for segment in source_curve.segments:
        new_segment = dest_curve.segments.add()
        _match_segments(segment, new_segment)
    return


def _match_element(original_element, current_element, host_curve_object):
    current_element.object = original_element.object
    current_element.element_type = original_element.element_type
    current_element.host_curve = host_curve_object
    current_element.is_empty = original_element.is_empty
    current_element.empty_bounds = original_element.empty_bounds
    current_element.correct_uv = original_element.correct_uv
    current_element.up_stretched = original_element.up_stretched
    if current_element.object:
        current_element.object.update_tag()
    return


def _copy_elements_between_curves(source_curve, dest_curve, element_type):
    elements = getattr(source_curve, element_type)
    new_elements = getattr(dest_curve, element_type)
    if len(elements.objects) == 0:
        return
    for obj in elements.objects:
        new_obj = new_elements.objects.add()
        _match_element(obj, new_obj, dest_curve.curve_object)
    return



# --------------------------
# Operators: Floor Operators
# --------------------------

class UTMBUILDER_OT_add_floor(bpy.types.Operator):
    bl_idname = "utmbuilder.add_floor"
    bl_label = "Add Floor"
    bl_description = "Add floor to the list right after the active one"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        if building.floors_collection is None:
            self.report({"ERROR"}, "Floors collection not found")
            return {"CANCELLED"}

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            new_floor = building.floors.add()
            new_floor.ID = 0
            _create_floor_curves_collection(building, new_floor)
            return{"FINISHED"}

        floors, active_floor_index, _ = resolve_floor

        floors.add()
        floors.move(len(floors) - 1, active_floor_index + 1)
        building.active_floor_index = active_floor_index + 1
        active_floor_index = building.active_floor_index
        new_floor = floors[active_floor_index]

        new_floor.ID = active_floor_index
        if new_floor.ID > 0:
            previuos_floor = floors[active_floor_index - 1]
            new_floor.start_height = previuos_floor.maximum_height
        
        _create_floor_curves_collection(building, new_floor)

        if len(floors) <= 2:
            return{"FINISHED"}

        _renumber_floors(building, floors)

        return {"FINISHED"}


class UTMBUILDER_OT_remove_floor(bpy.types.Operator):
    bl_idname = "utmbuilder.remove_floor"
    bl_label = "Remove Active Floor"
    bl_description = "Delete the active floor"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    new_source_floor : bpy.props.BoolProperty(default = False, options = {'SKIP_SAVE'})

    def _clear_floor_curves(self, context, building, floor):
        if floor.curves_collection is None:
            return
        for curve_obj in list(floor.curves_collection.objects):
            if curve_obj.name not in building.building_collection.objects:
                building.building_collection.objects.link(curve_obj)
            floor.curves_collection.objects.unlink(curve_obj)
            _parent_curve_to_building(curve_obj, None, parent=False)
        return
    
    def _new_source_floor(self, context, building, floors, active_floor, matching_floors):
        new_source = matching_floors[0]
        matching_floors.pop(0)
        new_source_index = next(i for i, floor in enumerate(floors) if floor == new_source)

        result = bpy.ops.utmbuilder.copy_floor(floor_index = new_source_index, mode = "REALIZE")
        if 'FINISHED' not in result:
            return False

        for floor in matching_floors:
            link_modifier = gn_sockets.link_floor_modifier(floor.instance_object)
            gn_sockets._set_socket_value(link_modifier, "curves_collection", new_source.curves_collection)

        self._clear_floor_curves(context, building, active_floor)

        return True

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        base_object, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"WARNING"}, "No floors to remove")
            building.active_floor_index = 0
            return {"CANCELLED"}

        floors, active_floor_index, active_floor = resolve_floor

        linked_floors = [floor for floor in floors if floor.is_linked == True]
        matching_floors = [floor for floor in linked_floors if floor.linked_ID == active_floor.ID]

        if not active_floor.is_linked and building.building_collection is None:
            self.report({"ERROR"}, "Building collection not found")
            return {"CANCELLED"}
        
        if active_floor.is_linked == True:
            if active_floor.instance_object is not None:
                bpy.data.objects.remove(active_floor.instance_object, do_unlink=True)

        elif len(matching_floors) > 0:
            if not self.new_source_floor:
                self.report({"WARNING"}, "Floor is a source for linked floors. Floor not removed")
                return {"CANCELLED"}
            if not self._new_source_floor(context, building, floors, active_floor, matching_floors):
                self.report({"ERROR"}, "Could not make a linked floor the new source. Floor not removed")
                return {"CANCELLED"}

        else:
            self._clear_floor_curves(context, building, active_floor)

        if active_floor.curves_collection is not None:
            bpy.data.collections.remove(active_floor.curves_collection)
        floors.remove(active_floor_index)

        building.active_floor_index = min(active_floor_index, max(0, len(floors) - 1))

        _renumber_floors(building, floors)

        context.view_layer.objects.active = base_object
        bpy.ops.utmbuilder.evaluate_building()

        return {"FINISHED"}
    
    def invoke(self, context, event):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"FINISHED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            return {"FINISHED"}
        floors, active_floor_index, active_floor = resolve_floor

        if active_floor.is_linked:
            return self.execute(context)

        linked_floors = [floor for floor in floors if floor.is_linked == True]
        matching_floors = [floor for floor in linked_floors if floor.linked_ID == active_floor.ID]
        if len(matching_floors) > 0:
            title = "Floor is a source for linked floors!"
            return context.window_manager.invoke_props_dialog(self, title = title, width = 400)

        else:
            return self.execute(context)

    def draw(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            return
        _, _, floor = resolve_floor

        layout = self.layout
        collection_name = floor.curves_collection.name if floor.curves_collection is not None else "(collection not found)"
        layout.label(text = "Floor " + str(floor.ID) + " " + collection_name + " is a source for linked floors!", icon = 'INFO')
        layout.label(text = "You may choose to make the nearest linked floor the new source")
        layout.label(text = "Toggle on the button bellow and press ok")
        layout.label(text = "Otherwaise, press cancel to abort")
        layout.prop(self, "new_source_floor", toggle = True)


class UTMBUILDER_OT_reorder_floor(bpy.types.Operator):
    bl_idname = "utmbuilder.reorder_floor"
    bl_label = "Reorder Floor"
    bl_description = "Move the floor up or down the list (True for down the list, false for up)"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    floor_index : bpy.props.IntProperty(options = {"HIDDEN"})
    mode : bpy.props.EnumProperty(
        name = "Mode",
        description = "Move the floor up or down in the list",
        items = [
            ('UP', "Up", "Move one row up in the list (next index)", 0),
            ('DOWN', "Down", "Move one row down in the list (prior index)", 1),
        ],
        default = 'DOWN',
    )

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building, self.floor_index)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No valid floor selected")
            return {"CANCELLED"}
        floors, _, floor = resolve_floor

        if self.floor_index == 0 and self.mode == 'DOWN':
            self.report({"INFO"}, "Floor is the first item in the list")
            return{"CANCELLED"}

        if self.floor_index == len(floors) - 1 and self.mode == 'UP':
            self.report({"INFO"}, "Floor is the last item in the list")
            return{"CANCELLED"}

        neighbor_index = self.floor_index + 1 if self.mode == 'UP' else self.floor_index - 1
        if floor.curves_collection is None or floors[neighbor_index].curves_collection is None:
            self.report({"ERROR"}, "Floor's curves collection not found")
            return {"CANCELLED"}

        neighbor = floors[neighbor_index]
        if self.mode == 'UP' and neighbor.is_linked and neighbor.linked_ID == floor.ID:
            self.report({"ERROR"}, "Source floor cannot be higher in the list than its linked floor")
            return {"CANCELLED"}

        elif self.mode == 'UP':
            floors.move(self.floor_index, self.floor_index + 1)
            moved_floor = floors[self.floor_index + 1]
            pushed_floor = floors[self.floor_index]
            moved_floor.ID += 1
            moved_floor.curves_collection.name = building.name + "_Floor" + str(moved_floor.ID)
            pushed_floor.ID -= 1
            pushed_floor.curves_collection.name = building.name + "_Floor" + str(pushed_floor.ID)
            building.active_floor_index = self.floor_index + 1
            building.active_floor_index = min(building.active_floor_index, max(0, len(building.floors) - 1))

        elif floor.is_linked and floor.ID -1 == floor.linked_ID:
            self.report({"ERROR"}, "Linked floor cannot be lower in the list than its source floor")
            return{"CANCELLED"}        
        else:
            floors.move(self.floor_index, self.floor_index - 1)
            moved_floor = floors[self.floor_index - 1]
            pushed_floor = floors[self.floor_index]
            moved_floor.ID -= 1
            moved_floor.curves_collection.name = building.name + "_Floor" + str(moved_floor.ID)
            pushed_floor.ID += 1
            pushed_floor.curves_collection.name = building.name + "_Floor" + str(pushed_floor.ID)
            building.active_floor_index = self.floor_index - 1
            building.active_floor_index = min(building.active_floor_index, max(0, len(building.floors) - 1))

        _renumber_floors(building, floors)
        bpy.ops.utmbuilder.stack_curve_object(mode='ALLFLOORS')

        return {"FINISHED"}


class UTMBUILDER_OT_select_floor_curves(bpy.types.Operator):
    bl_idname = "utmbuilder.select_floor_curves"
    bl_label = "Select Floor Curve"
    bl_description = "Select the curve object assigned to the floor"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    floor_index : bpy.props.IntProperty(default = -1, options = {"HIDDEN"})

    def _select_set(self, context, curve_objects):
        context.view_layer.objects.active = curve_objects[0].curve_object
        for curve in curve_objects:
            curve.curve_object.select_set(True)
        return

    def execute(self, context):
        if context.mode == 'EDIT_MESH':
            self.report({'WARNING'}, "Cannot select curve while in mesh edit mode")
            return {"CANCELLED"}
        
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        floor_index = None if self.floor_index == -1 else self.floor_index
        resolve_floor = resolve._resolve_floor(building, floor_index)
        if resolve_floor[0] is None:
            self.report({"INFO"}, "No valid floor selected")
            return {"CANCELLED"}
        floors, active_floor_index, floor = resolve_floor

        if floor.is_linked == True:
            if floor.instance_object is None:
                self.report({"ERROR"}, "Linked floor has no instance object")
                return {"CANCELLED"}
            all_curves_collections = [floor.curves_collection for floor in floors]
            link_modifier = gn_sockets.link_floor_modifier(floor.instance_object)
            curves_collection = gn_sockets._get_socket_value(link_modifier, "curves_collection")
            try:
                matching_index = all_curves_collections.index(curves_collection)
            except ValueError:
                self.report({"ERROR"}, "Could not find source floor for linked floor")
                return {"CANCELLED"}
            floor = floors[matching_index]
            curves = floor.curves
            curve_objects = [curve for curve in curves if curve.curve_object is not None and resolve._is_selectable(context, curve.curve_object)]
            if len(curve_objects) == 0:
                self.report({'INFO'}, "Source floor has no visible curve objects")
                return {"CANCELLED"}
            bpy.ops.object.select_all(action = 'DESELECT')
            self._select_set(context, curve_objects)
            self.report({"INFO"}, "Floor is linked. Selected the curves of the source floor")
            return{"FINISHED"}

        curves = floor.curves
        curve_objects = [curve for curve in curves if curve.curve_object is not None and resolve._is_selectable(context, curve.curve_object)]

        if len(curve_objects) == 0:
            self.report({'INFO'}, "No visible curve objects on this floor")
            return{"CANCELLED"}
            
        elif context.mode == 'EDIT_CURVE':
            bpy.ops.object.mode_set(mode = 'OBJECT')
            bpy.ops.object.select_all(action = 'DESELECT')
            self._select_set(context, curve_objects)
            bpy.ops.object.mode_set(mode = 'EDIT')

        elif context.mode == 'OBJECT':
            bpy.ops.object.select_all(action = 'DESELECT')
            self._select_set(context, curve_objects)

        building.active_floor_index = active_floor_index
        return{"FINISHED"}


class UTMBUILDER_OT_link_floor(bpy.types.Operator):
    bl_idname = "utmbuilder.link_floor"
    bl_label = "Link Floor"
    bl_description = "Create a new floor entry with all settings linked to the original"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}    

     
    def execute(self, context):      
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        base_object, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        floors, active_floor_index, source_floor = resolve_floor

        source_index = active_floor_index
        if source_floor.is_linked == True:
            linked_ID = source_floor.linked_ID
            if linked_ID < 0 or linked_ID >= len(floors):
                self.report({"ERROR"}, "Invalid linked floor reference")
                return {"CANCELLED"}
            source_index = linked_ID

        curve_attributes_gn = find_node_group.link_gn_from_library("UTM.Builder_LinkFloor_GN")
        if curve_attributes_gn[0] == None:
            self.report({"ERROR"}, curve_attributes_gn[1])
            return{"CANCELLED"}

        if building.floors_collection is None:
            self.report({"ERROR"}, "Floors collection not found")
            return {"CANCELLED"}

        # floors.add() can relocate memory. source_floor assigned again after the add()
        floors.add()
        source_floor = floors[source_index]
        source_ID = source_floor.ID
        new_floor = floors[len(floors) - 1]
        new_floor.ID = active_floor_index + 1
        new_floor.is_linked = True
        new_floor.linked_ID = source_ID
        new_floor.start_height = source_floor.start_height
        new_floor.total_height = source_floor.total_height
        new_floor.array = source_floor.array
        
        instance_empty = bpy.data.objects.new(f"{building.name}_Floor{new_floor.ID}", None)
        instance_empty.lock_location = (True,True,True)
        instance_empty.lock_rotation = (True,True,True)
        instance_empty.lock_scale = (True,True,True)

        _create_floor_curves_collection(building, new_floor)
        new_floor.curves_collection.objects.link(instance_empty)

        mw = instance_empty.matrix_world.copy()
        instance_empty.parent = base_object
        instance_empty.matrix_world = mw

        curve_attributes = instance_empty.modifiers.new(name = "UTM.Builder_LinkFloor_GN", type = "NODES")
        curve_attributes.node_group = curve_attributes_gn[0]
        gn_sockets._set_socket_value(curve_attributes, "curves_collection", source_floor.curves_collection)
        curve_attributes.show_expanded = False
        new_floor.instance_object = instance_empty

        # new_floor and source_floor may point to other floors after the move: do not use them below
        floors.move(len(floors) - 1, active_floor_index + 1)
        building.active_floor_index = active_floor_index + 1

        active_floor = floors[building.active_floor_index]
        gn_sockets._set_socket_value(curve_attributes, "floor_visibility", active_floor.floor_visibility)

        _renumber_floors(building, floors)
        bpy.ops.utmbuilder.stack_curve_object(mode='ALLFLOORS')
        #operators._calculate_floors_start_height(context, floors, False)
        #bpy.ops.utmbuilder.evaluate_building()

        massage = "Created link fron floor " + str(source_ID)
        if source_index != active_floor_index:
            massage = "Selected floor is already linked! Created link from the original floor: #" + str(source_ID)
        self.report({"INFO"}, massage)

        return{"FINISHED"}


class UTMBUILDER_OT_copy_floor(bpy.types.Operator):
    bl_idname = "utmbuilder.copy_floor"
    bl_label = "Copy Floor"
    bl_description = "Copy the floor with all its settings"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}    

    
    floor_index : bpy.props.IntProperty(options = {"HIDDEN"})
    mode : bpy.props.EnumProperty(
        items = [
            ('COPY', "Copy", "Copy the floor with all its settings", 0),
            ('SPLIT', "Split", "Split the floor into two separate floors", 1),
            ('REALIZE', "Realize", "Make the floor a real flooR", 2),
        ]
    )
    level_index : bpy.props.IntProperty(options = {"HIDDEN"})

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        if building.floors_collection is None:
            self.report({"WARNING"}, "Floors collection not found")
            return {"CANCELLED"}

        resolve_floor = resolve._resolve_floor(building, self.floor_index)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No valid floor selected")
            return {"CANCELLED"}
        floors, _, current_floor = resolve_floor

        if self.mode == 'REALIZE':
            instance_object = current_floor.instance_object
            if instance_object is None:
                self.report({"ERROR"}, "Linked floor has no valid instance collection")
                return {"CANCELLED"}

            link_modifier = gn_sockets.link_floor_modifier(instance_object)
            source_collection = gn_sockets._get_socket_value(link_modifier, "curves_collection")
            curves_collections = [floor.curves_collection for floor in floors]
            try:
                matching_index = curves_collections.index(source_collection)
            except ValueError:
                self.report({"ERROR"}, "Could not find source floor collection")
                return {"CANCELLED"}
            source_floor = floors[matching_index]

            if source_floor is None:
                self.report({"ERROR"}, "Could not find source floor for this instance")
                return {"CANCELLED"}

            current_floor.is_linked = False
            current_floor.linked_ID = -1
            current_floor.curves.clear()
            bpy.data.objects.remove(instance_object, do_unlink=True)
            if not _copy_all_curves_between_floors(source_floor, current_floor):
                self.report({"INFO"}, "Floor has no curves to copy")

        else:
            floors.add()
            floors.move(len(floors) - 1, self.floor_index + 1)
            building.active_floor_index = self.floor_index + 1
            current_floor = floors[self.floor_index]
            new_floor = floors[self.floor_index + 1]

            new_floor.ID = building.active_floor_index
            new_floor.curves_collection = bpy.data.collections.new(building.name + "_Floor" + str(new_floor.ID))
            new_floor.curves_collection.color_tag = building.floors_collection.color_tag
            building.floors_collection.children.link(new_floor.curves_collection)

            new_floor.floor_visibility = current_floor.floor_visibility
            new_floor.total_height = current_floor.total_height
            new_floor.start_height = current_floor.start_height + current_floor.total_height

        if self.mode == 'COPY':
            new_floor.array = current_floor.array
            if not _copy_all_curves_between_floors(current_floor, new_floor):
                self.report({"INFO"}, "Floor has no curves to copy")

        elif self.mode == 'SPLIT':
            new_floor.array = current_floor.array - self.level_index - 1
            current_floor.array = self.level_index + 1
            if not _copy_all_curves_between_floors(current_floor, new_floor):
                self.report({"INFO"}, "Floor has no curves to copy")

        _renumber_floors(building, floors)

        bpy.ops.utmbuilder.evaluate_building()
        
        return{"FINISHED"}


class UTMBUILDER_OT_floor_settings(bpy.types.Operator):
    bl_idname = "utmbuilder.floor_settings"
    bl_label = "Floor Settings"
    bl_description = "Edit the settings of the active floor"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}    


    floor_index : bpy.props.IntProperty(options = {"HIDDEN"})

    def execute(self, context):
        '''This executes NOTHING. Sole purpose of this operator is to expose the active floor's properties in a pop-up dialog :)'''
        return{"FINISHED"}

    def invoke(self, context, event):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"FINISHED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building, self.floor_index)
        if resolve_floor[0] is None:
            self.report({"WARNING"}, "No valid floor selected")
            return {"CANCELLED"}
        _, _, floor = resolve_floor

        title = building.name + ", Floor " + str(floor.ID)
        return context.window_manager.invoke_props_dialog(self, title = title)

    def draw(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building, self.floor_index)
        if resolve_floor[0] is None:
            return
        _, _, floor = resolve_floor

        layout = self.layout
        property_column = layout.column(align = True)
        property_column.prop(floor, "curves_collection", text = "", icon = 'OUTLINER_COLLECTION')
        property_column.prop(floor, "array", text = "Number of Levels")



# ------------------------------
# Operators: Curves Operators
# ------------------------------

class UTMBUILDER_OT_add_curve_object(bpy.types.Operator):
    bl_idname = "utmbuilder.add_curve_object"
    bl_label = "Add Curve"
    bl_description = "Add a curve object to the active floor"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    mode : bpy.props.EnumProperty(
        items = [
            ('CREATE', "Create", "create new curve object", 0),
            ('SELECT', "Select", "Select existing curve object", 1),
        ],
        default = 'CREATE'
    )
    name : bpy.props.StringProperty(name = "Name", default = "", options = {"HIDDEN"})

    def _create_curve(self, context, base_object, floor):
        bpy.ops.curve.primitive_bezier_circle_add(enter_editmode = False, align = 'WORLD', location = base_object.location, scale = (1, 1, 1))
        bpy.ops.transform.resize(value = (10.0, 10.0, 10.0), orient_type = 'GLOBAL')
        bpy.ops.object.transform_apply(location = False, rotation = False, scale = True)
        curve_obj = context.view_layer.objects.active
        curve_obj.name = self.name
        self.name = ""
        return curve_obj
    
    def _select_curve(self, context, base_object):
        wm = context.window_manager
        curve_obj, error = _pick_curve_object(wm, base_object)
        if error:
            return error
        return curve_obj

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        base_object, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        floors, active_floor_index, floor = resolve_floor
        if floor.curves_collection is None:
            self.report({"ERROR"}, "Floor's curves collection not found")
            return {"CANCELLED"}
        if not resolve._is_in_view_layer(context, floor.curves_collection):
            self.report({"ERROR"}, "Floor collection is excluded from the view layer")
            return {"CANCELLED"}

        wm = context.window_manager    
        if self.mode == 'CREATE':
            curve_obj = self._create_curve(context, base_object, floor)
        else:
            curve_obj = self._select_curve(context, base_object)

        if isinstance(curve_obj, str):
            self.report({"ERROR"}, curve_obj)
            return {"CANCELLED"}
        if curve_obj is None:
            self.report({"ERROR"}, "No object provided, Element not added")
            return {"CANCELLED"}

        curves = floor.curves
        active_curve_index = floor.active_curve_index

        _parent_curve_to_building(curve_obj, base_object, parent=True)
        curve_obj.location = (0.0, 0.0, floor.start_height)
        curve_obj.rotation_euler[2] = 0.0

        _link_curve_to_floor_collection(curve_obj, floor)

        new_curve = curves.add()
        new_curve.curve_object = curve_obj
        if len(curves) > 1:
            heighest = max(curve.height for curve in curves)
            new_curve.height = heighest
        if len(curves) <= 1:
            new_curve.ID = active_curve_index + 1
        elif active_curve_index <= len(curves) - 1:
            curves.move(len(curves) - 1, floor.active_curve_index + 1)
        floor.active_curve_index = min(active_curve_index, max(0, len(curves) - 1))
        
        bpy.ops.utmbuilder.evaluate_building()
        wm.utmbuilder_select_object = None
        context.view_layer.objects.active = curve_obj
        if self.mode == 'CREATE':
            if resolve._is_selectable(context, curve_obj):
                bpy.ops.object.mode_set(mode = 'EDIT')
            else:
                self.report({"WARNING"}, "Curve added, but the floor collection is hidden. Staying in Object Mode")

        return {"FINISHED"}

    def invoke(self, context, event):
        self.name = ""
        title = "Add Curve Object"
        return context.window_manager.invoke_props_dialog(self, title = title)
    
    def draw(self, context):
        layout = self.layout
        layout.prop(self, "mode", expand = True)
        if self.mode == 'CREATE':
            layout.prop(self, "name", text = "", placeholder = "Curve Object's Name", icon = 'FILE_FONT')
        else:
            layout.prop(context.window_manager, "utmbuilder_select_object", text = "", placeholder = "Curve Object")


class UTMBUILDER_OT_remove_curve_object(bpy.types.Operator):
    bl_idname = "utmbuilder.remove_curve_object"
    bl_label = "Remove Curve"
    bl_description = "Remove a curve object from the active floor"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        base_object, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, floor = resolve_floor

        resolve_curve = resolve._resolve_curve(floor)
        if resolve_curve[0] is None:
            self.report({"WARNING"}, "No curve rows to remove")
            floor.active_curve_index = 0
            return {"CANCELLED"}
        curves, active_curve_index, active_curve = resolve_curve
        curve_obj = active_curve.curve_object

        if curve_obj is None:
            self.report({"WARNING"}, "No curve object to remove. Deleting empty curve")
            curves.remove(floor.active_curve_index)
            floor.active_curve_index = min(active_curve_index, max(0, len(curves) - 1))
            return {"FINISHED"}

        curve_obj.modifiers.clear()

        _unlink_curve_from_floor_collection(curve_obj, floor, context.scene.collection)
        _parent_curve_to_building(curve_obj, base_object, parent=False)

        curves.remove(floor.active_curve_index)
        floor.active_curve_index = min(active_curve_index, max(0, len(curves) - 1))

        context.view_layer.objects.active = building.id_data
        bpy.ops.utmbuilder.evaluate_building()
        context.view_layer.objects.active = curve_obj

        return {"FINISHED"}
    

class UTMBUILDER_OT_replace_curve_object(bpy.types.Operator):
    bl_idname = "utmbuilder.replace_curve_object"
    bl_label = "Replace Curve"
    bl_description = "Replace the active curve object"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    curve_index : bpy.props.IntProperty(options = {"HIDDEN"})

    def execute(self, context):
        wm = context.window_manager
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        base_object, building = resolved

        element, error = _pick_curve_object(wm, base_object)
        if error:
            self.report({"WARNING"}, error)
            return {"CANCELLED"}
        if element is None:
            self.report({"WARNING"}, "No object provided, Element not added")
            wm.utmbuilder_select_object = None
            return {"CANCELLED"}

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, floor = resolve_floor
        if floor.curves_collection is None:
            self.report({"ERROR"}, "Floor's curves collection not found")
            return {"CANCELLED"}

        resolve_curve = resolve._resolve_curve(floor, self.curve_index)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No valid curve selected")
            return {"CANCELLED"}
        _, _, curve = resolve_curve
        curve_obj = curve.curve_object
        if curve_obj is None:
            self.report({"ERROR"}, "Curve row has no curve object")
            return {"CANCELLED"}
        if not resolve._is_selectable(context, element):
            self.report({"WARNING"}, "New curve is hidden or excluded from the view layer")
            return {"CANCELLED"}
        if not resolve._is_selectable(context, curve_obj):
            self.report({"WARNING"}, "Current curve is hidden or excluded from the view layer")
            return {"CANCELLED"}

        bpy.ops.object.select_all(action='DESELECT')
        element.select_set(True)
        context.view_layer.objects.active = building.id_data
        bpy.ops.object.parent_no_inverse_set(keep_transform = True)

        bpy.ops.object.select_all(action='DESELECT')
        element.select_set(True)
        context.view_layer.objects.active = curve_obj
        bpy.ops.object.make_links_data(type = 'MODIFIERS')

        _unlink_curve_from_floor_collection(
            curve_obj, floor, context.scene.collection,
        )
        _parent_curve_to_building(curve_obj, base_object, parent=False)
        _link_curve_to_floor_collection(element, floor)

        context.view_layer.objects.active = element
        curve.curve_object = element
        wm.utmbuilder_select_object = None

        return {"FINISHED"}

    def invoke(self, context, event):
        title = "Replace Curve Object"
        return context.window_manager.invoke_props_dialog(self, title = title)
    
    def draw(self, context):
        layout = self.layout
        layout.prop(context.window_manager, "utmbuilder_select_object", text = "Element Object")


class UTMBUILDER_OT_stack_curve_object(bpy.types.Operator):
    bl_idname = "utmbuilder.stack_curve_object"
    bl_label = "Stack Curve Object"
    bl_description = "Set height (location z value)"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    mode : bpy.props.EnumProperty(
        name = "Stacking Mode",
        description = "Select what curves to stack",
        items = [
        ('ALLFLOORS', "Stack All Floors", "Stack all floors", 0),
        ('ALLCURVES', "Stack All Curves", "Stack all curves of all floors", 1),
        ('CURRENTFLOOR', "Current floor curves", "Stack current floor curves", 2),
        ('CURRENTCURVE', "Currnet curve", "Snap current curve down", 3),
        ('CURRENTCURVEUP', "Currnet curve up", "Snap current curve up", 4),
        ('FLATTENFLOOR', "Flatten floor", "Flatten current floor curves", 5),
        ],
        default = 'ALLFLOORS'
    )

    def _set_cruve_location_z(self, context, curve, curves, floor, up: bool = False):
        current_curve = curve.curve_object
        if current_curve is None:
            return

        heights = [floor.start_height]
        for c in curves:
            if c == curve or c.curve_object is None:
                continue
            heights.append(c.curve_object.location.z)
            heights.append(c.curve_object.location.z + c.height)

        snap_heights = {}
        for h in heights:
            for z in (h, h - curve.height):
                snap_heights.setdefault(round(z, 2), z)

        current_z = round(current_curve.location.z, 2)

        if up:
            higher = [k for k in snap_heights if k > current_z]
            if not higher:
                self.report({"INFO"}, "Curve is already the highest in the floor")
                return {"FINISHED"}
            current_curve.location.z = snap_heights[min(higher)]

        elif current_z <= round(floor.start_height, 2):
            self.report({"INFO"}, "Curve is already the lowest in the floor")
            return {"FINISHED"}
        else:
            lower = [k for k in snap_heights if k < current_z]
            if not lower:
                self.report({"INFO"}, "Curve is already the lowest in the floor")
                return {"FINISHED"}
            current_curve.location.z = snap_heights[max(lower)]
        return

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        floors, _, active_floor = resolve_floor

        curves = active_floor.curves
        curves_with_objects = [c for c in curves if c.curve_object is not None]

        if self.mode in ('CURRENTFLOOR', 'CURRENTCURVE', 'CURRENTCURVEUP', 'FLATTENFLOOR') and len(curves_with_objects) == 0:
            self.report({"INFO"}, "No curves on active floor")
            return {"CANCELLED"}

        active_curve = None
        if self.mode in ('CURRENTCURVE', 'CURRENTCURVEUP'):
            resolve_curve = resolve._resolve_curve(active_floor)
            if resolve_curve[0] is None:
                self.report({"INFO"}, "No active curve")
                return {"CANCELLED"}
            _, _, active_curve = resolve_curve

        if self.mode == 'ALLFLOORS':
            operators._calculate_floors_start_height(context, floors, False)
            return {"FINISHED"}

        if self.mode == 'ALLCURVES':
            operators._calculate_floors_start_height(context, floors, True)
            return {"FINISHED"}

        if self.mode == 'CURRENTFLOOR':
            for curve in curves_with_objects:
                self._set_cruve_location_z(context, curve, curves_with_objects, active_floor)
        
        if self.mode == 'CURRENTCURVE':
            self._set_cruve_location_z(context, active_curve, curves_with_objects, active_floor)

        if self.mode == 'CURRENTCURVEUP':
            self._set_cruve_location_z(context, active_curve, curves_with_objects, active_floor, True)

        if self.mode == 'FLATTENFLOOR':
            for curve in curves_with_objects:
                curve.curve_object.location.z = active_floor.start_height

        bottom = min(c.curve_object.location.z for c in curves_with_objects)
        top = max(c.curve_object.location.z + c.height for c in curves_with_objects)
        active_floor.maximum_height = top - bottom
        active_floor.total_height = active_floor.maximum_height * active_floor.array

        return{"FINISHED"}
    
    @classmethod    
    def description(cls, context, properties):
        mode = properties.mode
        description: str = ""

        match mode:
            case 'ALLFLOORS':
                description = "Stack ALL floors to each others height"
            case 'ALLCURVES':
                description = "Stack ALL curve of ALL floor to each others height"
            case 'CURRENTFLOORCURVES':
                description = "Stack ALL curve of CURRENT floor to each others height"
            case 'CURRENTCURVE':
                description = "Snap current active curve to lowest closest height"
            case 'CURRENTCURVEUP':
                description = "Snap current active curve to highest closest height"
            case 'FLATTENFLOOR':
                description = "Set Z position of ALL CURRENT floor curves to the floor start height"

        return description


class UTMBUILDER_OT_select_curves(bpy.types.Operator):
    bl_idname = "utmbuilder.select_curves"
    bl_label = "Select curves"
    bl_description = "Set selected curves"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    mode : bpy.props.EnumProperty(
        name = "Mode",
        description = "Switch between select and deselect",
        items = [
        ('SELECT', "Select", "Select all active curve segment", 0),
        ('DESELECT', "Deselect", "Deselect all active curve segment", 1),
        ],
        default = 'SELECT',
    )

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        action = True if self.mode == 'SELECT' else False
        for curve in active_floor.curves:
            curve.is_selected = action

        select = "Selected" if self.mode == 'SELECT' else "Deselected"
        self.report({"INFO"}, select + " all curves")
        return {"FINISHED"}


class UTMBUILDER_OT_select_curve_object(bpy.types.Operator):
    bl_idname = "utmbuilder.select_curve_object"
    bl_label = "Select Curve Object"
    bl_description = "Select curve object"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    curve_index : bpy.props.IntProperty(default = -1, options = {"HIDDEN"})

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        curve_index = None if self.curve_index == -1 else self.curve_index
        resolve_curve = resolve._resolve_curve(active_floor, curve_index)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No valid curve selected")
            return {"CANCELLED"}
        _, _, curve = resolve_curve

        error = _select_curve_object(context, curve.curve_object)
        if error:
            self.report({"WARNING"}, error)
            return {"CANCELLED"}
        return {"FINISHED"}


class UTMBUILDER_OT_copy_curve(bpy.types.Operator):
    bl_idname = "utmbuilder.copy_curve"
    bl_label = "Copy Curve"
    bl_description = "Duplicate the curve and its segments and elements on the active floor"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    curve_index : bpy.props.IntProperty(default = -1, options = {"HIDDEN"})

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor
        if active_floor.curves_collection is None:
            self.report({"ERROR"}, "Floor's curves collection not found")
            return {"CANCELLED"}
        curves = active_floor.curves

        if self.curve_index < 0 or self.curve_index >= len(curves):
            self.report({"ERROR"}, "Invalid curve index")
            return {"CANCELLED"}

        source_curve = curves[self.curve_index]
        if source_curve.curve_object is None:
            self.report({"ERROR"}, "Curve has no object to copy")
            return {"CANCELLED"}

        _copy_curve_to_floor(active_floor, self.curve_index, active_floor, same_floor=True)
        insert_at = self.curve_index + 1
        curves.move(len(curves) - 1, insert_at)
        active_floor.active_curve_index = insert_at

        bpy.ops.utmbuilder.evaluate_building()
        self.report({"INFO"}, "Copied curve")
        return {"FINISHED"}

    
class UTMBUILDER_OT_curve_settings(bpy.types.Operator):
    bl_idname = "utmbuilder.curve_settings"
    bl_label = "Curve Settings"
    bl_description = "Set curve properties"
    bl_options = {'UNDO', 'INTERNAL'}


    curve_index : bpy.props.IntProperty(default = -1, options = {"HIDDEN"})
    mode : bpy.props.EnumProperty(
        items = [
        ('SINGLE', "Single", "Change single segment settings based on self.segment_ID", 0),
        ('BATCH', "Batch", "Change all selected segments settings from self.segment_ID", 1),
        ],
        default = 'SINGLE',
    )

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        if self.curve_index < 0 or self.curve_index >= len(active_floor.curves):
            self.report({"ERROR"}, "Invalid curve index")
            return {"CANCELLED"}

        if self.mode == 'SINGLE':
            self.curve_index = -1
            self.report({"INFO"}, "Updated single curve settings")
            return {"FINISHED"}

        curves = active_floor.curves
        selected_curves = [curve for curve in curves if curve.is_selected]
        if len(selected_curves) == 0:
            self.report({"INFO"}, "No selected curves")
            return {"FINISHED"}
        if getattr(self, "_before", None) is None:
            self.report({"WARNING"}, "Batch settings can only be run from the ULTEAMMATE UI")
            return {"CANCELLED"}
        original_curve = selected_curves.pop(0)
        for curve in selected_curves:
            curve.main_inset = original_curve.main_inset if self._before['main_inset'] != original_curve.main_inset else curve.main_inset
            curve.height = original_curve.height if self._before['height'] != original_curve.height else curve.height
            curve.floor_ceiling = original_curve.floor_ceiling if self._before['floor_ceiling'] != original_curve.floor_ceiling else curve.floor_ceiling
            curve.floor_inset = original_curve.floor_inset if self._before['floor_inset'] != original_curve.floor_inset else curve.floor_inset
            curve.ceiling_inset = original_curve.ceiling_inset if self._before['ceiling_inset'] != original_curve.ceiling_inset else curve.ceiling_inset
            curve.thickness = original_curve.thickness if self._before['thickness'] != original_curve.thickness else curve.thickness
            curve.direction_bottom = original_curve.direction_bottom if self._before['direction_bottom'] != original_curve.direction_bottom else curve.direction_bottom
            curve.direction_top = original_curve.direction_top if self._before['direction_top'] != original_curve.direction_top else curve.direction_top
            curve.top_material = original_curve.top_material if self._before['top_material'] != original_curve.top_material else curve.top_material
            curve.sides_material = original_curve.sides_material if self._before['sides_material'] != original_curve.sides_material else curve.sides_material
            curve.bottom_material = original_curve.bottom_material if self._before['bottom_material'] != original_curve.bottom_material else curve.bottom_material
        self.curve_index = -1

        self.report({"INFO"}, "Updated settings to selected curves")
        return {"FINISHED"}

    def invoke(self, context, event):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"FINISHED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            return {"FINISHED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor, self.curve_index)
        if resolve_curve[0] is None:
            self.report({"WARNING"}, "No valid curve selected")
            return {"CANCELLED"}
        _, _, curve = resolve_curve

        if self.mode == 'SINGLE':
            curve.is_selected = True
            title = building.name + ", Floor " + str(active_floor.ID) + ", Curve " + str(curve.ID)
            return context.window_manager.invoke_props_dialog(self, title = title)

        selected_curves = [c for c in active_floor.curves if c.is_selected]
        if len(selected_curves) == 0:
            self.report({"INFO"}, "No selected curves")
            return {"FINISHED"}
        curve = selected_curves.pop(0)
        CURVE_ATTRIBUTES_SOCKETS = tuple(k for k in gn_sockets.CURVE_ATTRIBUTES_SOCKETS
                                   if k not in ("floor_visibility", "array", "maximum_height", "ID"))
        self._before = {name: getattr(curve, name) for name in CURVE_ATTRIBUTES_SOCKETS}
        title = building.name + ", Floor " + str(active_floor.ID) + " all selected curves"
        return context.window_manager.invoke_props_dialog(self, title = title)

    def draw(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return 
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            return
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor, self.curve_index)
        if resolve_curve[0] is None:
            return
        _, _, curve = resolve_curve
        if self.mode == 'BATCH':
            selected_curves = [c for c in active_floor.curves if c.is_selected]
            if len(selected_curves) == 0:
                return
            curve = selected_curves[0]

        layout = self.layout

        if curve.curve_object is None:
            layout.label(text = "No curve object assigned", icon = 'ERROR')
            return

        object_column = layout.column()
        object_column.alignment = 'RIGHT'
        object_column.prop(curve.curve_object, "name", text = "Curve object name", icon = "FILE_FONT")

        layout.separator(factor = 4.0, type = 'LINE')
        
        curve_height_column = layout.column(align = True)
        reaching_height = str(round(curve.curve_object.location[2] + curve.height, 2))
        curve_height_column.label(text = "Reaching height: " + reaching_height)
        curve_height_column.prop(curve, "height", text = "Height")
        curve_height_column.prop(curve, "main_inset", text = "Curve Shrink/Expand", )

        layout.separator(factor = 4.0, type = 'LINE')

        floor_ceiling_column = layout.column(align = True)
        floor_ceiling_column.alignment = 'RIGHT'
        floor_ceiling_column.prop(curve, "floor_ceiling", text = "Floor/Ceiling")
        if curve.floor_ceiling != 'NONE':
            floor_ceiling_column.prop(curve, "thickness", text = "Extrude Thickness")
        if curve.floor_ceiling == 'BOTTOM' or curve.floor_ceiling == 'BOTH':
            floor_ceiling_column.prop(curve, "floor_inset", text = "Floor Shrink/Expand")
            floor_ceiling_column.prop(curve, "direction_bottom", text = "Bottom Extrude Offset")
        if curve.floor_ceiling == 'TOP' or curve.floor_ceiling == 'BOTH':
            floor_ceiling_column.prop(curve, "ceiling_inset", text = "Ceiling Shrink/Expand")
            floor_ceiling_column.prop(curve, "direction_top", text = "Top Extrude Offset")

        layout.separator(factor = 4.0, type = 'LINE')

        material_column = layout.column(align = True)
        material_column.alignment = 'RIGHT'
        material_column.prop(curve, "top_material", text = "Top Material", icon = 'MATERIAL')
        material_column.prop(curve, "sides_material", text = "Sides Material", icon = 'MATERIAL')
        material_column.prop(curve, "bottom_material", text = "Bottom Material", icon = 'MATERIAL')



# --------------------------------
# Operators: segments Operators
# --------------------------------

class UTMBUILDER_OT_add_segment(bpy.types.Operator):
    bl_idname = "utmbuilder.add_segment"
    bl_label = "Add Segment to Floor"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No curves")
            return {"CANCELLED"}
        _, active_curve_index, curve = resolve_curve

        segments = curve.segments
        had_segments = len(segments) > 0
        segment_index = curve.active_segment_index
        if had_segments and (segment_index < 0 or segment_index >= len(segments)):
            segment_index = max(0, len(segments) - 1)

        new_segment = curve.segments.add()
        if not had_segments:
            new_segment.curve_ID = active_curve_index
            new_segment.ID = 0
        else:
            curve.segments.move(len(curve.segments) - 1, segment_index + 1)
            curve.active_segment_index = segment_index + 1
            new_segment.curve_ID = active_curve_index
            new_segment.ID = segment_index + 1

        return {"FINISHED"}


class UTMBUILDER_OT_remove_segment(bpy.types.Operator):
    bl_idname = "utmbuilder.remove_segment"
    bl_label = "Remove Active Segment"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No curves")
            return {"CANCELLED"}
        _, _, curve = resolve_curve

        resolve_segment = resolve._resolve_segment(curve)
        if resolve_segment[0] is None:
            self.report({"WARNING"}, "Active curve has no segments")
            return {"CANCELLED"}
        segments, segment_index, _ = resolve_segment

        segments.remove(segment_index)
        curve.active_segment_index = min(segment_index, max(0, len(segments) - 1))
        return {"FINISHED"}
    

class UTMBUILDER_OT_select_segments(bpy.types.Operator):
    bl_idname = "utmbuilder.select_segments"
    bl_label = "Selected segments"
    bl_description = "Set selected segments"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    mode : bpy.props.EnumProperty(
        name = "Mode",
        description = "Switch between select and deselect",
        items = [
        ('SELECT', "Select", "Select all active curve segment", 0),
        ('DESELECT', "Deselect", "Deselect all active curve segment", 1),
        ],
        default = 'SELECT',
    )

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No curves")
            return {"CANCELLED"}
        _, _, active_curve = resolve_curve

        action = True if self.mode == 'SELECT' else False
        for segment in active_curve.segments:
            segment.is_selected = action

        select = "Selected" if self.mode == 'SELECT' else "Deselected"
        self.report({"INFO"}, select + " all segments")
        return {"FINISHED"}


class UTMBUILDER_OT_copy_segment_settings(bpy.types.Operator):
    bl_idname = "utmbuilder.copy_segment_settings"
    bl_label = "Copy segment settings"
    bl_description = "Copy current segment settings to selected segments"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    segment_index : bpy.props.IntProperty(default = -1)
    mode : bpy.props.EnumProperty(
        items = [
        ('PREV', "Previous", "Copy current segment settings to previous segment", 0),
        ('NEXT', "Next", "Copy current segment settings to next segment", 1),
        ],
        default = 'PREV',
    )

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No curves")
            return {"CANCELLED"}
        _, _, active_curve = resolve_curve

        segments = active_curve.segments
        if self.segment_index < 0 or self.segment_index >= len(segments):
            self.report({"ERROR"}, "Invalid segment ID")
            return {"CANCELLED"}

        if self.segment_index == 0 and self.mode == 'PREV':
            self.report({"ERROR"}, "First segment cannot be merged, no previous segment")
            return {"CANCELLED"}
        if self.segment_index >= len(segments) - 1 and self.mode == 'NEXT':
            self.report({"ERROR"}, "Last segment cannot be merged, no next segment")
            return {"CANCELLED"}

        active_segment = segments[self.segment_index]

        title: str = ""
        if self.mode == 'PREV':
            previous_segment = segments[self.segment_index - 1]
            _match_segments(previous_segment, active_segment)
            title = "Merged segment " + str(self.segment_index) + " into segment " + str(self.segment_index - 1)
        if self.mode == 'NEXT':
            next_segment = segments[self.segment_index + 1]
            _match_segments(active_segment, next_segment)
            title = "Merged segment " + str(self.segment_index) + " into segment " + str(self.segment_index + 1)

        self.report({"INFO"}, title)
        return {"FINISHED"}


class UTMBUILDER_OT_segment_settings(bpy.types.Operator):
    bl_idname = "utmbuilder.segment_settings"
    bl_label = "Segment Settings"
    bl_options = {'UNDO', 'INTERNAL'}


    segment_index : bpy.props.IntProperty(default = -1)
    mode : bpy.props.EnumProperty(
        items = [
        ('SINGLE', "Single", "Change single segment settings based on self.segment_ID", 0),
        ('BATCH', "Batch", "Change all selected segments settings from self.segment_ID", 1),
        ],
        default = 'SINGLE',
    )

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No curves")
            return {"CANCELLED"}
        _, _, active_curve = resolve_curve

        segments = active_curve.segments
        if self.segment_index < 0 or self.segment_index >= len(segments):
            self.report({"ERROR"}, "Invalid segment ID")
            return {"CANCELLED"}

        if self.mode == 'SINGLE':
            self.segment_index = -1
            self.report({"INFO"}, "Updated single segment settings")
            return {"FINISHED"}

        selected_segments = [seg for seg in segments if seg.is_selected]
        if len(selected_segments) == 0:
            self.report({"INFO"}, "No selected segments")
            return {"FINISHED"}
        if getattr(self, "_before", None) is None:
            self.report({"WARNING"}, "Batch settings can only be run from the ULTEAMMATE UI")
            return {"CANCELLED"}
        original_segment = selected_segments.pop(0)
        for segment in selected_segments:
            segment.is_split = original_segment.is_split if self._before['is_split'] != original_segment.is_split else segment.is_split
            segment.fit_method = original_segment.fit_method if self._before['fit_method'] != original_segment.fit_method else segment.fit_method
            segment.fixed_number = original_segment.fixed_number if self._before['fixed_number'] != original_segment.fixed_number else segment.fixed_number
            segment.select_method = original_segment.select_method if self._before['select_method'] != original_segment.select_method else segment.select_method
            segment.select_per_segment = original_segment.select_per_segment if self._before['select_per_segment'] != original_segment.select_per_segment else segment.select_per_segment
            segment.sequence_offset = original_segment.sequence_offset if self._before['sequence_offset'] != original_segment.sequence_offset else segment.sequence_offset
            segment.random_index = original_segment.random_index if self._before['random_index'] != original_segment.random_index else segment.random_index
            segment.element_index = original_segment.element_index if self._before['element_index'] != original_segment.element_index else segment.element_index
        self.segment_index = -1

        self.report({"INFO"}, "Updated settings to selected segments")
        return {"FINISHED"}

    def invoke(self, context, event):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"FINISHED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            return {"FINISHED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            return {"FINISHED"}
        _, _, active_curve = resolve_curve

        resolve_segment = resolve._resolve_segment(active_curve, self.segment_index)
        if resolve_segment[0] is None:
            self.report({"WARNING"}, "No valid segment selected")
            return {"CANCELLED"}
        _, _, active_segment = resolve_segment

        if self.mode == 'SINGLE':
            active_segment.is_selected = True
            title = building.name + ", Floor " + str(active_floor.ID) + ", Curve " + str(active_curve.ID) + ", segment " + str(self.segment_index) 
            return context.window_manager.invoke_props_dialog(self, title = title)

        selected_segments = [seg for seg in active_curve.segments if seg.is_selected]
        if len(selected_segments) == 0:
            self.report({"INFO"}, "No selected segments")
            return {"FINISHED"}
        active_segment = selected_segments.pop(0)
        SEGMENT_SOCKETS = tuple(k for k in gn_sockets.SEGMENT_SOCKETS if k != "segment_index")
        self._before = {name: getattr(active_segment, name) for name in SEGMENT_SOCKETS}
        title = building.name + ", Floor " + str(active_floor.ID) + ", Curve " + str(active_curve.ID) + ", all selected segments"
        return context.window_manager.invoke_props_dialog(self, title = title)
    
    def draw(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return 
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            return
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            return
        _, _, active_curve = resolve_curve

        resolve_segment = resolve._resolve_segment(active_curve, self.segment_index)
        if resolve_segment[0] is None:
            return
        _, _, active_segment = resolve_segment

        if self.mode == 'BATCH':
            selected_segments = [seg for seg in active_curve.segments if seg.is_selected]
            if len(selected_segments) == 0:
                return
            active_segment = selected_segments[0]

        layout = self.layout
        layout.prop(active_segment, "is_split", text = "Is Split", toggle = True, icon = 'SPLIT_VERTICAL')
        merge_row = layout.row(align = True)
        merge_prev = merge_row.operator("utmbuilder.copy_segment_settings", text = "Copy from Previuos", icon = 'TRIA_RIGHT_BAR')
        merge_prev.segment_index = self.segment_index
        merge_prev.mode = 'PREV'
        merge_next = merge_row.operator("utmbuilder.copy_segment_settings", text = "Copy to Next", icon = 'FRAME_NEXT')
        merge_next.segment_index = self.segment_index
        merge_next.mode = 'NEXT'
        
        layout.separator(factor = 4.0, type = 'LINE')

        layout.label(text = "Fit Method: ")
        layout.prop(active_segment, "fit_method", expand = True)
        if active_segment.fit_method == 'FIXED':
            layout.prop(active_segment, "fixed_number", text = "Fixed Number")

        layout.separator(factor = 4.0, type = 'LINE')

        layout.label(text = "Select Method: ")
        select_column = layout.column(align = True)
        select_column.alignment = 'RIGHT'
        select_column.prop(active_segment, "select_method", text = "")
        if active_segment.select_method != 'INPUT':
            select_column.prop(active_segment, "select_per_segment", text = "Element per Segment", toggle = True)
        if active_segment.select_method == 'SEQUENCE':
            select_column.prop(active_segment, "sequence_offset", text = "Sequence Offset")
        elif active_segment.select_method == 'RANDOM':
            select_column.prop(active_segment, "random_index", text = "Random Seed")
        elif active_segment.select_method == 'INPUT':
            select_column.prop(active_segment, "element_index", text = "Input Index")



# --------------------------------------
# Operators: Collect Object Operators
# --------------------------------------

class UTMBUILDER_OT_add_elements(bpy.types.Operator):
    bl_idname = "utmbuilder.add_elements"
    bl_label = "Add Elements"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    element_type : bpy.props.StringProperty(options = {"HIDDEN"})
    is_empty : bpy.props.BoolProperty(default = False)
    empty_bounds : bpy.props.FloatVectorProperty(
        name = "Empty Bounds",
        description = "Bounds of the empty element, used to fill length on the curve",
        default = (1.0, 0.2, 3.4),
        subtype = 'XYZ',
        size = 3,
    )
    correct_uv : bpy.props.BoolProperty(
        name = "Correct UV",
        description = "Stretch the element's UV attribute to match the scaling on the curve",
        default = True,
    )
    up_stretched : bpy.props.BoolProperty(
        name = "Is Stretched",
        description = "When true, the element will scale itself upwards to the height of the curve it is instancing on",
        default = True,
    )

    def _add_curve_element(self, curve, element, obj, curve_elements_gn):
        """Create the CurveElements modifier for element at its position in the stack."""
        curve_object = curve.curve_object
        position = element.ID
        if self.element_type == "corner_elements":
            position += len(getattr(curve, "main_elements").objects)

        curve_element = curve_object.modifiers.new(name = "UTM.Builder_CurveElements_GN", type = "NODES")
        curve_element.node_group = curve_elements_gn
        curve_object.modifiers.move(len(curve_object.modifiers) - 1, position + 1)

        gn_sockets._set_socket_value(curve_element, "is_empty", self.is_empty)
        gn_sockets._set_socket_value(curve_element, "empty_bounds", self.empty_bounds)
        gn_sockets._set_socket_value(curve_element, "object", obj if self.is_empty == False else None)
        gn_sockets._set_socket_value(curve_element, "element_type", self.element_type)
        gn_sockets._set_socket_value(curve_element, "up_stretched", self.up_stretched)
        gn_sockets._set_socket_value(curve_element, "correct_uv", self.correct_uv)
        return

    def execute(self, context):
        curve_elements_gn = find_node_group.link_gn_from_library("UTM.Builder_CurveElements_GN")
        if curve_elements_gn[0] is None:
            self.report({"INFO"}, curve_elements_gn[1])
            return{"CANCELLED"}
            
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No curves")
            return {"CANCELLED"}
        _, _, curve = resolve_curve
        if curve.curve_object is None:
            self.report({"ERROR"}, "Active curve has no curve object")
            return {"CANCELLED"}

        elements_group = getattr(curve, self.element_type, None)
        if elements_group is None:
            self.report({"ERROR"}, "Invalid element type")
            return {"CANCELLED"}
        active_element_index = elements_group.active_element_index if len(elements_group.objects) > 0 else -1

        wm = context.window_manager

        selected_object = None
        if self.is_empty == False:
            selected_object, error = _pick_mesh_object(wm)
            if error:
                self.report({"ERROR"}, error)
                return {"CANCELLED"}
            if selected_object is None:
                wm.utmbuilder_select_object = None
                self.report({"WARNING"}, "No object provided, Element not added")
                return {"CANCELLED"}

            existing_objects = [element.object for element in elements_group.objects]
            if selected_object in existing_objects:
                self.report({"ERROR"}, "Object already assigned to the curve! Cannot be assigned twice.")
                return {"CANCELLED"}

        elements_group.objects.add()
        insert_at = min(active_element_index + 1, len(elements_group.objects) - 1)
        elements_group.objects.move(len(elements_group.objects) - 1, insert_at)
        elements_group.active_element_index = insert_at
        new_element = elements_group.objects[elements_group.active_element_index]
        for element_index, element in enumerate(elements_group.objects):
            element.ID = element_index

        self._add_curve_element(curve, new_element, selected_object, curve_elements_gn[0])

        new_element.host_curve = curve.curve_object
        new_element.element_type = self.element_type
        new_element.is_empty = self.is_empty
        new_element.empty_bounds = self.empty_bounds
        new_element.up_stretched = self.up_stretched
        new_element.correct_uv = self.correct_uv
        if selected_object is not None:
            new_element.object = selected_object

        wm.utmbuilder_select_object = None

        if self.is_empty == True:
            curve.curve_object.update_tag()
            self.report({"INFO"}, "Added Empty Element")
            return {"FINISHED"}

        bpy.ops.utmbuilder.evaluate_building()
        curve.curve_object.update_tag()
        self.report({"INFO"}, "Added Element")

        return {"FINISHED"}

    def invoke(self, context, event):
        title = "Add Element"
        return context.window_manager.invoke_props_dialog(self, title = title)
    
    def draw(self, context):
        layout = self.layout

        layout.prop(self, "is_empty", text = "Set Element as Empty", icon = 'EMPTY_DATA', toggle = True)
        if self.is_empty:
            bounds_column = layout.column(align = True)
            bounds_column.prop(self, "empty_bounds", text = "Element Bounds", icon = 'FIXED_SIZE')
        else:
            layout.prop(context.window_manager, "utmbuilder_select_object", text = "", placeholder = "Element Object")
            layout.prop(self, "correct_uv", text = "Correct UVs", toggle = True)
            layout.prop(self, "up_stretched", text = "Up Stretch", toggle = True)


class UTMBUILDER_OT_remove_element(bpy.types.Operator):
    bl_idname = "utmbuilder.remove_element"
    bl_label = "Remove Element"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    element_type : bpy.props.StringProperty(options = {"HIDDEN"})

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No curves")
            return {"CANCELLED"}
        _, _, active_curve = resolve_curve

        resolve_elements = resolve._resolve_elements(active_curve, self.element_type)
        if resolve_elements[0] is None:
            self.report({"ERROR"}, "No elements")
            return {"CANCELLED"}
        elements_group, active_element_index, _ = resolve_elements

        host_curve = elements_group.objects[active_element_index].host_curve
        if host_curve is None:
            self.report({"ERROR"}, "Element has no host curve")
            return {"CANCELLED"}
        assigned_modifiers = [modifier for modifier in host_curve.modifiers if gn_sockets._is_kind(modifier, "UTM.Builder_CurveElements_GN")
                              and gn_sockets._get_socket_value(modifier, "element_type") == self.element_type]

        if active_element_index >= len(assigned_modifiers):
            self.report({"ERROR"}, "Modifier stack out of sync with element list")
            return {"CANCELLED"}
        host_curve.modifiers.remove(assigned_modifiers[active_element_index])
        elements_group.objects.remove(active_element_index)
        
        elements_group.active_element_index = min(elements_group.active_element_index, max(0, len(elements_group.objects) - 1))
        for obj_index,obj in enumerate(elements_group.objects):
            obj.ID = obj_index
        return {"FINISHED"}
    

class UTMBUILDER_OT_reorder_element(bpy.types.Operator):
    bl_idname = "utmbuilder.reorder_element"
    bl_label = "Reorder Element"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

 
    element_type : bpy.props.StringProperty(options = {"HIDDEN"})
    mode : bpy.props.EnumProperty(
        name = "Mode",
        description = "Move the floor up or down in the list",
        items = [
            ('UP', "Up", "Move one row up in the list (next index)", 0),
            ('DOWN', "Down", "Move one row down in the list (prior index)", 1),
        ],
        default = 'DOWN',
    )

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No curves")
            return {"CANCELLED"}
        _, _, active_curve = resolve_curve

        resolve_elements = resolve._resolve_elements(active_curve, self.element_type)
        if resolve_elements[0] is None:
            self.report({"ERROR"}, "No elements")
            return {"CANCELLED"}
        elements_group, active_element_index, _ = resolve_elements
        elements = elements_group.objects

        if active_element_index == 0 and self.mode == 'DOWN':
            self.report({'WARNING'}, "Element is already the first in the list")
            return {"CANCELLED"}
        
        if active_element_index == len(elements) - 1 and self.mode == 'UP':
            self.report({'WARNING'}, "Element is already the last in the list")
            return {"CANCELLED"}

        host_curve = elements_group.objects[active_element_index].host_curve
        if not resolve._is_selectable(context, host_curve):
            self.report({"WARNING"}, "Curve is hidden or excluded from the view layer")
            return {"CANCELLED"}
        assigned_modifiers = [modifier for modifier in host_curve.modifiers if gn_sockets._is_kind(modifier, "UTM.Builder_CurveElements_GN")
                             and gn_sockets._get_socket_value(modifier, "element_type") == self.element_type]
        if active_element_index >= len(assigned_modifiers):
            self.report({"ERROR"}, "Modifier stack out of sync with element list")
            return {"CANCELLED"}
        modifier_name = assigned_modifiers[active_element_index].name

        if self.mode == 'UP':
            elements.move(active_element_index, active_element_index + 1)
            bpy.ops.object.select_all(action='DESELECT')
            host_curve.select_set(True)
            bpy.context.view_layer.objects.active = host_curve
            bpy.ops.object.modifier_move_down(modifier=modifier_name)
            elements_group.active_element_index = active_element_index + 1
            elements_group.active_element_index = min(elements_group.active_element_index, max(0, len(elements_group.objects) - 1))

        else:
            elements.move(active_element_index, active_element_index - 1)
            bpy.ops.object.select_all(action='DESELECT')
            host_curve.select_set(True)
            bpy.context.view_layer.objects.active = host_curve
            bpy.ops.object.modifier_move_up(modifier=modifier_name)
            elements_group.active_element_index = active_element_index - 1
            elements_group.active_element_index = min(elements_group.active_element_index, max(0, len(elements_group.objects) - 1))

        for obj_index,obj in enumerate(elements_group.objects):
            obj.ID = obj_index

        return{"FINISHED"}


class UTMBUILDER_OT_replace_element_object(bpy.types.Operator):
    bl_idname = "utmbuilder.replace_element_object"
    bl_label = "Replace Element Object"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    element_type : bpy.props.StringProperty(options = {"HIDDEN"})
    element_index : bpy.props.IntProperty(options = {"HIDDEN"}, default = 0)
    
    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No curves")
            return {"CANCELLED"}
        _, _, curve = resolve_curve

        resolve_elements = resolve._resolve_elements(curve, self.element_type, self.element_index)
        if resolve_elements[0] is None:
            self.report({"ERROR"}, "No valid element selected")
            return {"CANCELLED"}
        _, _, selected_element = resolve_elements

        if selected_element.is_empty == True:
            self.report({"INFO"}, "Selected element is set as 'Empty'. Please disable 'Empty' and select a viable object")
            return{"CANCELLED"}
        
        wm = context.window_manager
        element, error = _pick_mesh_object(wm)
        if selected_element.is_empty == False:
            if error:
                self.report({"WARNING"}, error)
                return {"CANCELLED"}
            if element is None:
                self.report({"WARNING"}, "No object provided, Element not added")
                wm.utmbuilder_select_object = None
                return {"CANCELLED"}

        host_curve = selected_element.host_curve
        if host_curve is None:
            self.report({"ERROR"}, "Element has no host curve")
            return {"CANCELLED"}
        assigned_modifiers = [modifier for modifier in host_curve.modifiers if gn_sockets._is_kind(modifier, "UTM.Builder_CurveElements_GN")
                              and gn_sockets._get_socket_value(modifier, "element_type") == self.element_type]

        if self.element_index >= len(assigned_modifiers):
            self.report({"ERROR"}, "Modifier stack out of sync with element list")
            return {"CANCELLED"}
        current_modifier = assigned_modifiers[self.element_index]
        gn_sockets._set_socket_value(current_modifier, "object", element if not selected_element.is_empty else None)
        gn_sockets._set_socket_value(current_modifier, "is_empty", selected_element.is_empty if selected_element.is_empty else False)
        gn_sockets._set_socket_value(current_modifier, "empty_bounds", selected_element.empty_bounds if selected_element.is_empty else (1.0, 0.2, 3.4))

        selected_element.object = element

        wm.utmbuilder_select_object = None
        curve.curve_object.update_tag()

        return{"FINISHED"}

    def invoke(self, context, event):
        title = "Replace Element"
        return context.window_manager.invoke_props_dialog(self, title = title)
    
    def draw(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return 
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            return
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            return
        _, _, active_curve = resolve_curve

        resolve_elements = resolve._resolve_elements(active_curve, self.element_type, self.element_index)
        if resolve_elements[0] is None:
            return
        _, _, selected_element = resolve_elements

        layout = self.layout
        if selected_element.is_empty == True:
            layout.label(text = "Selected element is set as 'EMPTY'!", icon = 'INFO')
        else:
            layout.prop(context.window_manager, "utmbuilder_select_object", text = "Element Object")


class UTMBUILDER_OT_select_elements(bpy.types.Operator):
    bl_idname = "utmbuilder.select_elements"
    bl_label = "Select Elements"
    bl_description = "Set Selected Elements"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    element_type : bpy.props.StringProperty(options = {"HIDDEN"})
    mode : bpy.props.EnumProperty(
        name = "Mode",
        description = "Switch between select and deselect",
        items = [
        ('SELECT', "Select", "Select all active curve segment", 0),
        ('DESELECT', "Deselect", "Deselect all active curve segment", 1),
        ],
        default = 'SELECT',
    )

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No curves")
            return {"CANCELLED"}
        _, _, active_curve = resolve_curve

        elements_group = getattr(active_curve, self.element_type, None)
        if elements_group is None:
            self.report({"ERROR"}, "Unknown element type")
            return {"CANCELLED"}

        action = True if self.mode == 'SELECT' else False
        for element in elements_group.objects:
            element.is_selected = action

        select = "Selected" if self.mode == 'SELECT' else "Deselected"
        self.report({"INFO"}, select + " all elements")
        return {"FINISHED"}
    

class UTMBUILDER_OT_select_element_object(bpy.types.Operator):
    bl_idname = "utmbuilder.select_element_object"
    bl_label = "Select Element Object"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

 
    element_type : bpy.props.StringProperty(options = {"HIDDEN"})
    element_index : bpy.props.IntProperty(default = -1, options = {"HIDDEN"})

    def execute(self, context):
        if bpy.context.mode != 'OBJECT':
            self.report({'WARNING'}, "You must leave edit mode to select objects")
            return{"CANCELLED"}

        if not self.element_type:
            self.report({'WARNING'}, "No element type specified!")
            return{"CANCELLED"}
        
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No curves")
            return {"CANCELLED"}
        _, _, active_curve = resolve_curve

        elements_group, _, element = resolve._resolve_elements(active_curve, self.element_type, self.element_index)
        if elements_group is None:
            self.report({"ERROR"}, "Invalid element")
            return {"CANCELLED"}

        if element.is_empty == True:
            self.report({"INFO"}, "Element is set as Empty")
            return{"CANCELLED"}    
        if not elements_group.objects[self.element_index].object:
            self.report({"ERROR"}, "Assigned object is not found!")
            return{"CANCELLED"}

        element = elements_group.objects[self.element_index].object
        if not resolve._is_selectable(context, element):
            self.report({"WARNING"}, "Element object is hidden or excluded from the view layer")
            return {"CANCELLED"}

        bpy.ops.object.select_all(action='DESELECT')
        context.view_layer.objects.active = element
        element.select_set(True)

        return{"FINISHED"}


class UTMBUILDER_OT_elements_settings(bpy.types.Operator):
    bl_idname = "utmbuilder.element_settings"
    bl_label = "Elements Settings"
    bl_description = "Set selected elements settings"
    bl_options = {'UNDO', 'INTERNAL'}

 
    element_type : bpy.props.StringProperty(options = {"HIDDEN"})
    element_index : bpy.props.IntProperty(default = -1, options = {"HIDDEN"})
    mode : bpy.props.EnumProperty(
        items = [
        ('SINGLE', "Single", "Change single segment settings based on self.segment_ID", 0),
        ('BATCH', "Batch", "Change all selected segments settings from self.segment_ID", 1),
        ],
        default = 'SINGLE',
    )

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"CANCELLED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            self.report({"ERROR"}, "No floors")
            return {"CANCELLED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            self.report({"ERROR"}, "No curves")
            return {"CANCELLED"}
        _, _, active_curve = resolve_curve

        resolve_elements = resolve._resolve_elements(active_curve, self.element_type, self.element_index)
        if resolve_elements[0] is None:
            self.report({"ERROR"}, "Invalid element ID")
            return {"CANCELLED"}
        elements_group, _, _ = resolve_elements

        if self.mode == 'SINGLE':
            self.element_index = -1
            self.report({"INFO"}, "Updated single " + self.element_type + " settings")
            return {"FINISHED"}

        selected_elements = [element for element in elements_group.objects if element.is_selected]
        if len(selected_elements) == 0:
            self.report({"INFO"}, "No selected elements")
            return {"FINISHED"}
        if getattr(self, "_before", None) is None:
            self.report({"WARNING"}, "Batch settings can only be run from the ULTEAMMATE UI")
            return {"CANCELLED"}
        original_element = selected_elements.pop(0)
        for element in selected_elements:
            element.is_empty = original_element.is_empty if self._before['is_empty'] != original_element.is_empty else element.is_empty
            element.empty_bounds = original_element.empty_bounds if self._before['empty_bounds'] != tuple(original_element.empty_bounds) else element.empty_bounds
            element.correct_uv = original_element.correct_uv if self._before['correct_uv'] != original_element.correct_uv else element.correct_uv
            element.up_stretched = original_element.up_stretched if self._before['up_stretched'] != original_element.up_stretched else element.up_stretched
        self.element_index = -1

        self.report({"INFO"}, "Updated settings to selected elements")
        return {"FINISHED"}

    def invoke(self, context, event):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"FINISHED"}
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            return {"FINISHED"}
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            return {"FINISHED"}
        _, _, active_curve = resolve_curve

        resolve_elements = resolve._resolve_elements(active_curve, self.element_type, self.element_index)
        if resolve_elements[0] is None:
            self.report({"WARNING"}, "No valid element selected")
            return {"CANCELLED"}
        elements_group, _, element = resolve_elements
        elements = elements_group.objects

        if self.mode == 'SINGLE':
            element.is_selected = True
            title = building.name + ", Floor " + str(active_floor.ID) + ", Curve " + str(active_curve.ID) + ", " + self.element_type
            return context.window_manager.invoke_props_dialog(self, title = title)

        selected_segments = [el for el in elements if el.is_selected]
        if len(selected_segments) == 0:
            self.report({"INFO"}, "No selected elements")
            return {"FINISHED"}
        element = selected_segments.pop(0)
        CURVE_ELEMENTS_SOCKETS = tuple(k for k in gn_sockets.CURVE_ELEMENTS_SOCKETS
                                       if k not in ("object", "element_type"))
        self._before = {name: getattr(element, name) for name in CURVE_ELEMENTS_SOCKETS}
        self._before['empty_bounds'] = tuple(element.empty_bounds)
        title = building.name + ", Floor " + str(active_floor.ID) + ", Curve " + str(active_curve.ID) + ", " + self.element_type + ", all selected elements"
        return context.window_manager.invoke_props_dialog(self, title = title)

    def draw(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return 
        _, building = resolved

        resolve_floor = resolve._resolve_floor(building)
        if resolve_floor[0] is None:
            return
        _, _, active_floor = resolve_floor

        resolve_curve = resolve._resolve_curve(active_floor)
        if resolve_curve[0] is None:
            return
        _, _, active_curve = resolve_curve

        resolve_elements = resolve._resolve_elements(active_curve, self.element_type, self.element_index)
        if resolve_elements[0] is None:
            return
        elements_group, _, selected_element = resolve_elements
        elements = elements_group.objects
        if self.mode == 'BATCH':
            selected_segments = [el for el in elements if el.is_selected]
            if len(selected_segments) == 0:
                return
            selected_element = selected_segments[0]

        layout = self.layout

        empty_column = layout.column(align = True)
        if selected_element.is_empty == True:
            empty_column.prop(selected_element, "empty_bounds", text = "Element Bounds", icon = 'FIXED_SIZE')

        layout.prop(selected_element, "correct_uv", text = "Correct UVs", icon = "UV", toggle = True)
        layout.prop(selected_element, "up_stretched", text = "Up Stretch", icon = "TRIA_UP_BAR", toggle = True)
        
        return