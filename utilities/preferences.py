'''
Add-on preferences: the asset library path and its setup buttons.
'''


import bpy
from . import asset_library_setup as asset_library



class UTMBUILDER_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__.rpartition(".")[0]

    asset_library_path : bpy.props.StringProperty(
        subtype = 'DIR_PATH',
        name = "Asset Library Path",
        description = (
            "Folder for the ULTEAMMATE asset library."
            "Files are stored in a ulteammate_assets subfolder."
        ),
        default = "",
    )


    def draw(self, context):
        
        layout = self.layout
        box = layout.box()

        if asset_library.asset_library_is_registered():
            box.label(text = "Asset library is set up correctly", icon = 'INFO')
            box.prop(self, "asset_library_path", text = "Asset library Path")
            box.operator("utmbuilder.setup_asset_library", text = "Update Asset Library", icon = "FILE_REFRESH")
            return
            
        box.label(text = "Asset library is not recognized", icon = 'ERROR')
        box.prop(self, "asset_library_path", text = "Asset library Path")
        box.operator("utmbuilder.setup_asset_library", text = "Register Asset Library", icon = "FILE_REFRESH")
