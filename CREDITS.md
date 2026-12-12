# Credits

Asset Creator vault by **@zen** (Discord: megi9073). Licence: `LICENSE.md` (what you make is yours; the vault is not
for resale).

## Origin
This vault was made while building the Roblox game Catching Animals: its tools, limits and lessons come from building that game's voxel animals, and its free-pack examples (see `LICENSE.md`) come from that game's free "Free Ultimate Voxel Animal Pack".

## Shipped third-party material
- **quality-score rubrics** (`third_party/quality-score/rubrics/model.md`, `animation.md`, `vfx.md`) from the
  **fwjelaa vault** by fwjelaa (FWJ STUDIOS), unchanged, under CC BY 4.0. The creature addendum
  `tools/review/rubrics/animation-creature-addendum.md` is ours.
- **make-model kit** (`third_party/fwjelaa/make-model/`) from the **fwjelaa vault** by fwjelaa (FWJ STUDIOS): the
  picture → Roblox model pipeline, without its example images. © 2026 fwjelaa (FWJ STUDIOS); included with the
  author's permission.
- **blender-modeling kit** (`third_party/fwjelaa/blender-modeling/`) from the **fwjelaa vault** by fwjelaa
  (FWJ STUDIOS): Blender helpers with a quality gate and their research notes. © 2026 fwjelaa (FWJ STUDIOS);
  included with the author's permission; notes CC BY 4.0.

- **fwjelaa vault** by fwjelaa (FWJ STUDIOS): the Luau check hook (`_tools/hooks/fwjelaa/`) and ideas for
  thumbnails and modelling notes (notes marked "after fwjelaa vault"). Used with the author's permission; the notes
  under CC BY 4.0.

## Methods we learned from (not shipped)
- **fwjelaa-vfx** by fwjelaa (FWJ STUDIOS): the effect rules in `06 VFX` (three tones, bursts, one light per effect,
  a phone budget) are our own summary of its method. The skill itself is not part of this vault.
- **make-anim** by fwjelaa (FWJ STUDIOS): `tools/anim/kfs.py` writes KeyframeSequence `.rbxmx` files in the format of
  its exporter. The code in this vault is ours.
- **voxel-pet-design-prompts** by FWJ Studios: their way of prompting voxel pet sheets inspired our sheet prompt
  skeleton (`_templates/Sheet prompt.md`) and our blank sheet template. Both are written and drawn from scratch;
  none of their prompts or images is included. Thank you, FWJ Studios!

## Tools and skills
- **superpowers** by obra (`obra/superpowers`, MIT): the brainstorming, planning and subagent skills the workflow
  uses. Install it from its marketplace (commands in `core/10 Skills and Tools/Start – Skills and Tools.md`).
- Blender, Rojo, Roblox Studio and Python with Pillow are installed separately, each under its own licence. ChatGPT (image generation) is used for the concept sheets; Codex CLI is an optional automation of that step.
- **graphify** (Apache-2.0): builds the maintainers' code map (`core/Code map.md`). Used as an external tool
  (`uvx --from graphifyy`), not shipped.
- **Sculta** (GPL-3.0): an external tool for part B, not shipped.
- The label font is not shipped: the tools use a system font (Arial on macOS and Windows, DejaVu on Linux) or
  Pillow's default.
