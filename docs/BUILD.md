# Rebuilding the generated assets

**Just want to run or edit the Lens?** [Open the project in Lens Studio](../README.md#open-in-lens-studio). Skip this page.

These steps are for developers changing the model conversion or fitting solver. Use the [full repository ZIP](https://github.com/boona13/GNM-Lens-Studio/archive/refs/heads/main.zip) or a normal Git clone. The smaller release ZIP contains the runnable Lens only. No portraits, tracking logs or calibration videos are required.

## Check the runtime

From the project root, run the following with Node.js 20 or newer.

```sh
node Conversion/verify.cjs
```

The test uses a mock Lens host and synthetic projections. It checks four synthetic head shapes, expression blending, the view cycle, stale results, handoffs and resets. It does not measure real-world reconstruction accuracy or exercise the GPU.

## Rebuild

The repository contains both GNM head bases and the GLR Head Small model and metadata in `Conversion/weights/`. The [manifest](../Conversion/inputs.json) records the original revisions and SHA-256 checksums. These are ordinary Git files.

Use Python 3.12. The following commands were tested on macOS with Apple silicon. The dependency installation needs access to Python packages. After that the conversion runs locally using only the included model files.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r Conversion/requirements.txt
.venv/bin/python Conversion/rebuild.py
```

The script checks each input hash before conversion. If an input is missing, extract a complete copy of the repository. The optional `--download` flag is only for restoring missing files from the pinned Google sources.

Conversion/rebuilt receives the results. The command compares each file with the shipped version and leaves Assets alone. Floating-point libraries can affect byte equality. Check model behavior before replacing any asset.

- Edit **Conversion/rig.js.txt** for the runtime. The builder appends the Google landmark table and mouth controls to produce **GNMLive.js**.
- **anchors.py**, **export.py** and **mouth.py** turn the original head bases into the adaptive mesh. The mouth exporter calculates visibility on the closed, half-open and open geometry. The fragment shader blends these lighting samples as the jaw moves.
- **onnx_export.py** and **compat.py** convert the GLR Head Small model and adapt layouts and padding for SnapML. The JS script decodes the network outputs.
- The material and graph in Assets are authored project files. Rebuilding the generated assets leaves these unchanged.

## Manual checks

Use Lens Studio’s built-in Open Mouth and Smile clips for Persons 3, 5 and 6. Check that the points reach the neck and ears, both rows of teeth follow jaw motion and the preview recovers when a face returns. Compare the hairline and full-scalp views. Check the Logger for fit counts and inference frequency. Test a recording with different lighting before relying on an effect in production.

When reporting a problem, include Lens Studio version, OS, GPU and relevant Logger messages. Please omit private camera images, profile data and absolute home-directory paths.
