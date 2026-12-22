'''
Entry point of the ULTEAMMATE Builder extension.
Registers the icons, utilities, main and viewportgui packages in order.
'''


from . import icons
from . import main
from . import viewportgui
from . import utilities



def register():
    icons.register()
    utilities.register()
    main.register()
    viewportgui.register()



def unregister():
    viewportgui.unregister()
    main.unregister()
    utilities.unregister()
    icons.unregister()



if __name__ == "__main__":
    register()
