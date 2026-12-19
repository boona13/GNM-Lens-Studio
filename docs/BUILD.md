# Rebuilding the generated assets

The ready-to-open project already contains the mesh, script and network. These steps are for developers modifying the conversion or solver. They require no portraits, tracking logs or calibration video.

## Check the runtime

From the project root, run the following with Node.js 20 or newer.

```sh
node Conversion/verify.cjs
```

The test uses a mock Lens host and synthetic projections. It checks four synthetic head shapes, expression blending, the view cycle, stale results, handoffs and resets. It does not measure real-world reconstruction accuracy or exercise the GPU.

## Rebuild

The reference environment uses Python 3.12 on Apple silicon. Create an isolated environment and run the optional rebuild.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r Conversion/requirements.txt
.venv/bin/python Conversion/rebuild.py --download
```

The command downloads only missing files from pinned Google model revisions on Hugging Face. The [input manifest](../Conversion/inputs.json) records the URLs and SHA-256 hashes. For an offline build, place the four files under Conversion/weights using the manifest paths and omit `--download`. Binary Python wheels may vary across platforms.

Conversion/rebuilt receives the results. The command compares each file with the shipped version and leaves Assets alone. Floating-point libraries can affect byte equality. Check model behavior before replacing any asset.

- Edit **Conversion/rig.js.txt** for the runtime. The builder appends the Google landmark table and mouth controls to produce **GNMLive.js**.
- **anchors.py**, **export.py** and **mouth.py** turn the original head bases into the adaptive mesh. The mouth exporter calculates visibility on the closed, half-open and open geometry. The fragment shader blends these lighting samples as the jaw moves.
- **onnx_export.py** and **compat.py** convert the GLR Head Small model and adapt layouts and padding for SnapML. The JS script decodes the network outputs.
- The material and graph in Assets are authored project files. Rebuilding the generated assets leaves these unchanged.

## Manual checks

Use Lens Studio’s built-in Open Mouth and Smile clips for Persons 3, 5 and 6. Check that the points reach the neck and ears, both rows of teeth follow jaw motion and the preview recovers when a face returns. Compare the hairline and full-scalp views. Check the Logger for fit counts and inference frequency. Test a recording with different lighting before relying on an effect in production.

When reporting a problem, include Lens Studio version, OS, GPU and relevant Logger messages. Please omit private camera images, profile data and absolute home-directory paths.
