## Version 0.9.6 beta

### Changes
* A new select_curve_object added to select a specific curve object. The icon is removed from the UI. Operator is called by the `floor.active_curve_index` update function.
`replace_curve_object` is also removed from UI.
* `select_floor_curves` can now only select ALL floor curves.

### Fixes
Fixed a small bug in element settings.

### Cleanup
* Reordered curves list by the location[2] + height, so the highest reaching curve is on top. Makes easier to see the curve that effects the floor's `total_height`.
* Curve settings operator panel now shows the reaching height.
* UI list for curves now shows reaching height.


## Version 0.9.5 beta:

### Changes
* Added again mode for settings operators of curve, segment and element. User can set properties for each segment separately, or batch for all.
* `evaluate_building` now exits and returns to edit mode, if called while in edit mode.

### Fixes
* Fixed Live Edit issues with endpoints. Also not drawing indices for end endpoints on non cyclic splines.
* Fixed a problem with geo nodes regarding every point as possible segment. It is now disregarding end endpoints on non cyclic splines.
* Fixed s problem with geo nodes up stretching elements higher than their lowest point, it the origin is lower than the lower geometry.


### Cleanup
* Changed `Utilities` to `tility` in the asset library files.
* Update function of `curve_segment` `_get_active_curve()` gets active curve. Active curve is not necessarily the curve that owns a segment. Adding one line in evaluate_building makes it so the the active floor is set by the curve's floor ID. Also added curve_ID property to segments.


## Version 0.9.4 beta:

### Fixes
* Fixed bug with building settings operator not actually getting the correct building data.
* Fixed bug with renaming building.

### Cleanup
* Selecting a different floor now also selects the floor's active curve object. In Live Edit mode it means that the curve switch automatically and the user does not need to select the new curve manually.
* `evaluate_building` now sets the floor's floor_inset and ceiling_inset so that the modifier will not restart everytime.

* `element_ID` property was updating the elementID modifiers, without the modifiers needing them (the `Element ID` geo nodes input is controled by the segment `element_index` property, not by the element itself).
* Solved a bug where a segment would get an unrealistic ID number. The issue may correspond to the element ID redundant update, though more investigating required.

* Live Edit buttons now show continuous pressed state when on live edit, so that it is clear the user is in live edit mode.


## Version 0.9.3 beta:

### Fixes
* Fixed bug with removing elements when there is only one element.
* Updated `build-release.py` to find the parent folder regardless of the computer and drive the repository is on.


## Version 0.9.2 beta:

### Fixes
* Changed floor offset to three separate properties: `main_offset`, `floor_offset` and `ceiling_offset`. Curve's ceilings and floors can now be separately controlled.

### Known Limits
* Main offset in intended for the elements instancing, but is requiring a bit more thought and is currently not available.

### Cleanup
* Asset library updated.
* Replaced old icon with new ULTEAMMATE Builder icon.


## Version 0.9.1 beta:

### Fixes
* Fixed updating materials from looking at `Socket_##` to looking at `socket_name` as a string, matching ng_sockets.py dictionaries.
* Fixed issue with `add_curve_object`, reordering curves when there is only one curve and reaching index out of list bounds.
* It is also reseting `name` property to `""`.
* Fixed curves height jumping to high.

* `up_stretched` and `corrrect_uv` now work on corner elements (bug fix).

### Cleanup
* On Geo Nodes side: Utility library updated. `CurveToSegments` can now split or skip on per point basis. 
* Added .mcp file for blender - cursor. bridge


## Version 0.9.0 beta:

### Fixes
* `sync_from_modifier_stack` saves element selection settings per segment, as those settings are now per segment and not per curve.
* `sync_from_modifier_stack` saves linked_ID, the new property for linked floor to document the ID of source floor they were linked from.

### Cleanup
* Prefenreces show correct masaage if not asset library recognized: `"Asset library is not recognized"`
* Removed `_set_attribute_driver()` function from `main/operators.py`. Drivers are not used in the plugin anymore.
* Blender version dropped to 5.2 instead of 5.3. Addon not using any 5.3 exclusive features at the moment.

### Known Limits
* Corner Elements currently only have the ability to be randomly selected. Option to choose between `SEQUENCE0`, `RANDOM` and `INPUT` like Main Elements to be added in future updates.
* Viewport GUI can show elements added to a curve, but will only take effect on segments set to select method `INPUT`. More comprehensive viewport GUI panel will be implemented in future updates.
