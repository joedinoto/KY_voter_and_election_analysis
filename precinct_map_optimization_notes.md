# Optimizing the 2026 Kentucky Precinct Explorer Map (31 MB → 5.7 MB)

## Overview
To deploy `ky_2026_precinct_explorer.html` smoothly on GitHub Pages (`docs/precincts.html`), the map generation pipeline (`python scripts/build_interactive_precinct_map.py`) was refactored to eliminate duplicate GeoJSON geometry serialization across the four election layers and round WGS84 coordinates to 5 decimal places (~1.1 m precision). This reduced the standalone HTML file size by **~81.6% (from 31 MB down to 5.7 MB)**.

## Debugging Log: Browser Console Errors & Resolutions
Refactoring a ~400-line embedded JavaScript block inside a Python `f"""..."""` string produced several sequential browser console (`F12`) errors before reaching a clean build:

| Browser Console Error | Root Cause | Resolution |
| :--- | :--- | :--- |
| `Uncaught SyntaxError: expected expression, got ')'` | Automated regex replacement of `.setStyle(getPinnedStyle(idx));` left a stray closing parenthesis (`recolorAllPolygons(););`). | Removed the duplicate `);` inside `refreshTable()`. |
| `Uncaught SyntaxError: missing ) after argument list` | Replacing `.setStyle(...)` inside a single-line arrow function without braces (`pinnedLayers.forEach(lyr => lyr.setStyle(...);`) stripped the closing `)` of `.forEach(...)`. | Removed the redundant `forEach` reset line since `refreshTable()` already calls `recolorAllPolygons()`. |
| `Uncaught ReferenceError: getFillForMargin is not defined` | `recolorAllPolygons()` ran on page load before its color-interpolation helpers (`JS_PALETTES`, `interpHex`, `getFillForMargin`, `getLayerVal`) were defined. | Inserted the color-scale helper functions directly above `recolorAllPolygons()`. |
| `Uncaught InternalError: too much recursion` | A broad `.setStyle(...)` replacement matched a call *inside* `recolorAllPolygons()` itself, causing `recolorAllPolygons()` to call itself infinitely inside `eachLayer()`. | Restored explicit `lyr.setStyle(...)` calls inside `recolorAllPolygons()`. |
| `Uncaught SyntaxError: missing ) after argument list` | `document.querySelectorAll("input[name="ky_race_layer"]")` used unescaped double quotes inside a double-quoted selector string. | Changed inner attribute quotes to single quotes (`'ky_race_layer'` and `'radio'`). |
| `Uncaught ReferenceError: layer_names_js is not defined` | Escaping JS braces (`{` → `{{`) inside a Python `f"""..."""` template accidentally double-braced `{layer_names_js}` to `{{layer_names_js}}`, outputting literal variable names instead of evaluated values. | Restored single braces `{layer_names_js}`, `{map_var}`, `{layer_var}`, and `{county_options_html}` for Python f-string interpolation. |

*(Note: Yellow `MouseEvent.mozPressure` and `MouseEvent.mozInputSource` warnings in Firefox originate inside Leaflet's internal event normalizer and are harmless.)*

## Best Practice for Future Folium + Custom JS Scripts
To avoid brace collisions between Python f-strings and embedded JavaScript, use a plain triple-quoted string (`"""..."""` without the `f` prefix) and inject Python variables via explicit `.replace("__PLACEHOLDER__", value)` calls.
