# HOA comedy animation experiment

**This one wasn't really successful. It's shared as inspiration, not as something that works well.**

*An experiment, built in May 2026.*

## Why I built it

I was messing around with getting an HOA comedy to animate. At the time, which feels like ages ago, what I took away was that the most cost-effective route was having Claude run Blender with pre-built assets.

Since then, I've applied some of these lessons with newer models, which write Python scripts that animate incredibly well. I haven't gone back to the comedy yet.

## What's here

- `shots/`: scenes described as JSON, with a timeline of dialogue
- `pipeline/`: text to speech (Piper), lip sync (Rhubarb) and compositing with Python and FFmpeg
- `godot_test/` and `puppet/`: other rendering approaches I tried
- `PIPELINE.md`: the original design notes

**The comedy scene does not use Blender.** It renders with Python and FFmpeg. The Blender scripts in `pipeline/` are a separate test with a different character, and the `.blend` model they need is not included.

## License

MIT
