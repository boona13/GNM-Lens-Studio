# GNM Adaptive for Lens Studio

![A blue mesh and a chrome version of the same generic GNM head, rendered in Lens Studio](docs/preview.png)

Fit a moving 3D head to the person in front of the camera. Change the material, follow a facial landmark or drive an effect with a smile. The example runs inside **Lens Studio desktop** with one face at a time. No per-person scan, Python setup or inference server is needed to run it.

**[Download the ready-to-open project](https://github.com/boona13/GNM-Lens-Studio/releases/download/v0.1.0/GNM-Adaptive-v0.1.0.zip)** · [Runtime code](Conversion/rig.js.txt) · [Build notes](docs/BUILD.md) · [Report an issue](https://github.com/boona13/GNM-Lens-Studio/issues)

## Try it in a minute

1. Unzip the download or clone this repository. Keep the project and Assets folder together.
2. Open **GNM Adaptive.esproj** in Lens Studio. This release was tested with **5.25.2** on macOS. Allow time for the mesh and neural network to import.
3. In Preview, choose **Open Mouth Person 6**, or choose your camera. Start with one unobstructed face near the centre. Check Logger for **GLR ready** and **GNM Adaptive | Google GLR tracking**.
4. Smile, blink and turn slightly. Tap inside Preview to cycle through the five views. To test a different person, let the first face leave the frame, then bring the next one in.

| Tap order | View | Script index |
| --- | --- | --- |
| Start | Blue mesh with a hairline blend | 0 |
| 1 | Full scalp | 3 |
| 2 | Google landmarks | 1 |
| 3 | Reflective chrome | 4 |
| 4 | Camera | 2 |

The next tap returns to the blue mesh. The two head renders above use the generic model. Preview footage and personal calibration profiles are excluded from this repository.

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
- **Missing assets after a download.** Use the complete release ZIP. Keep the .meta files beside their assets.

## Attribution

Independent project by Ibrahim Boona. Built with [Google GNM](https://github.com/google/GNM), [GNM v4](https://huggingface.co/google/gnm-v4), [GLR v4](https://huggingface.co/google/glr-v4) and [SnapML](https://developers.snap.com/lens-studio/features/snap-ml/ml-component/scripting-ml-component). See [LICENSE](LICENSE) and [NOTICE](NOTICE) for attribution and modifications. This project is unaffiliated with Google and Snap.
