## Version 1.1.2

### Fixes
* Fixed bug in the miter correction being applied on splines rather than actual endpoints.

<br>
<br>

## Version 1.1.1

### Changes
* **Sync** checks every ULTEAMMATE modifier first. If one is missing its node group, it stops and names it, without changing the building.
* **Sync** skips elements that have no object and lists them in the popup. Empty elements are kept.
* **Sync** keeps elements whose type can't be read, as main elements, and lists them in the popup. It also reports a missing floor array value.
* Refreshing a building makes its elements collection again if it was deleted.
* Refreshing a building stops with a message if a node group can't be found, instead of clearing the curves' modifiers.

### Fixes
* Fixed buildings coming out empty on other computers, because the bundled asset library linked to a folder outside the addon.
* Fixed Blender crashing when linking a floor.
* Fixed linked floors losing or changing their source floor after adding, copying, removing or reordering floors.
* Fixed being able to move a source floor above a floor that is linked to it.
* Fixed floors not moving to their new height after the floors below them changed.
* Fixed **Remove Floor** ignoring the "new source floor" button. A source floor is now removed only when the button is on.
* Fixed **Stack Current Floor** and curve snapping storing the wrong floor height.
* Fixed **Live Edit** picking the wrong segment.
* Fixed batch element settings not copying Empty Bounds.
* Fixed **Sync** listing empty material slots as missing values.
* Fixed an error at the end of **Sync** when a curve was not parented to the building.
* Fixed an error when adding a curve after removing every floor.
* Fixed errors when adding, copying, replacing or removing a curve on a floor whose collection was deleted.
* Fixed an error when adding a curve to a floor whose collection is excluded from the view layer.

<br>
<br>

## Version 1.1.0

### Changes
* Adding an element inserts it right after the selected element, instead of at the end of the list.
* **Live Edit** button is disabled when it can't run, and its tooltip explains why (no floor or curve selected, linked floor, curve without an object, or no main elements).
* The extension now declares its file access in the manifest: it copies the bundled asset library to a user folder.
* **Sync** no longer stops when a modifier value is missing. It uses the default and lists every value it couldn't find in a popup.
* **Sync** finds the floors collection by name when the Construct modifier's field is empty.

### Fixes
* Fixed errors when opening floor, curve, segment or element settings after the list changed (stale or out-of-range selection).
* Fixed Blender crashing when removing the last element of a curve.
* Fixed errors when removing the last curve or element, and when removing a curve from an empty row.
* Fixed adding the first element, or an Empty element, overwriting another element's settings.
* Fixed element and segment settings being applied to the active curve instead of their own curve (affected Sync and copying floors or curves).
* Fixed errors when adding a second curve, or when a curve is missing its modifiers.
* Fixed an error when selecting the curves of a linked floor whose source floor has no curves.
* The panel and viewport overlay no longer error when no valid floor or curve is selected.
* Fixed errors when a curve or element object is hidden or excluded from the view layer. The operation now stops with a warning.
* Fixed removing a floor whose curves are hidden.
* Fixed errors when a floor's collection or the floors collection was deleted.
* Fixed errors when a ULTEAMMATE modifier was renamed or removed. Modifiers are now also found by their node group.
* Fixed errors with curves that have no length.
* Fixed the asset library path resetting while editing it in Preferences, and the panel not noticing a moved or deleted library.
* Fixed linking node groups failing when the asset library contains a damaged .blend file.
* Fixed batch element settings editing the active element instead of the first selected one, and copying every setting instead of only the changed ones.
* Fixed changing a curve's height updating the maximum height of the wrong floor.

### Cleanup
* Removed the outdated `build_release.py` from the package.
* Removed the unused thumbnail tools from the package.

<br>
<br>

## Version 1.0.2

### Changes
* Added the ability to poke faces in the `UTM.Builder_GeneratePanels_GN` modifier.

### Fixes
* Fixed critical bug with linking node group to a file. The addons is now an extension and is based on `blender_manifest.toml`, and does not have the `bl_info` anymore.
* Fixed bug with `UTM.Utility_Solidify_GN` modifier, not merging original faces with the newly extruded faces.

<br>
<br>

## Version 1.0.1

### Changes
* Added `UTM.Builder_GlassPane_MAT` and `UTM.Builder_GlassPane_SN` to help users with creating glass assets.

