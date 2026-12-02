# DustPlume visual seed labels

Eight original 2022 NASA Aqua scenes have partial segmentation masks. These are assistant interpretations of true-color imagery, without independent expert or instrument validation. Five scenes have visible dust cores marked. The other three provide background patches; no whole scene was assigned a dust-free label.

Read the single-channel PNG masks as integer class IDs: **0** = visible background with no obvious dust, **1** = visually identified dust, **255** = ignore. Exclude 255 from both loss and metrics. Clouds, uncertain boundaries, unreviewed terrain and missing pixels are left unknown. Use nearest-neighbor interpolation if resizing masks. The class IDs 0 and 1 appear nearly identical in an ordinary image viewer; use review.png for the color preview.

pairs.json links raw inputs and masks using paths relative to DustPlume. Only original images should enter a model; the preview and colored practice pictures are illustrations. This seed batch is for pipeline development, not independent test scoring or complete plume-boundary evaluation. No 2023 held-out images were labeled. build_masks.py reproduces the masks and checks dimensions, values, and pixel counts using Pillow.
