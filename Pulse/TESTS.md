# GNM Pulse validation

## Desktop frame pacing

Measured in Lens Studio 5.25.2 on an Apple M3 Max. A private QA copy used local male sample videos at 720 × 1280 and 30 fps with a texture tracking scope. It measured wall-clock intervals with getRealTimeNanos on consecutive Update events. Both runs used the inherited Porcelain opening material, continuous integration enabled, a 30 fps Preview target and no frame recording. The table includes reacquisition after a blank interval. Each run starts after 65 warm-up updates.

| Test | Updates | Mean fps | Median interval | 95th percentile | Worst interval | Over 50 ms |
|---|---:|---:|---:|---:|---:|---:|
| Repeated smile and relaxation | 1,800 | 30.04 | 33.01 ms | 34.56 ms | 67.98 ms | 16 |
| Head turns with stereo and a lighting change | 1,800 | 29.56 | 33.05 ms | 34.92 ms | 67.29 ms | 45 |

The head-turn test had 1,464 updates with the stereo result active, averaging 29.70 fps. The 47 updates on or adjacent to an anchor capture or solve averaged 24.58 fps. A single track integrated up to 353 observations in the turn test and 380 in the smile test. There were four track resets in each run. Both history and anchor counts returned to zero after loss.

These are Preview update intervals. The GLR network predicts asynchronously at roughly 15 Hz. Snap expressions, rendering and detail integration can run in between predictions. A frame count is an accepted update, including identical source frames during the neutral holds. It is not the number of distinct angles or independent depth measurements. Initial imports, competing loads, recording and some stereo captures can slow Preview. No device or guaranteed worst-case frame rate is implied.

## Final project in Lens Studio

I also tested the normal Device Camera Texture input with Preview set to the built-in Smile Person 6 clip. An older saved script setting initially selected Porcelain. I set the scene to explicitly open in Midnight. One earlier reset following an editor window switch measured 9.4 fps for the first 120 updates. The cause was not isolated.

With the final scene and registration mesh, after 70 warm-up updates, the built-in clip averaged 30.27 fps over the next 900 updates, with a 34.99 ms 95th percentile and one interval above 50 ms. The history count reached 955 while that short sample looped. The timing probe was removed. The normal launch log then reported 29.8 fps in its initial 120 updates. Rates near the 30 fps Preview target can vary slightly above or below it. Lens Studio logged a plugin rejection and an Asset Library lookup warning during initial launch. The model loaded and reported 729 of 729 landmarks.

## Can a grin contaminate the resting surface?

I used the built-in Smile Person 6 video at its original playback rate. The input was a two-second hold on the first frame, a four-second smile cycle, a one-second hold, the same cycle again, two seconds of the same neutral frame and one second of grey. The held frames and repeated cycles were checked for matching decoded pixels. This is a controlled replay, with one actor and one expression.

A separate diagnostic harness read back the actual GPU state at selected times. The shipping Lens contains no readback harness. Measurements below cover two 36 × 36 cheek windows centered at (175,235) and (337,235) on the 512 × 512 render target. The two replays each recorded 371 integration updates by source frame 382 and zero by the blank at frame 405.

| Measurement | Replay A | Replay B |
|---|---:|---:|
| Maximum change in any sampled resting byte between early and late full smile, both cycles | 0 | 0 |
| Mean absolute difference in resting bytes across the neutral holds | 1.397 / 255 | 1.386 / 255 |
| Resting map correlation across the neutral holds | 0.966 | 0.967 |
| Learned response coefficient correlation between the two smiles | 0.996 | 0.996 |
| Left and right cheek activation at the end | 0, 0 | 0, 0 |

For the early and late samples the frames were 95 and 126–127, then 246 and 273. The neutral samples were 68 and 382. The coefficient samples were 114 and 258. The resting value is gated off at strong activation, so equality checks the gating implementation. The response stays stored at rest and the current activation multiplies it by zero. The two smiles share history and repeat the same input. Their correlation measures repeatability within the track, not anatomical accuracy or independent generalization. There was no reference depth scan.

## Rebuild and demo

The clean source rebuild reproduced all 16 generated files byte for byte, including the visible and registration meshes, shader graphs, scene and runtime script. Functional checks cover synthetic identity and signed relief, stereo sign, baseline rejection, hand-off, asymmetric expression, return to neutral, depth limits, tap order and reset.

The 12-second **Yesterday vs Today** edit uses real desktop Preview captures. The 75 comparison frames pair Adaptive and Pulse by matching the smile clip’s source frame numbers. Adaptive shows the blue grid and Pulse shows the gold expression map. The separate views have different materials and tracking histories. The colors visualize the result and do not measure wrinkle depth.

For the smile sequence, the capture harness replayed the input at half speed to avoid dropping frames during readback. The edit samples one render per source frame at 30 fps. The head-turn montage combines several takes of the same source. The five thumbnails illustrate the input motion. The stereo solver uses up to three anchors. Preview performance was measured separately at normal speed without the capture harness.