### Fixes
* Fixed bug with deformation on curves, causing faces to flip their normal inwards.
* Fixed bug with deformation on curves, skewing the buiding's corners.

<br>
<br>

## Version 1.0.0

### Changes
* A new **`copy_curve`** operator added; duplicates a curve on the same floor, with curve object and all properites.

### Fixes
* Object picker for `_pick_curve_object`** now rejects curves with no splines or splines with less than 2 control points.
* **`sync_from_modifier_stack`** updated corresponding to changes in the property groups and addition of new segment `is_split` property.
* Assets are always saved into an `ulteammate_assets` subfolder, even when using blender default user library location.

### Cleanup
* Reverted the removal of `select_element_object` operator in element list. The icon appears again.

<br>
<br>

## Version 0.9.9 beta

### Changes
* **Main offset** on curves offsets the spline and affects element distribution along the curve.
* Per-segment **is_split**: segments can stay unsplit (joined to the previous segment) while control points still shape the curve.
* Renamed from `merge_segments` to **`copy_segment_settings`**. `merge_segments` now copies settings to the previous or next segment.
* **Copy from Previous** / **Copy to Next** buttons in the segment settings dialog.
* `is_split` is controlled separately via `segment_settings` operator.
* **`stack_curve_object`**: new mode to snap the active curve upward; stacking logic integrated with floor height calculation.

### Fixes
* `_calculate_floors_start_height` accounts for individually stacked curves when computing floor `maximum_height`; `maximum_height` updates the CurveAttributes modifier correctly.
* Bugs and typos in `resolve_building_object` (including element list indexing).
* Segment settings dialog uses the opened segment’s index, not always the curve’s active segment.
* **`reorder_floor`** identifies the linked source floor by `linked_ID`, not by matching collections.
* **`link_floor`** does nothing when the building has no floors.

### Cleanup
* Geo nodes: reworked utilities (AngleVector, CurveDeform, CurveNormal, Displacement, etc.) and generator groups (e.g. GenerateFenestration). Builder and Utility asset libraries updated (including main offset).
* **Blender Extension** packaging via `blender_manifest.toml` (Superhive / Extensions platform); follow-up manifest fixes for registration and panel icon.

<br>
<br>

## Version 0.9.8 beta

### Fixes
* Adding a curve no longer pushes `active_curve_index` out of range.
* `_update_active_curve_index` calls `select_curve_object` with `active_curve_index`, not the curve `ID`.
* Deleting all curve geometry no longer crashes Blender; segment reassignment aborts when geometry is empty.
* Segment settings are not rebuilt when the control-point count is unchanged.
* **Add elements** assigns `up_stretched` and `correct_uv` so the first **Refresh** does not overwrite them; adding elements runs `evaluate_building`.
* Geo nodes: `random_index` affects element selection again; UI shows **Random Seed** (not “Random Index”).
* Floor visibility works again for regular and linked floors.

### Cleanup
* Builder GN asset library updated.

<br>
<br>

## Version 0.9.7 beta

### Fixes
* Batch settings for curves, segments, and elements use distinct labels (**Batch Curves Settings**, **Batch Segments Settings**, **Batch Elements Settings**).
* Batch curve, segment, and element settings abort with a message when nothing is selected.
* Settings operators’ `invoke()` handlers return `{"FINISHED"}` consistently.
* Empty elements show the empty icon in the element list.

### Cleanup
* New flat-color sidebar icon.
* **DOCUMENTATION.md** added (concepts, workflow, and interface reference).
* **README.md** and **CHANGELOG.md** updated.
* Utility GN asset library updated.

<br>
<br>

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

<br>
<br>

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

<br>
<br>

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

<br>
<br>

## Version 0.9.3 beta:

### Fixes
* Fixed bug with removing elements when there is only one element.
* Updated `build-release.py` to find the parent folder regardless of the computer and drive the repository is on.

<br>
<br>

## Version 0.9.2 beta:

### Fixes
* Changed floor offset to three separate properties: `main_offset`, `floor_offset` and `ceiling_offset`. Curve's ceilings and floors can now be separately controlled.

### Known Limits
* Main offset in intended for the elements instancing, but is requiring a bit more thought and is currently not available.

### Cleanup
* Asset library updated.
* Replaced old icon with new ULTEAMMATE Builder icon.

<br>
<br>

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

<br>
<br>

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
