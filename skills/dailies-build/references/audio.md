# Audio (untested until v0.2)

`voiceover.mode` in the storyboard picks the path.

- **own** (default): the user records the lines in each scene's `vo` (at most 12 words each). Ask for one file per scene named `<scene-id>.wav` or a single take with timestamps; place them in `.dailies/<slug>/media/`.
- **tts**: use the `voiceover` skill from `mojomast/open-higgsfield-skills` (Chatterbox) in the same Colab session as any AI shots, one clip per scene, then download.
- **none**: captions only; the animatic and final show `vo` text as burned-in captions.

Music (`music.mode`): `none` (default), `library` (a licensed file at `music.path`) or `generated` (`music-sfx` skill, same repo, same Colab session). Duck music under speech and check the licence of any library file.

Captions come from the scenes' `vo` lines timed to scene starts; export `.srt` (see `export.md`). Voiceover text is already number-checked by `validate.py`; do not edit the words afterwards without re-running the gate.
