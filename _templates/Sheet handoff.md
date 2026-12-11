<!-- Sheet handoff: the chat message Claude sends the user for ONE sheet (step 02, see Start – References and Sheets).
     Replace every <<...>>. Paste the prompt file's whole content into the text block. -->
**Sheet for <<Name>>** is ready to draw. The prompt is saved at `<<prompt path>>`.

**Attach these images in ChatGPT:**
- Image 1 (required): `_attachments/sheet-template.png`
- Image 2 (optional style reference): <<`_attachments/style-lineup-free-animals.png` | the biome's first approved sheet | none>>

**Prompt (copy all of it):**

```text
<<the whole prompt>>
```

**Steps:**
1. Open ChatGPT (chatgpt.com or the app; a plan with image generation) and start a new chat.
2. Attach image 1 (and image 2), paste the prompt, send.
3. Download the PNG.
4. Save it as `work/assets/sheets/<<slug>>/<<Id>>.png`, or send it back here. I copy it from the pasted image's path if the chat shows one; otherwise tell me where you saved it (for example Downloads).

For fixes I write a short "change ONLY ..., keep everything else" prompt; send it in the same ChatGPT chat and keep the old image as `<<Id>>_v1.png`.
