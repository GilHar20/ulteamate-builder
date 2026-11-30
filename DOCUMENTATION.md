# Asset library setup

The add-on registers an asset library named **ULTEAMMATE** in Blender’s File Paths.

1. Open **Edit → Preferences → Add-ons → ULTEAMMATE Builder** (expand the add-on).
2. Set **Asset Library Path** if needed (default uses Blender’s user Assets folder).
3. Click **Register Asset Library** or **Update Asset Library** to copy node groups and category files into the library folder.

If the library is not registered, the **ULTEAMMATE** sidebar panel shows a warning and a shortcut to the addon's preferences for proper library setup.

# Quick start

Open the **3D View** sidebar (press **N**) → category **ULTEAMMATE** → **ULTEAMMATE Builder**.

1. **Add New Building**: Creates a new base object with first floor and one circular curve. Creates collection hierarchy.
2. **Floor**: Use **Floors** list **+** to add floors. You can select the active floor to work on as needed. The **gear** icon is floor settings, you can array a floor upwards.
3. **Curve**: On the active floor, use **+** button to add a curve object. You can either create or pick an existing curve object. The **gear** icon is curve settings. You can control height, floor and cieling generation and materials.
4. **Elements**: On the active curve, use **+** button to add an element and choose its settings. You can change settings later by pressing the **gear** icon element settings. You can control element's reaction to  curve's height and stretching, you can set element as **empty**.
    The two types of elements:
    1. **Main Elements**: Elements to be arrayed accros the spline. Make up the majority of the building.
    2. **Corner Elements**: Elements to be placed at the ends of segments. This will trim curve length, reducing the space for **main elements**.
5. **Refresh**: Sometimes results may be unexpected. Click **Refresh** to recalculate the entire building.

6. (**Optional**) Press **Live Edit** for selecting elements per segment while in edit mode. This will react to the current control point selection. Currently only works for segment with **INPUT** set as their **Select Method**

#Interface

This section lists all buttons in the order they appear. **Refresh** and **Live Edit** are repeated on the Floors, Curves, and Main Elements headers. They are the same operators each time, repeated only for convenience and ease of reach.

##Panel header

**Preferences** (gear icon in top right), Opens Builders **Preferences**.
If the asset library is missing, the panel will only show an error massage, and another button **Open Addon Preferences**. That is the same operator as the gear. The gear icon is shown at all times.

In the preferences:
- **Asset Library Path** is the asset library installation folder. It is blender's default location unless specified otherwise.
- **Register Asset Library** adds the **ULTEAMMATE** asset library folder into **Asset Library Path** location, then copies the .blend file into it.
- **Update Asset Library** rewrites the .blend files in the library even if it is already registered. This is meant for updates.

##Building Setup

- **Add New Building** creates the constructor base object, adds one floor with one curve set to only generate a floor mesh. It does not add any elements to the building. The output only serves as the starting point.

- **Remove Building** will remove the constructor object, but all objects (curves and mesh elements) and collections will stay in the file. The addon will request confirmation before execution. The panel will no longer recognize the object as a building.

- **Refresh** recalculates the entire building, from the groud up. It is good when results are unexpected.

- **Sync from Modifers** is shown only when no valid building is selected. Reads the building data back from the modifier stack on the selected object. When moving the .blend file to another computer without the addon installed, it may be needed to read the building again from the modifier stack.

**Building Settings**  shows a popup for the active building settings:
- **Building Name** will change the name of the base object to `name` + "_Constructor";
- **Building Collection** is the collection where the **Floor Collection** and **Elements Collection** are placed;
- **Floors Collection** is the collection that holds every floor's **Curves Collection**
- **Elements Collection** us the collection that holds ALL elements assigned to any curve on the building.

**Select Constructor** (the mouse cursor icon next to **Building Settings**). Shown when the active object is a curve in the building and not the base object. Selects the actual base object.

## Building settings
### Floors

The floors are ordered last-to-first, highest floor highest in the list. Click a row to make that floor active. A linked floor is marked with a **link** icon (chain) and the label `Floor ## -----`.

- **Refresh** - look up **Refresh** in the **Floors** section.
- **Live Edit** - look up **Live Edit** in the **Main Elements** section.

On every floor row there are three operators:
- **Floor Settings** (**gear** icon) shows a popup with the floor’s curves collection and **Number of Levels**. **Number of Levels** is the array count.
    -  Linked floor cannot be arrayed.
- **Select Floor Curves** selects all curve objects on that floor. 
    - On a linked floor, it selects the source floor’s curves.
- **Floor Visibility** (eye icon) hides that floor curves. It will keep the floor height and will only hide the mesh.

