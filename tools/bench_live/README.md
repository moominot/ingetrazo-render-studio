# Measuring the live view

- `e2e.py`: the preview as the program runs it (panel, session, Blender) while the camera orbits; off screen, in folders of its own. `ENGINE` = eevee or cycles.
- `prep.py`: builds a live scene from a `job.json` and saves it as a `.blend`, for the next two.
- `abl.py`: what an EEVEE frame costs, taking one thing out at a time.
- `gui.py`: Blender's own window following the same camera, with either engine.

Only for measuring: nothing here is in the extension.
