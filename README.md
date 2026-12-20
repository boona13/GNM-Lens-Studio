# Google GNM in Lens Studio

Fit a moving 3D head to a face, then watch smile lines appear and fade. Both projects run in Lens Studio desktop using the included models. No server, API key or personal scan is required.

**[Download GNM Pulse v0.2.0](https://github.com/boona13/GNM-Lens-Studio/releases/download/v0.2.0/GNM-Pulse-v0.2.0.zip)** · [Download GNM Adaptive v0.1.1](https://github.com/boona13/GNM-Lens-Studio/releases/download/v0.1.1/GNM-Adaptive-v0.1.1.zip) · [Report an issue](https://github.com/boona13/GNM-Lens-Studio/issues)

![The same smile in Adaptive, Pulse and the Pulse expression map. Gold highlights the response around the eyes and cheeks.](docs/pulse.jpg)

## Which project should I open?

| Project | Best for | Open after extracting the ZIP |
| --- | --- | --- |
| [**Pulse**](Pulse/README.md) · 228 MiB | Surface detail, expression wrinkles and multi-view reconstruction | `GNM Pulse.esproj` |
| [**Adaptive**](#gnm-adaptive) · 65 MiB | Head fitting, landmarks, chrome and a lighter starting point for your own effects | `GNM Adaptive.esproj` |

**Pick a project ZIP above** for a ready-to-open Lens. Each includes its own mesh, network, scripts and preview settings. Use **Lens Studio 5.25.2** for the tested setup.

## Try Pulse in a minute

1. Unzip **GNM-Pulse-v0.2.0.zip**. Open **GNM Pulse.esproj** and let the first import finish.
2. In Preview, choose **Smile → Smile Person 6** or your camera. Relax for two seconds, then smile.
3. **Tap once** to see the expression map. Watch the gold on the cheeks fade as the face relaxes. **Tap again** to see where the Lens has collected detail at rest.
4. With your camera, slowly turn about 20–25° each way. Pause on each side to give the Lens another angle for estimating depth.

Pulse combines Google’s GNM head and GLR Head Small with Snap tracking and a custom real-time fit. It uses previous frames to estimate which details stay at rest and which change with expression. The vertex shader displaces a 60,000-vertex mesh. Gold visualizes the active expression estimate. Lighting and motion can affect the result.

[Read the view and controls guide](Pulse/README.md) · [See desktop performance and limits](Pulse/TESTS.md) · [Browse the runtime](Pulse/Assets/GNMLive.js)

**For developers** · A Git clone or GitHub’s **Code → Download ZIP** opens Adaptive directly. It also includes the inputs and source to [build Pulse offline](Pulse/README.md#build-pulse-from-a-git-checkout). The [Pulse release ZIP](https://github.com/boona13/GNM-Lens-Studio/releases/download/v0.2.0/GNM-Pulse-v0.2.0.zip) already includes the generated 266 MiB head mesh and the source. No Git LFS or build step is needed for that download.

## GNM Adaptive

![A blue mesh and a chrome version of the same generic GNM head, rendered in Lens Studio](docs/preview.png)

Fit a moving 3D head to one face at a time. Try the blue mesh, switch to chrome, or use the landmarks to drive your own effect.

### Open in Lens Studio

1. **[Download and unzip Adaptive](https://github.com/boona13/GNM-Lens-Studio/releases/download/v0.1.1/GNM-Adaptive-v0.1.1.zip)**. If you already cloned this repository or used **Code → Download ZIP**, you have everything you need.
2. Open **GNM Adaptive.esproj** in **Lens Studio desktop**. Keep the folders together and let the first import finish. Tested with Lens Studio 5.25.2 on macOS.
3. **Tap Preview** to cycle through the five views. The included layout selects Lens Studio’s built-in **Open Mouth Person 6** clip. If a different clip appears, select that sample or switch to your camera.

The mesh, Google landmark model, material, tracking script and Preview settings are included. No terminal commands, model downloads, plugins, API keys or per-person calibration are needed to run the Lens.

For a quick tracking check, look for **GNM Adaptive | Google GLR tracking** in Logger. To try another person, let the first face leave the frame before the next one enters.

| Tap order | View | Script index |
| --- | --- | --- |
| Start | Blue mesh with a hairline blend | 0 |
| 1 | Full scalp | 3 |
| 2 | Google landmarks | 1 |
| 3 | Reflective chrome | 4 |
| 4 | Camera | 2 |

The next tap returns to the blue mesh. The blue and chrome views above show the generic model. Lens Studio supplies the sample video. This project contains no personal calibration profiles.

**Want to modify the model converter?** The [full repository](https://github.com/boona13/GNM-Lens-Studio) also includes all four original Google model inputs, the [runtime source](https://github.com/boona13/GNM-Lens-Studio/blob/main/Conversion/rig.js.txt), tests and [rebuild instructions](https://github.com/boona13/GNM-Lens-Studio/blob/main/docs/BUILD.md). The Adaptive project ZIP skips those developer tools. Both open the same Lens.

## What can I build with it?

- **A character mask that talks.** Use the moving jaw, lips, teeth and tongue already in the head mesh. The mouth uses ten reusable poses plus expression controls. Teeth and tongue follow the pose and are not individually tracked.
- **A fitted helmet or headphones.** Use the skull and ear geometry to position an accessory. For occlusion, give the head a depth-writing material with colour writes disabled and draw the accessory afterwards. The sample ships with visible materials.
- **A custom surface effect.** Open [Cerulean.graphShader](Assets/Cerulean.graphShader). The chrome view shows how the same head can carry a second material response. The UV channels here encode material regions, fade and grid data. They are not a conventional face-paint atlas.

For basic face paint or a simple nose attachment, Lens Studio’s own [Face Mesh](https://developers.snap.com/lens-studio/features/ar-tracking/face/face-mesh) and Head Binding are lighter ways to start. This project is useful when you need the GNM topology, its extra anatomy, or the Google landmark indices.

## Use the script

Select **GNM Adaptive** in Scene Hierarchy. Leave **Fit Identity** on for adaptive proportions. **Gain** scales expression strength, **Size** adjusts overall coverage and **Diagnostics** prints periodic measurements. Turn **Tap To Compare** off if your effect uses taps.

To change to chrome when the mouth opens, add this JavaScript to a separate Script Component after the GNM component. Assign the **GNM Adaptive** Script Component to the **gnm** input. Disable **Tap To Compare** first.

```js
//@input Component.ScriptComponent gnm
let chrome = false;
script.createEvent("LateUpdateEvent").bind(function () {
    const rig = script.gnm;
    const open = rig.getExpression("jaw_drop");
    const next = rig.isGLRTracking() && open > (chrome ? 0.22 : 0.38);
    if (next !== chrome) {
        chrome = next;
        rig.setView(chrome ? 4 : 0);
    }
});
```

| Method | Result |
| --- | --- |
| `isGLRTracking()` | Whether there is a recent Google landmark fit |
| `getLandmark(i)` | Normalized screen coordinates for a Google index from 0 to 728, or null if unavailable. Coordinates can fall outside the screen. |
| `getIdentity()` | Copy of the current 24 shape coefficients, or an empty array after reset. These values describe proportions. The script does not identify people. |
| `getExpression(name)` | A live control such as `jaw_drop`, `eyes_closed_l` or `lip_corner_puller_r` |
| `getVisual()` | The runtime RenderMeshVisual for the head |
| `setView(index)` | Switches to a view in the table above |

## How it works

Snap’s tracking supplies head pose, eye positions, an initial crop and expression updates. SnapML runs **Google GLR Head Small v4** on that crop. The Lens decodes 729 landmark predictions and their uncertainty. A custom JavaScript solver estimates 24 shape coefficients plus pose, scale, neck and expression corrections. It rotates through subsets of landmarks to keep each update affordable. The renderer uses a converted **GNM v4 OpenXR** head with 18,481 render vertices, 33,836 triangles and 155 morph targets.

The full Google video optimizer is an offline workflow. This live approximation can differ from a personalized offline fit, especially at the eyelids, lip line, ears and hairline. The hairline blend uses position and camera brightness. It can expose the scalp on short hair. Try full scalp mode in that case. Beards, occlusion, extreme angles and rapid movement can reduce accuracy. A direct cut between people in the same position can briefly retain the previous shape.

**Privacy.** The included script processes the current face locally. It clears shape estimates on tracking loss, a large crop discontinuity or a prolonged gap in successful fits. The script does not record, upload or save face profiles.

## Performance and troubleshooting

Two short Lens Studio Preview runs on an Apple M3 Max recorded **30.3–30.6 preview updates/s**, **30.0–30.3 expression updates/s** and **13.8–15.2 GLR predictions/s**. The first run can be slower while assets load. These are desktop measurements. Phone performance, Snapchat submission limits and Specs compatibility have not been validated.

- **Head moves but there are no dots.** Snap tracking can start before GLR. Look for both Logger messages, wait for import, then reset Preview. Check GPU support and any SnapML loading errors.
- **Head fits the previous person.** Let the frame clear briefly. Confirm Fit Identity is enabled. Use Reset Preview if needed.
- **Missing assets after a download.** Extract the whole archive before opening the project. Keep the .meta files beside their assets. For Adaptive, the project ZIP and a normal Git clone both include the models.

## Attribution

Independent project by Ibrahim Boona. See the [Pulse notices](Pulse/NOTICE) for the surface reconstruction changes. Built with [Google GNM](https://github.com/google/GNM), [GNM v4](https://huggingface.co/google/gnm-v4), [GLR v4](https://huggingface.co/google/glr-v4) and [SnapML](https://developers.snap.com/lens-studio/features/snap-ml/ml-component/scripting-ml-component). See [LICENSE](LICENSE) and [NOTICE](NOTICE) for attribution and modifications. This project is unaffiliated with Google and Snap.
