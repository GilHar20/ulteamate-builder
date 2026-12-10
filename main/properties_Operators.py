import bpy
from . import operators
from ..utilities import find_node_group, gn_sockets, resolve_building_object as resolve



# ----------------
# Helper functions
# ----------------

def _match_segments(original_segment, current_segment):
    current_segment.spline_ID = original_segment.spline_ID
    current_segment.spline_factor = original_segment.spline_factor
    current_segment.fit_method = original_segment.fit_method
    current_segment.fixed_number = original_segment.fixed_number
    current_segment.select_method = original_segment.select_method
    current_segment.select_per_segment = original_segment.select_per_segment
    current_segment.sequence_offset = original_segment.sequence_offset
    current_segment.random_index = original_segment.random_index
    current_segment.element_index = original_segment.element_index
    return



# --------------------------
# Operators: Floor Operators
# --------------------------

class UTMBUILDER_OT_add_floor(bpy.types.Operator):
    bl_idname = "utmbuilder.add_floor"
    bl_label = "Add Floor"
    bl_description = "Add floor to the list right after the active one"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    @classmethod
    def poll(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return False
        else:
            return True

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        _, building = resolved

        floors = building.floors
        active_floor_index = building.active_floor_index

        if len(floors) == 0:
            new_floor = floors.add()
            new_floor.ID = 0
            return{"FINISHED"}

        else:
            floors.add()
            floors.move(len(floors) - 1, active_floor_index + 1)
            building.active_floor_index = active_floor_index + 1
            active_floor_index = building.active_floor_index
            new_floor = floors[active_floor_index]

        new_floor.ID = active_floor_index
        if new_floor.ID > 0:
            previuos_floor = floors[active_floor_index - 1]
            new_floor.start_height = previuos_floor.maximum_height
        
        new_floor.curves_collection = bpy.data.collections.new(building.name + "_Floor_" + str(new_floor.ID) + "_Curves")
        new_floor.curves_collection.color_tag = building.floors_collection.color_tag
        building.floors_collection.children.link(new_floor.curves_collection)

        if len(floors) <= 2:
            return{"FINISHED"}
        
        for floor_index, floor in enumerate(floors):
            floor.ID = floor_index
            if floor_index < len(floors) - 1:
                floors[floor_index + 1].curves_collection.name += "temp"
            floor.curves_collection.name = building.name + "_Floor" + str(floor.ID)

        return {"FINISHED"}


class UTMBUILDER_OT_remove_floor(bpy.types.Operator):
    bl_idname = "utmbuilder.remove_floor"
    bl_label = "Remove Active Floor"
    bl_description = "Delete the active floor"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


    new_source_floor : bpy.props.BoolProperty(default = False)

    def _clear_floor_curves(self, context, building, floor):
        for curve_obj in floor.curves_collection.objects:
            building.building_collection.objects.link(curve_obj)
            floor.curves_collection.objects.unlink(curve_obj)
            bpy.ops.object.select_all(action='DESELECT')
            curve_obj.select_set(True)
            context.view_layer.objects.active = curve_obj
            bpy.ops.object.parent_clear(type = 'CLEAR_KEEP_TRANSFORM')
        return
    
    def _new_source_floor(self, context, building, floors, active_floor, matching_floors):
        new_source = matching_floors[0]
        matching_floors.pop(0)
        new_source_index = next(i for i, floor in enumerate(floors) if floor == new_source)

        bpy.ops.utmbuilder.copy_floor(floor_index = new_source_index, mode = "REALIZE")

        for floor in matching_floors:
            link_modifier = gn_sockets.link_floor_modifier(floor.instance_object)
            gn_sockets._set_socket_value(link_modifier, "curves_collection", new_source.curves_collection)

        self._clear_floor_curves(context, building, active_floor)

        return

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        base_object, building = resolved

        floors = building.floors
        if len(floors) == 0:
            self.report({"WARNING"}, "No floors to remove")
            building.active_floor_index = 0
            return {"CANCELLED"}
        
        active_floor = floors[building.active_floor_index]
        active_floor_index = building.active_floor_index

        linked_floors = [floor for floor in floors if floor.is_linked == True]
        matching_floors = [floor for floor in linked_floors if floor.linked_ID == active_floor.ID]
        
        if active_floor.is_linked == True:
            bpy.data.objects.remove(active_floor.instance_object, do_unlink=True)

        elif len(matching_floors) > 0:
            self._new_source_floor(context, building, floors, active_floor, matching_floors)

        else:
            self._clear_floor_curves(context, building, active_floor)

        bpy.data.collections.remove(active_floor.curves_collection)
        floors.remove(active_floor_index)

        building.active_floor_index = min(active_floor_index, max(0, len(floors) - 1))

        for floor_index, floor in enumerate(floors):
            floor.ID = floor_index
            if floor_index < len(floors) - 1:
                floors[floor_index + 1].curves_collection.name += "temp"
            floor.curves_collection.name = building.name + "_Floor" + str(floor.ID)

        self.new_source_floor = False

        context.view_layer.objects.active = base_object
        bpy.ops.utmbuilder.evaluate_building()

        return {"FINISHED"}
    
    def invoke(self, context, event):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"FINISHED"}
        _, building = resolved

        floors = building.floors
        active_floor = floors[building.active_floor_index]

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

        floor = building.floors[building.active_floor_index]

        layout = self.layout
        layout.label(text = "Floor " + str(floor.ID) + " " + floor.curves_collection.name + " is a source for linked floors!", icon = 'INFO')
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
    up_down : bpy.props.BoolProperty(
        name = "Up Down",
        description = " Switches between moving floor up or dowm the list (True for down the list, false for up)",
        default = True)

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        floors = building.floors
        floor = floors[self.floor_index]

        if floor.is_linked and floor.ID -1 == floor.linked_ID:
            self.report({"ERROR"}, "Linked floor cannot be lower in the list than its source floor")
            return{"CANCELLED"}            

        if self.floor_index == 0 and self.up_down == False:
            self.report({"INFO"}, "Floor is the first item in the list")
            return{"CANCELLED"}

        if self.floor_index == len(floors) - 1 and self.up_down == True:
            self.report({"INFO"}, "Floor is the last item in the list")
            return{"CANCELLED"}
        
        if self.up_down == True:
            floors.move(self.floor_index, self.floor_index + 1)
            moved_floor = floors[self.floor_index + 1]
            pushed_floor = floors[self.floor_index]
            moved_floor.ID += 1
            moved_floor.curves_collection.name = building.name + "_Floor" + str(moved_floor.ID)
            pushed_floor.ID -= 1
            moved_floor.curves_collection.name = building.name + "_Floor" + str(moved_floor.ID)
            building.active_floor_index = self.floor_index + 1
            building.active_floor_index = min(building.active_floor_index, max(0, len(building.floors) - 1))
        else:
            floors.move(self.floor_index, self.floor_index - 1)
            moved_floor = floors[self.floor_index - 1]
            pushed_floor = floors[self.floor_index]
            moved_floor.ID -= 1
            moved_floor.curves_collection.name = building.name + "_Floor" + str(moved_floor.ID)
            pushed_floor.ID += 1
            moved_floor.curves_collection.name = building.name + "_Floor" + str(moved_floor.ID)
            building.active_floor_index = self.floor_index - 1
            building.active_floor_index = min(building.active_floor_index, max(0, len(building.floors) - 1))

        for floor_index, floor in enumerate(floors):
            floor.ID = floor_index
            if floor_index < len(floors) - 1:
                floors[floor_index + 1].curves_collection.name += "temp"
            floor.curves_collection.name = building.name + "_Floor" + str(floor.ID)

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

        if self.floor_index == -1:
            active_floor_index = building.active_floor_index
        else:
            active_floor_index = self.floor_index

        floors = building.floors
        floor = floors[self.floor_index]

        if floor.is_linked == True:
            bpy.ops.object.select_all(action = 'DESELECT')
            all_curves_collections = [floor.curves_collection for floor in floors]
            link_modifier = gn_sockets.link_floor_modifier(floor.instance_object)
            curves_collection = gn_sockets._get_socket_value(link_modifier, "curves_collection")
            matching_index = all_curves_collections.index(curves_collection)
            floor = floors[matching_index]
            curves = floor.curves
            curve_objects = [curve for curve in curves if curve.curve_object is not None]
            self._select_set(context, curve_objects)
            self.report({"INFO"}, "Floor is linked. Selected the curves of the source floor")
            return{"FINISHED"}

        curves = floor.curves
        curve_objects = [curve for curve in curves if curve.curve_object is not None]

        if len(curve_objects) == 0:
            self.report({'INFO'}, "No curve objects assigned")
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


    @classmethod
    def poll(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return False
        base_object, building = resolved
        floors = building.floors

        if len(floors) == 0:
            return False
        
        return True
     
    def execute(self, context):      
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        base_object, building = resolved

        floors = building.floors
        active_floor_index = building.active_floor_index
        source_floor = floors[active_floor_index]

        if source_floor.is_linked == True:
            linked_ID = source_floor.linked_ID
            source_floor = floors[linked_ID]

        curve_attributes_gn = find_node_group.link_gn_from_library("UTM.Builder_LinkFloor_GN")
        if curve_attributes_gn[0] == None:
            self.report({"ERROR"}, curve_attributes_gn[1])
            return{"CANCELLED"}
        
        floors.add()
        floors.move(len(floors) - 1, active_floor_index + 1)
        building.active_floor_index = active_floor_index + 1
        new_floor = floors[building.active_floor_index]
        new_floor.source_floor = source_floor.ID
        new_floor.ID = active_floor_index + 1
        new_floor.is_linked = True
        new_floor.linked_ID = source_floor.linked_ID
        new_floor.linked_ID = source_floor.ID
        new_floor.start_height = source_floor.start_height
        new_floor.total_height = source_floor.total_height
        new_floor.array = source_floor.array
        
        instance_empty = bpy.data.objects.new(f"{building.name}_Floor{new_floor.ID}", None)
        instance_empty.lock_location = (True,True,True)
        instance_empty.lock_rotation = (True,True,True)
        instance_empty.lock_scale = (True,True,True)

        new_floor.curves_collection = bpy.data.collections.new(building.name + "_Floor_" + str(new_floor.ID) + "_Curves")
        new_floor.curves_collection.color_tag = building.floors_collection.color_tag
        building.floors_collection.children.link(new_floor.curves_collection)
        new_floor.curves_collection.objects.link(instance_empty)

        mw = instance_empty.matrix_world.copy()
        instance_empty.parent = base_object
        instance_empty.matrix_world = mw

        curve_attributes = instance_empty.modifiers.new(name = "UTM.Builder_LinkFloor_GN", type = "NODES")
        curve_attributes.node_group = curve_attributes_gn[0]
        gn_sockets._set_socket_value(curve_attributes, "curves_collection", source_floor.curves_collection)
        curve_attributes.show_expanded = False
        new_floor.instance_object = instance_empty

        active_floor = floors[building.active_floor_index]
        gn_sockets._set_socket_value(curve_attributes, "floor_visibility", active_floor.floor_visibility)

        for floor_index, floor in enumerate(floors):
            floor.ID = floor_index
            if floor_index < len(floors) - 1:
                floors[floor_index + 1].curves_collection.name += "temp"
            floor.curves_collection.name = building.name + "_Floor" + str(floor.ID)

        bpy.ops.utmbuilder.evaluate_building()

        massage = "Created link fron floor " + str(source_floor.ID)
        if source_floor.is_linked == True:
            massage = "Selected floor is already linked! Created link from the original floor: #" + str(source_floor.ID)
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

    def _copy_segments(self, current_curve, new_curve):
        for segment in current_curve.segments:
            new_segment = new_curve.segments.add()
            _match_segments(segment, new_segment)
        return

    def _copy_elements(self, current_curve, new_curve, element_type):
        elements = getattr(current_curve, element_type)
        new_elements = getattr(new_curve, element_type)

        if len(elements.objects) == 0:
            return
        for obj in elements.objects:
            new_obj = new_elements.objects.add()

            new_obj.object = obj.object
            new_obj.element_type = obj.element_type
            new_obj.host_curve = new_curve.curve_object
            new_obj.is_empty = obj.is_empty
            new_obj.empty_bounds = obj.empty_bounds
            new_obj.correct_uv = obj.correct_uv
            new_obj.up_stretched = obj.up_stretched
            new_obj.object.update_tag()
        return

    def _copy_curves(self, context, current_floor, new_floor):
        if len(current_floor.curves) == 0:
            self.report({"INFO"}, "Floor has no curves to copy")
            return

        for curve in current_floor.curves:
            obj = curve.curve_object
            new_obj = obj.copy()
            new_obj.data = obj.data.copy()

            z_diff = new_floor.start_height - obj.location.z
            new_obj.location.z += z_diff

            new_curve = new_floor.curves.add()
            new_curve.curve_object = new_obj

            new_curve.main_inset = curve.main_inset
            new_curve.floor_inset = curve.floor_inset
            new_curve.ceiling_inset = curve.ceiling_inset
            new_curve.height = curve.height
            new_curve.floor_ceiling = curve.floor_ceiling
            new_curve.thickness = curve.thickness
            new_curve.direction_bottom = curve.direction_bottom
            new_curve.direction_top = curve.direction_top
            new_curve.top_material = curve.top_material
            new_curve.sides_material = curve.sides_material
            new_curve.bottom_material = curve.bottom_material

            new_floor.curves_collection.objects.link(new_obj)
            
            self._copy_elements(curve, new_curve, "main_elements")
            self._copy_elements(curve, new_curve, "corner_elements")
            self._copy_segments(curve, new_curve)

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        floors = building.floors
        current_floor = floors[self.floor_index]

        if self.mode == 'REALIZE':
            instance_object = current_floor.instance_object
            if instance_object is None:
                self.report({"ERROR"}, "Linked floor has no valid instance collection")
                return {"CANCELLED"}

            link_modifier = gn_sockets.link_floor_modifier(instance_object)
            source_collection = gn_sockets._get_socket_value(link_modifier, "curves_collection")
            curves_collections = [floor.curves_collection for floor in floors]
            matching_index = curves_collections.index(source_collection)
            source_floor = floors[matching_index]

            if source_floor is None:
                self.report({"ERROR"}, "Could not find source floor for this instance")
                return {"CANCELLED"}

            current_floor.is_linked = False
            current_floor.linked_ID = -1
            current_floor.curves.clear()
            bpy.data.objects.remove(instance_object, do_unlink=True)
            self._copy_curves(context, source_floor, current_floor)

        else:
            building.floors.add()
            floors.move(len(floors) - 1, self.floor_index + 1)
            building.active_floor_index = self.floor_index + 1
            new_floor = floors[building.active_floor_index]

            new_floor.ID = building.active_floor_index
            new_floor.curves_collection = bpy.data.collections.new(building.name + "_Floor" + str(new_floor.ID))
            new_floor.curves_collection.color_tag = building.floors_collection.color_tag
            building.floors_collection.children.link(new_floor.curves_collection)

            new_floor.floor_visibility = current_floor.floor_visibility
            new_floor.total_height = current_floor.total_height
            new_floor.start_height = current_floor.start_height + current_floor.total_height

        if self.mode == 'COPY':
            new_floor.array = current_floor.array
            self._copy_curves(context, current_floor, new_floor)

        elif self.mode == 'SPLIT':
            new_floor.array = current_floor.array - self.level_index - 1
            current_floor.array = self.level_index + 1
            self._copy_curves(context, current_floor, new_floor)

        for floor_index, floor in enumerate(floors):
            floor.ID = floor_index
            if floor_index < len(floors) - 1:
                floors[floor_index + 1].curves_collection.name += "temp"
            floor.curves_collection.name = building.name + "_Floor" + str(floor.ID)

        bpy.ops.utmbuilder.evaluate_building()
        
        return{"FINISHED"}


class UTMBUILDER_OT_floor_settings(bpy.types.Operator):
    bl_idname = "utmbuilder.floor_settings"
    bl_label = "Floor Settings"
    bl_description = "Edit the settings of the active floor"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}    


    index : bpy.props.IntProperty(options = {"HIDDEN"})

    def execute(self, context):
        '''This executes NOTHING. Sole purpose of this operator is to expose the active floor's properties in a pop-up dialog :)'''
        return{"FINISHED"}

    def invoke(self, context, event):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"FINISHED"}
        _, building = resolved

        floor = building.floors[self.index]

        title = building.name + ", Floor " + str(floor.ID)
        return context.window_manager.invoke_props_dialog(self, title = title)

    def draw(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return
        _, building = resolved

        floor = building.floors[self.index]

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
        self.name == ""
        return curve_obj
    
    def _select_curve(self, context, base_object):
        wm = context.window_manager
        curve_obj = wm.utmbuilder_select_object
        if curve_obj.type != 'CURVE':
            wm.utmbuilder_select_object = None
            return "Invalid element! Only curve objects can be assigned"
        if curve_obj.parent and curve_obj.parent is not base_object:
            return "Curve already assigned to a different building!"
        return curve_obj

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        base_object, building = resolved

        floors = building.floors
        floor = floors[building.active_floor_index]
        active_curve_index = floor.active_curve_index
        curves = floor.curves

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

        if len(floors) == 0:
            self.report({"WARNING"}, "No floors — add a floor first")
            return {"CANCELLED"}

        # Set parent. A check for another parent already happeans after getting curve_obj
        # from _create_curve() or _select_curve()
        mw = curve_obj.matrix_world.copy()
        curve_obj.parent = base_object
        curve_obj.matrix_world = mw
        curve_obj.location = (0.0, 0.0, floor.start_height)
        curve_obj.rotation_euler[2] = 0.0

        for collection in curve_obj.users_collection:
            collection.objects.unlink(curve_obj)
        if curve_obj.name not in floor.curves_collection.objects:
            floor.curves_collection.objects.link(curve_obj)

        new_curve = curves.add()
        new_curve.curve_object = curve_obj
        heighest = max([curve.height for curve in curves])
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
            bpy.ops.object.mode_set(mode = 'EDIT')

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
        _, building = resolved

        floors = building.floors
        floor = floors[building.active_floor_index]
        curves = floor.curves

        if len(curves) == 0:
            self.report({"WARNING"}, "No curve rows to remove")
            floor.active_curve_index = 0
            return {"CANCELLED"}
        
        active_curve = curves[floor.active_curve_index]
        active_curve_index = floor.active_curve_index
        curve_obj = active_curve.curve_object

        if curve_obj is None:
            self.report({"WARNING"}, "No curve object to remove. Deleting empty curve")
            curves.remove(floor.active_curve_index)
            floor.active_curve_index = min(active_curve_index, max(0, len(curves) - 1))
            return {"CANCELLED"}

        curve_obj.modifiers.clear()

        if curve_obj.name in floor.curves_collection.objects:
            floor.curves_collection.objects.unlink(curve_obj)
        if curve_obj.name not in context.scene.collection.objects:
            context.scene.collection.objects.link(curve_obj)

        if curve_obj.parent:
            mw = curve_obj.matrix_world.copy()
            curve_obj.parent = None
            curve_obj.matrix_world = mw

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


    index : bpy.props.IntProperty(options = {"HIDDEN"})

    def execute(self, context):
        wm = context.window_manager
        element = wm.utmbuilder_select_object
        if element is None:
            self.report({"WARNING"}, "No object provided, Element not added")
            wm.utmbuilder_select_object = None
            return {"CANCELLED"}
        if element.type != 'CURVE':
            self.report({"WARNING"}, "Invalid element! Only curve objects can be assigned")
            wm.utmbuilder_select_object = None
            return {"CANCELLED"}
        
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        floors = building.floors
        floor = floors[building.active_floor_index]
        curve = floor.curves[self.index]
        curve_obj = curve.curve_object

        bpy.ops.object.select_all(action='DESELECT')
        element.select_set(True)
        context.view_layer.objects.active = building.id_data
        bpy.ops.object.parent_no_inverse_set(keep_transform = True)

        bpy.ops.object.select_all(action='DESELECT')
        element.select_set(True)
        context.view_layer.objects.active = curve_obj
        bpy.ops.object.make_links_data(type = 'MODIFIERS')

        if element.name not in floor.curves_collection.objects:
            floor.curves_collection.objects.link(curve_obj)
        if curve_obj.name in floor.curves_collection.objects:
            floor.curves_collection.objects.unlink(curve_obj)
            context.scene.collection.objects.link(curve_obj)
        if curve_obj.parent:
            mw = curve_obj.matrix_world.copy()
            curve_obj.parent = None
            curve_obj.matrix_world = mw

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

    def _set_cruve_location_z(self, context, curve, curves_sorted, up: bool = False):
        sorted_index = curves_sorted.index(curve)
        current_curve = curve.curve_object

        if sorted_index == 0 and not up:
            target_curve = curves_sorted[sorted_index + 1]
        elif not up:
            target_curve = curves_sorted[sorted_index - 1]

        if sorted_index == len(curves_sorted)-1 and up:
            target_curve = curves_sorted[sorted_index - 1]
        elif up:
            target_curve = curves_sorted[sorted_index + 1]

        # If not up (down)
        if current_curve.location.z <= target_curve.curve_object.location.z + target_curve.height and not up:
            current_curve.location.z = target_curve.curve_object.location.z
            return
        elif not up:
            current_curve.location.z = target_curve.curve_object.location.z + target_curve.height
            return

        # If up
        if current_curve.location.z < target_curve.curve_object.location.z and up:
            current_curve.location.z = target_curve.curve_object.location.z
        elif current_curve.location.z >= target_curve.curve_object.location.z and up:
            current_curve.location.z = target_curve.curve_object.location.z + target_curve.height
        return

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        floors, active_floor_index, active_floor = resolve._resolve_floor(building)
        curves, active_curve_index, active_curve = resolve._resolve_curve(active_floor)
        
        curves_sorted = sorted(curves, key=lambda c: c.curve_object.location.z + c.height)

        if self.mode == 'ALLFLOORS':
            operators._calculate_floors_start_height(context, floors, False)
            return {"FINISHED"}

        if self.mode == 'ALLCURVES':
            operators._calculate_floors_start_height(context, floors, True)
            return {"FINISHED"}

        if self.mode == 'CURRENTFLOOR':
            for curve in curves:
                self._set_cruve_location_z(context, curve, curves_sorted)
            #operators._calculate_floors_start_height(context, floors, False)
            #return {"FINISHED"}
        
        if self.mode == 'CURRENTCURVE':
            self._set_cruve_location_z(context, active_curve, curves_sorted)
            #return {"FINISHED"}

        if self.mode == 'CURRENTCURVEUP':
            self._set_cruve_location_z(context, active_curve, curves_sorted, True)
            #return {"FINISHED"}

        if self.mode == 'FLATTENFLOOR':
            for curve in curves:
                curve.curve_object.location.z = active_floor.start_height
            #return {"FINISHED"}

        curves_sorted = sorted(curves, key=lambda c: c.curve_object.location.z)
        min_curve_position = curves_sorted[0].curve_object.location.z
        max_curve_position = curves_sorted[-1].curve_object.location.z
        max_curve_height = curves_sorted[-1].height
        z_diff = max_curve_position + max_curve_height - min_curve_position
        active_floor.maximum_height = z_diff
        active_floor.total_height = z_diff * active_floor.array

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

        floor = building.floors[building.active_floor_index]
        curves = floor.curves

        action = True if self.mode == 'SELECT' else False
        for curve in curves:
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

        floor = building.floors[building.active_floor_index]
        curve = floor.curves[self.curve_index]
        curve_obj = curve.curve_object

        if context.mode == 'EDIT_CURVE':
            bpy.ops.object.mode_set(mode = 'OBJECT')
            bpy.ops.object.select_all(action = 'DESELECT')
            context.view_layer.objects.active = curve_obj
            curve_obj.select_set(True)
            bpy.ops.object.mode_set(mode = 'EDIT')

        elif context.mode == 'OBJECT':
            bpy.ops.object.select_all(action = 'DESELECT')
            context.view_layer.objects.active = curve_obj
            curve_obj.select_set(True)
        
        return {"FINISHED"}

    
class UTMBUILDER_OT_curve_settings(bpy.types.Operator):
    bl_idname = "utmbuilder.curve_settings"
    bl_label = "Curve Settings"
    bl_description = "Set curve properties"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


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

        floor = building.floors[building.active_floor_index]
        curves = floor.curves

        if self.curve_index < 0:
            self.report({"ERROR"}, "Invalid segment ID")
            return {"FINISHED"}
        
        if self.mode == 'SINGLE':
            self.segment_ID = -1
            self.report({"INFO"}, "Updated single curve settings")
            return {"FINISHED"}
        
        selected_curves = [curve for curve in curves if curve.is_selected]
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

        floor = building.floors[building.active_floor_index]
        curves = floor.curves
        curve = curves[self.curve_index]

        if self.mode == 'SINGLE':
            curve.is_selected = True
            title = building.name + ", Floor " + str(floor.ID) + ", Curve " + str(curve.ID)
            return context.window_manager.invoke_props_dialog(self, title = title)

        selected_curves = [curve for curve in curves if curve.is_selected]
        if len(selected_curves) == 0:
            self.report({"INFO"}, "No selected curves")
            return {"FINISHED"}
        curve = selected_curves.pop(0)
        CURVE_ATTRIBUTES_SOCKETS = tuple(k for k in gn_sockets.CURVE_ATTRIBUTES_SOCKETS
                                   if k not in ("floor_visibility", "array", "maximum_height", "ID"))
        self._before = {name: getattr(curve, name) for name in CURVE_ATTRIBUTES_SOCKETS}
        title = building.name + ", Floor " + str(floor.ID) + " all selected curves"
        return context.window_manager.invoke_props_dialog(self, title = title)

    def draw(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return 
        _, building = resolved

        floor = building.floors[building.active_floor_index]
        curves = floor.curves
        curve = curves[self.curve_index]
        if self.mode == 'BATCH':
            selected_curves = [curve for curve in curves if curve.is_selected]
            curve = selected_curves.pop(0)

        layout = self.layout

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

        floor = building.floors[building.active_floor_index]
        curves = floor.curves
        curve = curves[floor.active_curve_index]
        segment_index = curve.active_segment_index

        if len(curves) == 0:
            self.report({"WARNING"}, "No floors added")
            return {"CANCELLED"}

        if len(curve.segments) == 0:
            new_segment = curve.segments.add()
            new_segment.curve_ID = floor.active_curve_index
            new_segment.ID = segment_index + 1

        else:
            new_segment = curve.segments.add()
            curve.segments.move(len(floor.segments) - 1, segment_index + 1)
            curve.active_segment_index = segment_index + 1
            new_segment.curve_ID = floor.active_curve_inde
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

        floor = building.floors[building.active_floor_index]
        curve = floor.curves[floor.active_curve_index]
        curves = floor.curves
        segment_index = curve.active_segment_index

        if len(curves) == 0:
            self.report({"WARNING"}, "No floors")
            return {"CANCELLED"}
        
        segments = curve.segments

        if len(segments) == 0:
            self.report({"WARNING"}, "Active floor has no segments")
            return {"CANCELLED"}
        
        if segment_index < 0 or segment_index >= len(segments):
            curve.active_segment_index = max(0, len(segments) - 1)
            segment_index = curve.active_segment_index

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

        floor = building.floors[building.active_floor_index]
        curve = floor.curves[floor.active_curve_index]
        segments = curve.segments

        action = True if self.mode == 'SELECT' else False
        for segment in segments:
            segment.is_selected = action

        select = "Selected" if self.mode == 'SELECT' else "Deselected"
        self.report({"INFO"}, select + " all segments")
        return {"FINISHED"}


class URMBUILDER_OT_copy_segment_settings(bpy.types.Operator):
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

        floors, active_floor_index, active_floor = resolve._resolve_floor(building)
        curves, active_curve_index, active_curve = resolve._resolve_curve(active_floor)
        segments, active_segment_index, active_segment = resolve._resolve_segment(active_curve)
        active_segment = segments[self.segment_index]

        if self.segment_index == 0 and self.mode == 'PREV':
            self.report({"ERROR"}, "First segment cannot be merged, no previous segment")
            return {"FINISHED"}
        if self.segment_index == len(segments) and self.mode == 'NEXT':
            self.report({"ERROR"}, "Last segment cannot be merged, no next segment")
            return {"FINISHED"}
        if self.segment_index < 0 or self.segment_index >= len(segments):
            self.report({"ERROR"}, "Invalid segment ID")
            return {"FINISHED"}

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
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}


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

        floors, active_floor_index, active_floor = resolve._resolve_floor(building)
        curves, active_curve_index, active_curve = resolve._resolve_curve(active_floor)
        segments, active_segment_index, active_segment = resolve._resolve_segment(active_curve)

        if self.segment_index < 0:
            self.report({"ERROR"}, "Invalid segment ID")
            return {"FINISHED"}
        
        if self.mode == 'SINGLE':
            self.segment_index = -1
            self.report({"INFO"}, "Updated single segment settings")
            return {"FINISHED"}

        selected_segments = [seg for seg in segments if seg.is_selected]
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

        floors, active_floor_index, active_floor = resolve._resolve_floor(building)
        curves, active_curve_index, active_curve = resolve._resolve_curve(active_floor)
        segments, active_segment_index, active_segment = resolve._resolve_segment(active_curve)
        active_segment = segments[self.segment_index]
        
        if self.mode == 'SINGLE':
            active_segment.is_selected = True
            title = building.name + ", Floor " + str(active_floor.ID) + ", Curve " + str(active_curve.ID) + ", segment " + str(self.segment_index) 
            return context.window_manager.invoke_props_dialog(self, title = title)

        selected_segments = [seg for seg in segments if seg.is_selected]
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

        floors, active_floor_index, active_floor = resolve._resolve_floor(building)
        curves, active_curve_index, active_curve = resolve._resolve_curve(active_floor)
        segments, active_segment_index, active_segment = resolve._resolve_segment(active_curve)
        active_segment = segments[self.segment_index]

        if self.mode == 'BATCH':
            selected_segments = [seg for seg in segments if seg.is_selected]
            active_segment = selected_segments.pop(0)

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

    def _add_curve_element(self, curve, collection, curve_elements_gn):
        curve_object = curve.curve_object
        element = collection.objects[collection.active_element_index]
        position = element.ID
        if self.element_type == "corner_elements":
            position += len(getattr(curve, "main_elements").objects)
        obj = element.object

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

        floor = building.floors[building.active_floor_index]
        curve = floor.curves[floor.active_curve_index]
        collection = getattr(curve, self.element_type)
        active_index = collection.active_element_index if len(collection.objects) > 0 else -1

        wm = context.window_manager

        # CASE is set to empty
        if self.is_empty == True:
            wm.utmbuilder_select_object = None
            new_element = collection.objects.add()
            new_element.is_empty = self.is_empty
            collection.objects.move(len(collection.objects) - 1, active_index + 1)
            collection.active_element_index += 1

            for obj_index, obj in enumerate(collection.objects):
                obj.ID = obj_index
            
            self._add_curve_element(curve, collection, curve_elements_gn[0])
            curve.curve_object.update_tag()
            self.report({"INFO"}, "Added Empty Element")
            return {"FINISHED"}

        # CASE element is not empty
        selected_object = wm.utmbuilder_select_object
        if selected_object is None:
            wm.utmbuilder_select_object = None
            self.report({"WARNING"}, "No object provided, Element not added")
            return {"CANCELLED"}
        
        existing_objects = [obj.object for obj in collection.objects]
        if selected_object in existing_objects:
            self.report({"ERROR"}, "Object already assigned to the curve! Cannot be assigned twice.")
            return {"CANCELLED"}
        
        if selected_object.type != 'MESH':
            wm.utmbuilder_select_object = None
            self.report({"ERROR"}, "Invalid element! Only mesh objects can be added")
            return {"CANCELLED"}
        
        new_element = collection.objects.add()
        new_element.object = selected_object
        new_element.host_curve = curve.curve_object
        new_element.element_type = self.element_type
        new_element.is_empty = self.is_empty
        new_element.up_stretched = self.up_stretched
        new_element.correct_uv = self.correct_uv
        collection.objects.move(len(collection.objects) - 1, active_index + 1)
        collection.active_element_index += 1

        for obj_index, obj in enumerate(collection.objects):
            obj.ID = obj_index

        self._add_curve_element(curve, collection, curve_elements_gn[0])

        bpy.ops.utmbuilder.evaluate_building()
        wm.utmbuilder_select_object = None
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

        floor = building.floors[building.active_floor_index]
        curve = floor.curves[floor.active_curve_index]
        elements_group = getattr(curve, self.element_type)
        active_element_index = elements_group.active_element_index
        
        if len(elements_group.objects) == 0:
            self.report({"INFO"}, "No objects to remove")
            return {"CANCELLED"}

        host_curve = elements_group.objects[active_element_index].host_curve
        assigned_modifiers = [modifier for modifier in host_curve.modifiers if modifier.type == "NODES" 
                              and "UTM.Builder_CurveElements_GN" in modifier.name 
                              and gn_sockets._get_socket_value(modifier, "element_type") == self.element_type]

        self.report({"INFO"}, str(len(assigned_modifiers)))

        elements_group.active_element_index = min(elements_group.active_element_index, max(0, len(elements_group.objects) - 1))
        host_curve.modifiers.remove(assigned_modifiers[active_element_index])
        elements_group.objects.remove(elements_group.active_element_index)
        for obj_index,obj in enumerate(elements_group.objects):
            obj.ID = obj_index

        return {"FINISHED"}
    

class UTMBUILDER_OT_reorder_element(bpy.types.Operator):
    bl_idname = "utmbuilder.reorder_element"
    bl_label = "Reorder Element"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

 
    element_type : bpy.props.StringProperty(options = {"HIDDEN"})
    up_down : bpy.props.BoolProperty(
        name = "Up Down",
        description = " Switches between moving floor up or dowm the list (True for down the list, false for up)",
        default = True)

    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        floor = building.floors[building.active_floor_index]
        curve = floor.curves[floor.active_curve_index]
        elements_group = getattr(curve, self.element_type)
        elements = elements_group.objects
        active_element_index = elements_group.active_element_index

        if not elements:
            self.report({'ERROR'}, "There are no elements assigned!")
            return {"FINISHED"}

        if active_element_index == 0 and not self.up_down:
            self.report({'WARNING'}, "Element is already the first in the list")
            return {"FINISHED"}
        
        if active_element_index == len(elements) - 1 and self.up_down:
            self.report({'WARNING'}, "Element is already the last in the list")
            return {"FINISHED"}

        host_curve = elements_group.objects[active_element_index].host_curve
        assigned_modifiers = [modifier for modifier in host_curve.modifiers if modifier.type == "NODES"
                             and "UTM.Builder_CurveElements_GN" in modifier.name
                             and gn_sockets._get_socket_value(modifier, "element_type") == self.element_type]
        modifier_name = assigned_modifiers[active_element_index].name

        if self.up_down == True:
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
    index : bpy.props.IntProperty(options = {"HIDDEN"}, default = 0)
    
    def execute(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        floor = building.floors[building.active_floor_index]
        curve = floor.curves[floor.active_curve_index]
        collection = getattr(curve, self.element_type)
        selected_element = collection.objects[self.index]

        if selected_element.is_empty == True:
            self.report({"INFO"}, "Selected element is set as 'Empty'. Please disable 'Empty' and select a viable object")
            return{"CANCELLED"}
        
        wm = context.window_manager
        element = wm.utmbuilder_select_object
        if element is None and selected_element.is_empty == False:
            self.report({"WARNING"}, "No object provided, Element not added")
            wm.utmbuilder_select_object = None
            return {"CANCELLED"}
        if element.type != 'MESH' and selected_element.is_empty == False:
            self.report({"WARNING"}, "Invalid element! Only mesh objects can be added")
            wm.utmbuilder_select_object = None
            return {"CANCELLED"}

        host_curve = selected_element.host_curve
        assigned_modifiers = [modifier for modifier in host_curve.modifiers if modifier.type == "NODES"
                              and "UTM.Builder_CurveElements_GN" in modifier.name
                              and gn_sockets._get_socket_value(modifier, "element_type") == self.element_type]

        current_modifier = assigned_modifiers[self.index]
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

        floor = building.floors[building.active_floor_index]
        curve = floor.curves[floor.active_curve_index]
        collection = getattr(curve, self.element_type)
        selected_element = collection.objects[self.index]

        layout = self.layout
        if selected_element.is_empty == True:
            layout.label(text = "Selected element is set as 'EMPTY'!", icon = 'INFO')
            layout.label(text = "Disable 'Empty' if you wish to assign an object")
            layout.prop(self, "is_empty", text = "Set Element as Empty", icon = 'EMPTY_DATA', toggle = True)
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

        floor = building.floors[building.active_floor_index]
        curve = floor.curves[floor.active_curve_index]
        elements_group = getattr(curve, self.element_type)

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
    index : bpy.props.IntProperty(default = -1, options = {"HIDDEN"})

    def execute(self, context):
        if bpy.context.mode != 'OBJECT':
            self.report({'WARNING'}, "You must leave edit mode to select objects")
            return{"FINISHED"}

        if not self.element_type:
            self.report({'WARNING'}, "No element type specified!")
            return{"FINISHED"}
        
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            self.report({"ERROR"}, "No building found")
            return {"CANCELLED"}
        _, building = resolved

        floors, active_floor_index, active_floor = resolve._resolve_floor(building)
        curves, active_curve_index, active_curve = resolve._resolve_curve(active_floor)
        elements_group, active_element_index, active_element = resolve._resolve_elements(active_curve, self.element_type)
        element = elements_group.objects[self.index]

        if element.is_empty == True:
            self.report({"INFO"}, "Element is set as Empty")
            return{"CANCELLED"}    
        if not elements_group.objects[self.index].object:
            self.report({"ERROR"}, "Assigned object is not found!")
            return{"CANCELLED"}

        element = elements_group.objects[self.index].object

        bpy.ops.object.select_all(action='DESELECT')
        context.view_layer.objects.active = element
        element.select_set(True)

        return{"FINISHED"}


class UTMBUILDER_OT_elements_settings(bpy.types.Operator):
    bl_idname = "utmbuilder.element_settings"
    bl_label = "Elements Settings"
    bl_description = "Set selected elements settings"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

 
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

        floor = building.floors[building.active_floor_index]
        curve = floor.curves[floor.active_curve_index]
        elements_group = getattr(curve, self.element_type)

        if self.element_index < 0:
            self.report({"ERROR"}, "Invalid element ID")
            return {"FINISHED"}

        if self.mode == 'SINGLE':
            self.element_index = -1
            self.report({"INFO"}, "Updated single " + self.element_type + " settings")
            return {"FINISHED"}
        
        selected_elements = [element for element in elements_group.objects if element.is_selected]
        original_element = selected_elements.pop(0)
        for element in selected_elements:
            element.is_empty = original_element.is_empty
            element.empty_bounds = original_element.empty_bounds
            element.correct_uv = original_element.correct_uv
            element.up_stretched = original_element.up_stretched
        self.element_index = -1

        self.report({"INFO"}, "Updated settings to selected elements")
        return {"FINISHED"}

    def invoke(self, context, event):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return {"FINISHED"}
        _, building = resolved

        floor = building.floors[building.active_floor_index]
        curve = floor.curves[floor.active_curve_index]
        elements_group = getattr(curve, self.element_type)
        elements = elements_group.objects
        element = elements[self.element_index]

        if self.mode == 'SINGLE':
            element.is_selected = True
            title = building.name + ", Floor " + str(floor.ID) + ", Curve " + str(curve.ID) + ", " + self.element_type
            return context.window_manager.invoke_props_dialog(self, title = title)

        selected_segments = [element for element in elements if element.is_selected]
        if len(selected_segments) == 0:
            self.report({"INFO"}, "No selected elements")
            return {"FINISHED"}
        element = selected_segments.pop(0)
        CURVE_ELEMENTS_SOCKETS = tuple(k for k in gn_sockets.CURVE_ELEMENTS_SOCKETS
                                       if k not in ("object", "element_type"))
        self._before = {name: getattr(element, name) for name in CURVE_ELEMENTS_SOCKETS}
        title = building.name + ", Floor " + str(floor.ID) + ", Curve " + str(curve.ID) + ", " + self.element_type + ", all selected elements"
        return context.window_manager.invoke_props_dialog(self, title = title)

    def draw(self, context):
        resolved = resolve._resolve_building_object(context)
        if resolved is None:
            return 
        _, building = resolved

        floor = building.floors[building.active_floor_index]
        curve = floor.curves[floor.active_curve_index]
        elements_group = getattr(curve, self.element_type)
        elements = elements_group.objects
        element = elements[self.element_index]
        if self.mode == 'BATCH':
            selected_segments = [element for element in elements if element.is_selected]
            element = selected_segments.pop(0)

        layout = self.layout

        empty_column = layout.column(align = True)
        if element.is_empty == True:
            empty_column.prop(element, "empty_bounds", text = "Element Bounds", icon = 'FIXED_SIZE')

        layout.prop(element, "correct_uv", text = "Correct UVs", icon = "UV", toggle = True)
        layout.prop(element, "up_stretched", text = "Up Stretch", icon = "TRIA_UP_BAR", toggle = True)
        
        return