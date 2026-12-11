---
tags: [start, publishing, setup]
stage: 00 Start
summary: Accounts and settings to prepare before an asset goes public on Roblox Creator Store, itch.io and other stores.
updated: 2026-12-11
---
# Publishing setup

> [!tldr]
> Start a week before launch. `python3 _tools/setup.py --publish` lists your steps for the platforms in `work/profile.json`. Only you can sign up, verify and pay: Claude never does it for you. Mark each step done with `python3 _tools/vault_profile.py --set publish.accounts.<platform>.<step>=done`.

## Per platform
The same steps as `_tools/platforms.json`; the step id is in brackets. Facts checked on 2026-11-17. Links go only to the official start pages; find the exact setting from there.

### Your own Roblox game (`own-game`)
Nothing to prepare beyond the Roblox upload rules in [[Start – Roblox]] (Restricted assets, the user's confirmation in chat).

### Roblox Creator Store (`creator-store`), start 7 days early
Official: Creator docs https://create.roblox.com/docs · your assets https://create.roblox.com/dashboard/creations
- (`individual`) Sell from your own account: groups cannot sell on the Creator Store [Docs 2026-11-17].
- (`verify`) Verify your age or government ID in Roblox settings [Docs 2026-11-17].
- (`2sv`) Turn on 2-Step Verification [Docs 2026-11-17].
- (`stripe`) Connect Stripe in the Creator Hub seller settings. The review takes up to 7 days, so start a week early [Docs 2026-11-17].
- (`privacy`) Decide Asset Privacy: Restricted for your own games, Open Use for meshes and images in a sold pack. See [[#Asset Privacy]] [Docs 2026-11-17].
- (`aidata`) Turn AI data sharing OFF for paid assets [Docs 2026-11-17].

### itch.io (`itch`), start 5 days early
Official: https://itch.io/docs/creators/getting-started
- (`email`) Verify your e-mail: itch.io blocks uploads until you do [Docs 2026-11-17].
- (`tax`) Fill in the tax questionnaire under Payouts; without it 30 % may be withheld [Docs 2026-11-17].
- (`review`) Publish the first page early: a new seller's first page waits for review for a few days [Docs 2026-11-17].

### BuiltByBit (`builtbybit`), start 7 days early
Official: https://builtbybit.com
- (`account`) Create the seller account and the Tebex wallet. Payouts need 18+ or a parent [Docs 2026-11-17].
- (`ai`) Read the AI rules: substantially AI-generated content is refused. Describe your process honestly [Docs 2026-11-17].

### ClearlyDev (`clearlydev`), start 1 day early
- (`stripe`) Connect Stripe Express (13+) [Docs 2026-11-17].

### Payhip (`payhip`), start 1 day early
Official: https://payhip.com
- (`processor`) Connect at least one payment processor, Stripe or PayPal [Docs 2026-11-17].

### Fab, by Epic (`fab`), start 7 days early
Official: https://www.fab.com
- (`agreement`) Accept the Distribution Agreement and pass Trader Verification [Docs 2026-11-17].
- (`ai`) Tag listings made with AI tools as "Created with AI" [Docs 2026-11-17].

## Asset Privacy
- **Restricted:** only your own experiences (or your group's) can load the asset. This is the default for everything the vault uploads, and the upload waits for your confirmation in chat ([[Start – Roblox]]).
- **Open Use:** anyone can use the asset in their own experiences. **Open Use cannot be undone** [Docs 2026-11-17]. Claude explains this and waits for your OK before anything is switched.
- **A sold model needs Open Use meshes and images**, or the meshes and textures will not load in the buyer's game [Docs 2026-11-17].
- **Animations stay Restricted** and are not transferred to the buyer [Docs 2026-11-17]. That is why the kit's ClipPlayer plays KeyframeSequences shipped inside the model instead of uploaded animation ids.

## AI disclosure
- **BuiltByBit** refuses substantially AI-generated content [Docs 2026-11-17].
- **TurboSquid** removes AI-generated models [Docs 2026-11-17].
- **Fab** needs the "Created with AI" tag on listings made with AI tools [Docs 2026-11-17].
- The reference sheets made with GPT guide the modelling; they are not part of the shipped files. Say how the asset was made, honestly, wherever a store asks.

## Re-check before launch
Every fact here carries the date it was checked. Store rules change: open each platform's official seller pages and compare before you launch. Update this note and `_tools/platforms.json` when something changed.

## Later (part C)
Part C adds the release gate: buyer licence, AI disclosure per platform, privacy scan, zip audit, Creator Store forbidden-call check, versioning and listing text limits.
