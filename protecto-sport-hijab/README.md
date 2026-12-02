# PROTECTO! – Ch37 Athletic Sport Hijab

A fitted, game-ready athletic sport hijab added to the existing **Ch37** character as a **separate, skinned accessory mesh**. The original character (face, body, skin tone, hair, outfit, skeleton and animation) is untouched.

![Before / after](renders/before_after.jpg)
![Head turnaround](renders/turnaround_head.jpg)

## Files

| File | What it is |
|---|---|
| `models/Ch37_with_SportHijab.glb` | Full character + hijab. Original glTF data preserved as-is; the hijab is added as a new node using the original skin. No compression (max compatibility). |
| `models/Ch37_with_SportHijab-compressed.glb` | Same, using the input file's pipeline: `EXT_meshopt_compression` + `KHR_mesh_quantization` + WebP (needs a meshopt decoder, e.g. three.js `MeshoptDecoder`, Unity glTFast). |
| `models/Ch37_with_SportHijab.fbx` | Full character + hijab + `mixamo_com` animation, textures embedded (Unity / Unreal). |
| `models/Ch37_SportHijab_accessory.fbx` | **Hijab only**, bound to the same 65-bone `mixamorig6_*` skeleton. Drop it onto the original Ch37 FBX in-engine as an equippable item. |
| `models/Ch37_SportHijab_accessory-compressed.glb` | Hijab-only accessory as glTF (meshopt + WebP). |
| `textures/Ch37_SportHijab_basecolor.png` | 2048² sRGB, charcoal-black jersey with a subtle heather. |
| `textures/Ch37_SportHijab_normal.png` | 2048² tangent-space normal map (OpenGL / glTF +Y). For Unreal (DirectX), flip the green channel. |
| `textures/Ch37_SportHijab_orm.png` | 2048² packed R = AO, G = roughness, B = metallic (0). |
| `tools/` | Scripts that rebuild everything from the source GLB (Blender 5.3 `bpy`, numpy/scipy, glTF-Transform). |

## Hijab specs

- **Mesh:** `Ch37_SportHijab`, a single object and material (`M_SportHijab`).
  - 7,200 verts and 7,200 quads (14,400 triangles).
  - Clean all-quad grid: 80 columns × 44 rows, solidified to 2.2 mm with a closed rim.
- **Coverage:**
  - Fully covers the hair (including the bun), ears, head and neck.
  - Frames the face from just under the hairline to under the chin.
  - The bib extends over the upper chest and back, and rests on the shoulders.
- **Fit:**
  - Built on a closed "envelope" of head + hair + neck + torso. It is tight at the face, smooth over the bun and nape, and drapes from the chin to the chest.
  - Then faired as taut stretch fabric, which keeps folds to a minimum.
- **Clipping test:**
  - 0 penetrating vertices against the hair, body, shirt and zipper in bind, default and animated poses.
  - Minimum clearance: 2.5 mm over the hair, ≥5 mm over skin and jacket.
  - Stress pose (head turned 35° and tilted down, neck bent, arms moved): only one chin vertex dips 7.8 mm into the fabric under the chin; all hair is still covered (see `renders/pose_test.jpg`).
- **Skinning:**
  - 8 bones, ≤4 influences per vertex, normalized: Head, Neck, Spine1, Spine2, Left/Right Shoulder, Left/Right Arm.
  - The head part is rigidly bound to `Head`, so the hair can't poke through when the head turns.
  - The neck and bib blend weights from the body and jacket underneath, smoothed so the fabric deforms like cloth without tearing.
- **UVs:** one non-overlapping 0–1 layout, with a single seam down the centre back (where the real flatlock seam is).
- **Material (PBR metal/rough):**
  - Jersey-knit micro-normal following the fabric grain.
  - Flatlock zig-zag seam down the centre back.
  - Bound face edge with a coverstitch line.
  - Double coverstitch at the hem.
  - Backface culling on (closed shell).
  - To recolour (team or brand colours), multiply `baseColorFactor` or tint the base colour texture.

## Notes

- Glitch in the original asset, not fixed:
  - The source GLB stores WebP images without declaring `EXT_texture_webp`, so the glTF validator flags them.
  - The `-compressed` build declares it properly.
- The `Ch37_Hair` mesh is still in the files, fully hidden under the hijab. If you have a hijab-only build, disabling it saves ~9.8k triangles.
- The only source supplied was the compressed GLB (`Ch37_nonPBR-compressed.glb`). The FBX files were re-exported from it through Blender. Bone names, hierarchy, rest pose and animation are identical, but re-check import scale (cm vs m) in your engine.
