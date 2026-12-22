'''
Registers the floating elements panel in the 3D Viewport.
'''


import bpy
from . import operators


classes = [
    operators.UTMBUILDER_OT_viewport_panel,
]


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    operators.UTMBUILDER_OT_viewport_panel.shutdown()
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
