# GNM Pulse

An experimental Lens Studio desktop project by Ibrahim Boona. A fitted 3D head learns fine surface detail from a moving face. Smile lines can appear, fade and return while the resting detail stays anchored to the skin. Everything runs inside Lens Studio.

**[Download the ready-to-open Pulse project](https://github.com/boona13/GNM-Lens-Studio/releases/download/v0.2.0/GNM-Pulse-v0.2.0.zip)** · [Measurements](TESTS.md) · [Adaptive](https://github.com/boona13/GNM-Lens-Studio#gnm-adaptive)

## Try it in a minute

Extract the **GNM-Pulse-v0.2.0.zip** release. It includes all assets and source. Lens Studio 5.25.2 on macOS is the tested setup. If you cloned the repository and want to generate the project locally, use the [offline build instructions](#build-pulse-from-a-git-checkout) or download the project ZIP above.

1. Open **GNM Pulse.esproj**. Wait for the models and shaders to finish importing. The project contains the geometry, SnapML model, materials and scripts. No server, model downloads or per-person setup are needed.
2. In Preview choose **Smile → Smile Person 6** or use your front camera in soft, even light. Fill most of the portrait with one face. Look straight ahead and relax for two seconds.
3. **Tap once** for the expression map. Smile, relax, then smile again. Gold shows the magnitude of the learned expression detail currently applied. The camera-derived layer needs examples at rest and in motion.
4. **Tap again** to see resting support. Mint builds as usable observations accumulate. Active areas pause learning their resting shape. Dark patches include excluded anatomy and low-confidence areas.
5. To add parallax depth, face forward and slowly turn 20–25 degrees each way. Pause briefly on each side with a relaxed face. Turn back and move your brows. A front-facing clip still builds skin history without a second angle.

Step fully out of frame until the face disappears or reset Preview to start over. With a different person always let tracking break between subjects. If you see a different clip on first launch, select the Smile clip in Preview.

## Tap order

| Taps | View | What you see |
|---|---|---|
| 0 | Midnight | Combined geometry with a cool key and a warm rim light |
| 1 | Expression map | Gold marks the active learned response, with no gold for stored inactive coefficients |
| 2 | Rest support | Accumulated neutral observation weight in mint |
| 3 | Rest detail | Porcelain without the learned expression residual. Base animation and procedural shapes still follow the face |
| 4 | Porcelain | Same material with the learned residual included |
| 5 | Single frame | Camera contrast without either stored map |
| 6 | View support | Coverage in blue and parallax confidence in mint |
| 7 | Parallax only | Parallax correction without contrast or temporal detail |
| 8–12 | Sculpt blue, moving light, facets, contours, morphs only | Inspect the surface, triangle normals and depth |
| 13–17 | Grid, full scalp, landmarks, chrome, camera | Reference views. Tap again for Midnight |

Select **GNM Adaptive** in the Scene Hierarchy. **Opening View** sets the initial display. **Wrinkle Gain** controls the learned response from 0 to 1.5. **Sculpt Strength** controls the separate procedural folds. Set it to zero to inspect the camera contribution. **Micro Depth Mm** caps the fine displacement at 0.70 mm, with 0.56 mm by default. The scale is an artistic control. **Continuous** switches the history path on or off. **Multi View** is the master switch for both history and stereo. Reset Preview after changing the controls.

## How the surface learns

- Google GNM v4 OpenXR, GLR Head Small v4 in SnapML, Snap face tracking and a custom fit drive a 60,000-vertex head with 116,128 triangles and 190 morph targets. The visible head stays at full resolution. An invisible 3,423-vertex registration surface follows the same targets. Its vertices are sampled from the front skin of the original mesh with fixed barycentric weights.
- The registration surface maps incoming camera samples to common rest coordinates. At each usable update the GPU compares local brightness to nearby skin at two radii. Visibility, exposure, chromatic edges, blur from fast motion and glancing angles affect which observations get weight.
- One RGBA texture holds a robust resting value, its effective weight, a signed expression coefficient and its excitation weight. The next frame reads the previous result from a second texture. The resting weight saturates at 48 and the response weight at 12. Updates continue after saturation so the surface can adapt. A counter of accepted frames can exceed both limits. This keeps memory bounded without retaining a growing stack of images.
- Left and right brows, eye and cheek movement, smile, nose, chin and jaw control a spatially varying activation. Each region can learn neutral skin while another region learns its response to motion. A dead zone separates the two updates. Expression detail is learned only where there is resting evidence. Its playback is gated by current activation and fades to zero when relaxed. Each location has one coefficient. Different expressions in the same spot can influence each other.
- Separately, up to three higher-resolution projections capture a front and two side views. A local stereo solve estimates signed displacement from parallax. It requires a baseline and tests visibility, contrast, patch agreement and residual. Six 512 × 512 targets support both paths. The vertex shader blends available estimates, moves the geometry along its normals and adjusts normals before rasterization. The gold view visualizes the active response and has no role in estimating it.
- The Lens keeps transient state on the device. It invalidates history when tracking is lost and on detected crop jumps. It has no face recognition, disk recording or network upload. The optional QA harness and test footage are excluded from the runtime.

## Limits

A monocular RGB video cannot uniquely separate pigment, lighting and geometry. The resting layer estimates repeatable detail during one track. Hair, freckles, highlights, shadows, motion, fit errors and a held expression can affect it. The gold diagnostic can also respond to moving texture. The estimates have no calibrated pore depth. Eye, lip, jawline, neck and silhouette detail are intentionally limited. The deformation affects rendered triangles and depth, without rewriting the GLB or a physics mesh.

This is a desktop experiment. Frame rate, model size and memory use have not been validated on a phone. See [test notes](TESTS.md) for measurements.

## Troubleshooting

- **No gold appears.** Check that **Continuous** and **Multi View** are enabled. Reset Preview, look straight ahead in even light and relax before smiling. Tap once from the Midnight opening view.
- **A previous face still affects the fit.** Move fully out of frame before switching people. Reset Preview if clips cut directly between faces.
- **Missing GNM.glb or GLR.onnx.** Use the Pulse release ZIP and extract the entire folder. If you downloaded the repository source, follow the build steps below.
- **Preview slows down.** Wait for import to finish, stop recording, and compare with the included sample setting. See [test conditions](TESTS.md) for the observed range.

## Developers

Use `script.getScan()` to read frames, expressive, drive, angles, captures and fused. The fused flag reports stereo only. Use `script.resetScan()` to clear learned detail without a new identity fit. Disable **Tap To Compare** if your Lens needs tap events. The view IDs for `script.setView(id)` in tap order are 17, 15, 16, 14, 5, 11, 13, 12, 6, 7, 10, 9, 8, 0, 3, 1, 4 and 2.

## Build Pulse from a Git checkout

Skip this step if you downloaded the release ZIP. In a full repository checkout, the `Pulse/` folder is source. The assembler copies the shared Adaptive inputs, rebuilds the dense head, runs the checks and creates an independent Lens project. It leaves the original Adaptive project in place.

Use Python 3.12, NumPy and Node.js 20 or newer. Allow about 4 GB of free space. From the **repository root** on macOS or Linux, run the following.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install numpy==2.5.5
python Pulse/build_project.py
```

Open `dist/GNM Pulse/GNM Pulse.esproj`. To keep multiple builds, specify a new location with `--out "dist/My Pulse"`. The script will refuse to overwrite an existing directory. Once the dependencies are installed, assembly runs offline. A reference mesh checksum and byte comparisons detect changes to generated assets. The reference environment is macOS on Apple silicon. Other platforms can produce different floating-point results.

## Verify a standalone project

These optional checks run inside the **extracted release** or the assembled project, alongside `GNM Pulse.esproj`. Use the same Python, NumPy and Node.js environment. Run on a fresh copy.

```sh
node Source/verify.cjs
python3 Source/stereo_test.py
python3 Source/rebuild.py
```

The generator writes to Source and compares its files to the included assets. The inputs from the earlier Adaptive conversion live under `Source/Micro/Relief/Adaptive` in the standalone project. See [NOTICE](NOTICE) and [LICENSE](LICENSE).
