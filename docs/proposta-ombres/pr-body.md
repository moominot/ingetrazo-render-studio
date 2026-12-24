<!-- claude-projects-attribution: {"github_login":"moominot"} -->
_Requested by **Toni** · [project thread](https://claude.ai/code/project/chan_01BuyuQ2ZxkYVjCgkzvW2K4d?thread=cmsg_01BuyuQ2ZxkYVjCgkzvW2K4dWH6KGudAdzVdXosV7KTAmV)_

## What does this PR do?

In a video of the scenes (File ▸ Export ▸ Scenes as Video, #1342), only the camera moves between two scenes. When they have different hours or dates, the shadows keep the first scene's sun for the whole glide and jump on arrival.

With this change, the sun goes from one to the other along with the camera, with the same soft start and stop. An `.mkv`, a PNG sequence and the AI bridge's `export_video` all do it.

- The clock goes straight from one hour to the other, backwards if the second is earlier. The date moves separately, by the short way round the year, so going from March to June is not three months of days and nights.
- The shadows' darkness goes along too.
- If either scene has shadows off, or both have the same date, hour and darkness, nothing changes from today. Layers, style and section still change on arrival.
- `scene.version` is not bumped on every frame, so the model's caches are not rebuilt; only the shadow map is redrawn.
- Nothing new is saved in the `.igz`, and there are no new options or strings.

Two things I left out, and can add if you want them:

- **Play and the on-screen glide** still change the shadows on arrival. Moving them there would redraw the shadow map on every frame while the user watches, which may be slow on big models.
- **A checkbox** in the video options to keep the old jump.

If the sun sets on the way, the model is shown fully lit from then on, as it is today with the sun below the horizon (#1930).

## Related issue

None. It builds on #1342.

## How was it tested?

- `tests/test_video_shadows.py`: every frame's position between scenes, the sun's path without jumps, the short way round the year, a sunset, the cases where nothing must change, and both exports leaving the user's shadows as they were.
- Exported `examples/arco-yanque.igz` from 9:00 to 16:00 with and without the change (below).
- Ran the 127 test files that touch scenes, shadows, the sun or video (2,700 tests, offscreen on Linux). One failed, `test_view_layouts.py::test_the_tolerance_comes_from_the_settings`; it fails the same way on `main` when run after the same files, and passes alone. I did not run the whole suite locally.

- [ ] Ran `python -m pytest -m "not slow"` locally and it passes.
- [x] Added or updated tests for this change.
- [ ] Tested manually in the application.

## Screenshots

Two instants of the same glide, 9:00 to 16:00: `main` above, this branch below.

![Before and after](https://raw.githubusercontent.com/moominot/ingetrazo-render-studio/f2cc59b02fb2086d4c4b6f4d65a4e76ab2482801/docs/proposta-ombres/before-after.png)

[Video, before and after](https://raw.githubusercontent.com/moominot/ingetrazo-render-studio/f2cc59b02fb2086d4c4b6f4d65a4e76ab2482801/docs/proposta-ombres/before-after.mp4)

## Checklist

- [x] Code is in English (comments, variables, commit messages).
- [x] My PR description is clear and written in English.
- [x] UI strings use `i18n/` (there are no new ones).
- [x] I have read [CONTRIBUTING.md](CONTRIBUTING.md).

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01Ur1GqagSwpD1AMVX2ABPpw
