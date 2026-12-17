# Prompt-driven liquid glass cards

Latest design: `renders/vanish_noir_1080p.mp4`, an 18.5-second 1920 × 1080 / 60 fps film. Its editable plan is `specs/vanish_noir.json`. The `velvet` background produces soft moving silver light and a darker moving silhouette on black, visible and blurred through charcoal glass. Render with:

```sh
.venv/bin/python liquid_video.py render specs/vanish_noir.json --output renders/vanish_noir_1080p.mp4
```

Typography now uses the bundled Inter variable font with explicit `weight`, `tracking` and `leading` controls. The font's optical-size axis is set separately for labels and display type. Text textures are authored at twice their export dimensions, premultiplied before filtering, and mipmapped for stable sampling during panel movement. Text stays independent of the backdrop blur. The font is redistributed under its included SIL Open Font License in `assets/fonts/OFL-Inter.txt`; source: [Inter](https://github.com/rsms/inter).

The default `size` remains a fraction of card width. New local plans may omit weight/tracking/leading; existing plans remain valid. A supplied weight takes precedence over bold. Keep short copy and generous margins; increasing resolution alone does not fix weak hierarchy or overcrowding.

`liquid_video.py` is the second renderer in this project. It follows the supplied Trips & Routes reference: rounded refractive cards over a moving background, with independently staggered text and smooth panel changes. The original ring-based `main.py` remains available.

Watch the rendered example: `renders/vanish_glass_cards.mp4` (18.5 seconds, 1280 × 720, 60 fps). It uses the animated schematic city background selected for this test. No external service is needed to render JSON specifications.

## Give the prompt to this chat

For example:

> Make a 20-second Vanish promo with five glass cards. Start with friends choosing a game zone, then a hider disappearing, seekers getting a clue, the hunt, and a closing Vanish card. Use cyan and violet accents. Use the animated city background. Keep copy short.

The assistant reads `PROMPT_TO_VIDEO.md`, creates a JSON plan in `specs/`, and renders it. The plan contains scene count, duration, background clips and source offsets, every text and graphic element, layout, blur, tint, refraction and timing. You can then ask to revise a particular card without redesigning the whole renderer.

## Render or inspect a specification

From this project folder:

```sh
.venv/bin/python liquid_video.py validate specs/vanish_cards.json
.venv/bin/python liquid_video.py render specs/vanish_cards.json --output renders/vanish_glass_cards.mp4
```

Fast preview and still frame:

```sh
.venv/bin/python liquid_video.py render specs/vanish_cards.json --width 960 --fps 30 --output renders/cards_preview.mp4
.venv/bin/python liquid_video.py render specs/vanish_cards.json --still 10.5 --output renders/card.png
```

The output video gets a neighboring JSON file with the exact normalized plan used for the render. `--still` can seek directly into a supplied background clip. Height follows the original aspect ratio unless `--height` is supplied. To change aspect ratio, author the plan's width, height and card layout together.

## Use your own footage and audio

In a scene, replace `"background": "city"` with a local video path. Relative paths are resolved against the specification's folder. Set `background_start` to the desired source time. Clips loop to fill the scene and are cover-cropped to the output frame. To preserve continuity across cards, use the same clip and advance the offset by each preceding scene duration. Different clips crossfade during the transition.

Set the top-level `audio` field to a local soundtrack path to add AAC stereo/audio encoding with opening and closing fades. If empty, output is silent, like the supplied reference. Video-source audio is intentionally not mixed automatically.

## Optional standalone prompt command

The direct planner uses the OpenAI Responses API with a strict JSON schema. It requires an API key in `OPENAI_API_KEY`, a model supporting structured outputs selected through `--model` or `OPENAI_MODEL`, and API access/billing. No key is needed when this chat writes the specification. No credentials are stored in this project.

```sh
.venv/bin/python liquid_video.py plan \
  --prompt "Make an 18-second Vanish promo with four glass cards over the animated city." \
  --model YOUR_MODEL_ID \
  --output specs/generated.json \
  --render
```

Use `--prompt-file brief.txt` for a longer brief. Repeat `--background /absolute/path/clip.mp4` to make real clips available to the planner. The model receives the prompt, schema, planning guide and supplied path names; it does not receive or visually inspect the footage. The planner may choose only supplied paths or `city`. Source footage generation and automatic stock-footage search are not included. This chat can inspect clips and plan around their actual visuals.

The API planner is implemented but was not tested against a live account in this session. Its response handling is tested with a local mock. [Official structured-output API documentation](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses).

## Reference study

`reference/ANALYSIS.md` records the seven card designs, approximate timing, material observations and transition breakdown. `reference/frames/` contains 52 representative reference frames at two frames per second. The three `sheet_*.jpg` files show the whole reference; `transition.jpg` samples a card transition at ten frames per second. `glass_detail.png` preserves a full-size material example. `reference/full/` contains every source frame at 640 px width, timestamp metadata and contact sheets.

Repeat the study, or extract every source frame:

```sh
.venv/bin/python analyze_video.py "/path/to/reference.mp4" --output reference/new_study
.venv/bin/python analyze_video.py "/path/to/reference.mp4" --all-frames --output reference/all_frames
```

## Implementation and limits

`shaders/cards.frag` uses a rounded-rectangle signed distance field, edge normals, rim highlights, an exterior shadow, screen-space magnification and edge refraction. Two separable GPU blur passes soften the actual moving background under the panel. Text is composited afterward and stays sharp. Panel dimensions interpolate with eased timing; the first panel settles with a damped spring. Individual content layers glide up and fade in on their own schedule.

Supported card content: text, pins, schematic routes, dividers and stylized progress tracks. Text wraps and shrinks within its declared box; validation rejects copy that cannot fit. This version supports one glass card at a time, up to 16 independently animated content elements, and up to 30 scenes. It does not reproduce Premiere's renderer exactly, perform physical volumetric glass simulation, or generate arbitrary footage from text. The same background footage is visible inside and outside the glass; separate embedded media elements are a future extension.

Run the focused checks with `.venv/bin/python -m unittest discover -s tests -v`. They cover invalid plans, typography overflow, mocked prompt planning, video decoding/looping and rendering across a scene boundary.