On the right side of the floors list:
- **Add Floor** (`+`) inserts a floor directly after the active one and creates a new **Curves collection** (it will be assigned as a child of the building's **Floors Collection**).
- **Remove Floor** (`−`) deletes the active floor. It will delete the **Curves Collection** but will not delete the cuve objects. The curve objects will stay in to scene in the building collection., but will no longer effect the building.
    - A linked floor is removed immediately.
    - When trying to delete a source floor (other floor are linked from this floor), a prompt will popup asking to make the closest linked floor the new source floor. Confirm to continue, or cancel to keep the floor.

- **Move Floor Up** / **Move Floor Down** (arrow buttons beside the list) move the active floor in the list up or down. This will also move the floor position and height in the building.
    - A linked floor cannot be moved below its source floor.

- **Duplicate Floor** (copy icon under the arrows) make a new exact copy the active floor, including its curves, segments, and elements. The new copy is placed right after the active floor.
- **Link Floor** (the **link** (chain) icon under the arrows), adds a floor that instances the active floor’s **Curves Collection**. If the active floor is itself linked, the new floor links to the original source floor.

If the floor is arrayed:
- **Show Array** (disclosure triangle) draws a new row for every array level of the floor.
- **Split Array Level** (showing for every floor level) cuts the array at that level and turns the upper levels into a new floor with copied curves and the remaining number of levels.
    - Result is two floor, exact copies but independant of one another, occupying the same height in the building.

If the floor is linked:
- **Realize Linked Floor** (The broken-link icon) copies the source floor and makes it an exact independant copy. Only shown on linked floors.

Under the list, five stack buttons set curve height (`location Z`):
- **Stack Floors.** Stacks every floor on the one below it, will not change the curves height inside the floor.
- **Stack Floors & Curves** stacks ALL floor AND the curves inside each floor.
- **Stack Floor Curves** stacks the curves ONLY inside the active floor so each one sits on the curve below.
- **Snap Curve** sets the active curve z value onto the curve below it. Does nothing if it is already the lowest.
- **Flatten current Floor** sets every curve on the active floor to that floor’s start height.

> <h4> On a linked floor, the stacking operators are not shown. All other operators ans settings are not shows either. The panel ends here.

<br>

### Curves

The list shows the active floor's curves. Every roe display the curve object name and its reaching height (`location Z` + `curve.height`), highest first.

- **Refresh** - look up **Refresh** in the **Floors** section.
- **Live Edit** - look up **Live Edit** in the **Main Elements** section.

On every curve row there are:
- **Select Curve** (checkbox icon in the start of the row) marks the curve for batch editing.
- **Reaching height** (read only) a label that shows how high is the curve reaching. This is the z value of the curve plus the curve's height (`location[2] + curve.height`).
- **Curve Settings** (gear icon) shows a popup for that curve's settings.
    - It will automatically check the curve as marked (**Select Curve**)

On the right side if the curves list:
- **Add Curve** (`+`) opens **Add Curve Object** panel. You can choose to create a new curve object and its name, or select an existing object.
    - **Create** makes a new Bezier circle, scaled up, parented to the building, placed at the floor’s start height, and switches to Edit Mode. You can type a name first.
    - **Select** assigns an existing curve object. It must be a curve, and it cannot already belong to another building.
    - NOTE! It is possible eo duplicate (`shift + D`) a curve object, and assign it to a new curve listing. It may look like the curve has been fully copied, as the modifiers are kept on the object. But the new listing will not have the same settings, and a refresh will remove the modifier and reset the curve object's modifiers.
- **Remove Curve** (`−`) removes the active curve from the floor. The curve object is kept in the building collection, unparented from the base object, with its modifiers cleared.

Below the curves list:
- **Select All** / **Deselect All** marks or clears all curve in the list. Batch editing uses this selection to update only marked curves.
**Batch Segment Settings** opens the same popup as **Curve Settings**, though it will update the seetings onto ALL other selected curves.

The curve settings popup shows:
- **Curve object name**
- **Reaching height** (read only) same lable as in the row.
- **Height** is the verticle space the curve is occupying. Later, elements can be set to stretch and fill that height value.
- **Floor/Ceiling**: controls generation of floor and ceiling. Four option: `None`, `Bottom`, `Top`, or `Both`.
- **Extrude Thickness** for a floor and a ceiling separately, if set to generate.
- **Floor Shrink/Expand** when a floor is generated
- **Bottom Extrude Offset** when a floor is generated
- **Ceiling Shrink/Expand** when a ceiling is generated
- **Top Extrude Offset** when a ceiling is generated
- **Top Material** sets the material for the up facing faces of the floor and ceiling
- **Sides Material** sets the material for the horizontal facing faces of the floor and ceiling
- **Bottom Material** sets the material for the down facing faces of the floor and ceiling

### Segments

Curves are split to a number of segments, by the number of control points. Segments are the spans between control points on the curve geometry. If the curve is non cyclic, the end endpoints are ignored, as there is no next point to create the next segment.
Segments are rebuilt when you press **Refresh**.

- **Refresh** - look up **Refresh** in the **Floors** section.
- **Live Edit** - look up **Live Edit** in the **Main Elements** section.

- **Show Segments Grid** switches the segments grid view on and off.
- **Columns** controld how many segments appear on one grid row.

Each segment appera with a **Select Segment** button with the segment number on it, and a **Select Segment** operator aligned the the right.
- **Select Segment** (checkbox icon in the start of the row) marks the segment for batch editing.
- **Segment Settings** opens that segment's settings panel, and automatically selects it.

Below the segments list:
- **Select All** / **Deselect All** marks or clears all segments in the grid. Batch editing uses this selection to update only marked segments.
- **Batch Segment Settings** opens the same popup as **Segment Settings**, though it will update the seetings onto ALL other selected segments.

The segment settings popup shows:
- **Fit Method** controls how elements conform the the spline. Three options: `Original`; `Fit`; `Fixed`:
    - `Original` will distribute elements with their original size, and will cut last element on splin'es end if it does not fit perfectly;
    - `Fit` will try to fit the most adequate number of elements, with minimal scaling;
    - `Fixed` will dstribute an exact number of elements, based on another value of `fixed_number`.
- **Fixed Number** controls the exact number of elements to distribute, shows only if `fit_method` is `Fixed`.
- **Select Method**: Controls selection of the curve's elements in the currrent segment. Three options: `Sequence`; `Random`; `Input`:
    - `Sequence` will choose the elements in the ordered assigned by the user. Will loop thorugh the seqeunce repeatedly. Can be offset by `sequence_offset`;
    - `Random` will randomly select elements, seed can be changes by `random_index`;
    - `Input` will choose only one elements' selected by the user through `element_index` (shows as **Input Index**).
- **Element per Segment** makes the selection work per segment. A segment set with `per_segment` will only get one element. It will be assigned sequentially or randomly based on segment number, `fit_method` and corresponding settings (see below). Only shows when `fit_method` is not `Input`.
- **Sequence Offset** can offset the sequence selection. Only shows when `fit_method` is `Sequence`.
- **Random Index** sets seed for random selection. Only shows when `fit_method` is `Random`.
- **Input Index** selects a speciofic element for the segment. Only shows when `fit_method` is `Input`.
    - **Input Index** can be controlled thorugh viewport UI when in **Live Edit** mode. See more on **Live Edit** in the top of the documentation.

<br>

> <h4> All elements properties are unified for every type of element. Currently available elements types are **Main** and **Corner** elements.

### Main Elements

The elements that are distributed along the curve's length. An empty element will occupy  a length on the curve with no geometry, and labeled with its index and `Empty Element`.

- **Refresh** - look up **Refresh** in the **Floors** section.
- **Live Edit** allows selecting elements per segments in real time in the viewport. Selection of control points will correspond to segments, meaning this also works as a batch operator.
    - This currently only works on segments with `select_method` set to `Input`. Changing `select_method`, `fit_method` and other settings is planned.

On every element row there are three operators:
- **Select Element** (checkbox icon in the start of the row) marks the element for batch editing.
- **Element Settings** (gear on a row) shows a popup for that curve's settings.
    - It will automatically check the element as marked (**Select Element**)
- **Select Element Object** selects the element object in the viewport.
    - It will not do anything if element `is_empty` is true.
    - You can not select an element when in edit mode.
- **Replace Element Object.** replaces the element object with another object.
    - An empty element cannot be replaced (empty element does not own an object. Check **Element Setting** section below).

On the right side of the elements list:
- **Add Element** (`+`) operator to assignb a new element. Opens **Element Settings** menu as part of the assigning proccess.
    - NOTE that the addition of the element is implemented as a modifier on the host curve.
**Remove Element** (`−`) removes the active element from the list and deletes its corresponding modifier on the curve.

- **Move Element Up** / **Move Element Down** (arrow buttons beside the list) move the active element in the list up or down. This will also change the order of the element in the sequence, effecting the `Sequence` sequence mode in `fit_method`.

Below the elements list:
**Select All** / **Deselect All.** marks or clears all elements in the list. Batch editing uses this selection to update only marked elements.

**Batch Segment Settings** pens the same popup as **Element Settings**, though it will update the seetings onto ALL other selected curves.

- **Set Element as Empty** sets the element as a bounding box with no faces. It will occupy a length on the curve based on its size, but will not be visible.
> The segment settings popup shows different settings if the elemtn is set to empty or not.
- If `is_empty`:
    - **Empty Bounds** (X, Y, Z) controls the size of the bounds. Most important is the `X` component resposible for the length occupied on the curve.
- If `is_empty` is off:
    - **Correct UVs** scales the UV attribute of the mesh to compensate the stretching along the curve. 
    - **Up Stretch** scales the mesh upwards to match the curve's height.



### Corner Elements

The elements that are placed at the start and end of segments. These trim the segment and shorten the length left for main elements.

> **Corner Elements** `fit_method` is currently always `Original`. There is no option for scaling. Such option may be added in the future.
> **Corner Elements** `select_method` is always `Radnom`. Option to switch is planned for the future.
> More elements types are planned to be added in the future.