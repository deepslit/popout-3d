# popout-3d · naked-eye 3D pop-out videos

**English** | [简体中文](README.zh-CN.md)

Turn a theme or your own artwork into a 3-second video where the subject bursts out of a photo frame toward the viewer. The canvas is pure white, so on a white feed it looks as if the subject leaves the post.

<p>
<img src="docs/demo_cat.webp" width="180" alt="Cat pouncing out" />
<img src="docs/demo_claude.webp" width="180" alt="Character offering a flower" />
<img src="docs/demo_town.webp" width="180" alt="Boat in a rainy water town" />
<img src="docs/demo_whale.webp" width="180" alt="Whale and wave" />
<img src="docs/demo_noodle.webp" width="180" alt="Noodles lifted to the camera" />
</p>

## Use

Tell your agent:

> Install the skill https://github.com/deepslit/popout-3d and make a naked-eye 3D video of a shiba inu jumping at the camera.

Works with or without an image generator: the agent generates the layers, or hands you copy-ready prompts, or uses your own artwork (transparent, or on flat green / blue / magenta) without redrawing it. You approve a still layout before any video is rendered.

## Output

`video_3s.mp4` (1080×1440, 3 s), `cover.png` (the last frame) and post copy. Converting the video to a live photo and publishing happen on your phone.

## Requirements

Python 3.8+, numpy, Pillow, opencv-python, and ffmpeg (or `imageio-ffmpeg`). No GPU needed; about 30–80 s per video on a 16-thread desktop.

```bash
python scripts/check_env.py
python scripts/run_pipeline.py --scene examples/cat/scene.json --stage all
```

The SkillHub package is text only; `python scripts/fetch_examples.py` downloads the example pictures.

## Limits

This is layered 2.5D animation (lunge, approach, swing, regional sway, particles). Water and hair are simulated with small deformations; nothing performs new actions. Use a video model when you need real motion.

## License

MIT. Example pictures are AI generated; the `claude` example is fan art of a Claude persona and is not affiliated with Anthropic.
