# Expression sculpt correctives

The generator adds 11 shape targets to the clean GNM Adaptive mesh. The mesh must use the canonical Google GNM v4 OpenXR head in centimetres and the original grid topology. Only the NumPy conversion dependency is needed for this step. The shape weights run in the Lens using the existing expression signals.

## Generate from a clean Adaptive project

Run the following from the directory containing `sculpt.py` and `sculpt.js.txt`. Set `base` to the original Adaptive project and choose a new output directory.

```sh
base="/path/to/GNM Adaptive"
out="./sculpt-build"
python sculpt.py --project "$base" --out "$out"
python verify_sculpt.py --project "$base" --glb "$out/GNM.glb"
node verify_sculpt.cjs "$out/GNMLive.js"
```

Use `--weights` with the path to `gnm_openxr_head.npz` if the source weights are outside `Conversion/weights/gnm-v4/v4_0`. The generator also accepts `--glb`, `--rig`, and `--js` for fresh conversion outputs. Pass `--mesh-only` to skip JavaScript patching. `patch_js(source)` can apply the script changes to an unpatched template or the expanded runtime.

The generator writes a new GLB, a runtime script and a template. Existing view routing and material control belong to the host. Enable the mesh in the desired views. Views 4–8 use expression relief. Views 0–3 clear all sculpt targets. The optional numeric script input `sculptStrength` defaults to 1 and clamps to 0–1.4. Set it to 0 to see the original geometry.

## What changes

- The paired targets follow independent left and right brow elevation, crow’s feet, nasolabial folds, and cheek volume. Central targets respond to brow compression, nose wrinkling and chin raising.
- Distances use the canonical eye-centred mesh. Local edge spacing softens undersampled grooves. The surface moves along its normals within a feathered exterior-skin mask. A one-ring exclusion protects the eye sockets, lips, mouth interior, teeth, tongue and ears.
- Normals are recalculated on the welded mesh before splitting the original UV seams. Existing triangles, UVs, vertex attributes and morph targets remain intact.
- The driver softens attack and release and clears its state on tracking loss. The folds are authored generic approximations. The runtime does not measure a person's actual wrinkle depth or reconstruct pores.
