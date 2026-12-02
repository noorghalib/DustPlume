# DustPlume

An Arabic-first dashboard that maps visible dust over Iraq using NASA satellite imagery and a small convolutional neural network (CNN). A Raspberry Pi 3 Model B with 1 GB of RAM checks for imagery, processes it locally, and serves the dated result over Wi-Fi. An English toggle and comparison slider let readers check the prediction against the original scene.

![Aqua satellite image of the May 16 dust plume across Iraq](satellite_images/Iraq_Aqua_2022-05-16.png)

## Run the demo on a laptop

From this repository, use Python 3.10 or later:

```sh
python -m pip install -r requirements.txt
python dashboard/server.py
```

Open [the local dashboard](http://127.0.0.1:8766) and select **Compare** (مقارنة). The checkout includes the trained weights and a small sample of scenes for offline use once dependencies are installed.

## Run on a Raspberry Pi

On Raspberry Pi OS, install the dependencies with `sudo apt install python3-numpy python3-pil`. To run directly from this checkout on the Pi:

```sh
python3 dashboard/server.py --monitor --host 0.0.0.0
```

Open port 8766 on the Pi's local address in a browser on the same trusted network. The monitor checks hourly, starting with yesterday in UTC. It tries Aqua and then Terra and searches up to three recent dates for adequate image coverage. It publishes a scene after the mask is ready. The displayed date is the observation date.

For the original Windows-to-Pi installation, [the installer](install-pi.ps1) packages the runtime and enables the included systemd user service to start after reboot. It assumes SSH access as the Pi user `dust` and defaults to the hostname `dustpi.local`. Run `.\install-pi.ps1` in PowerShell from the repository or pass `-PiHost` with your Pi's address.

## Data and reproduction

- [Image manifest](imagery_manifest.jsonl) with dated NASA download URLs, coverage checks, split, and links to available masks. The 2022–2023 collection covers 730 calendar dates, including 700 image records that passed the project's quality checks. Remaining records include failed requests, duplicates, and low-coverage imagery. Run `python collect_training_years.py` to rebuild the two-year archive before retraining. This downloads hundreds of images and regenerates the local index.
- [Seed masks and image pairs](labels_v1/README.md) plus the [additional desert background mask](prototype/desert_check/2022-09-14_background.png). The deployed model used nine partially labeled 2022 scenes. Only explicitly labeled pixels entered training. Project annotations are visual interpretations with AI assistance.
- [Model training and comparison](prototype/compare_cnn.py). After rebuilding the archive, run `python prototype/compare_cnn.py` to train and compare models. To run only inference, the demo uses the included weights.
- [Two-storm evaluation regions and results](prototype/accuracy_check/results.csv), [cloud-edge and faint-dust results](prototype/accuracy_check/edge-results.csv), and [experimental model comparison](prototype/edge_candidate/comparison.csv).

Imagery credit goes to NASA's Global Imagery Browse Services (GIBS), part of the Earth Science Data and Information System. The source layers are MODIS corrected-reflectance true color from Aqua and Terra. The 840 × 660 images cover Iraq and neighboring terrain (37–51° E, 27–38° N). [NASA GIBS documentation](https://nasa-gibs.github.io/gibs-api-docs/) · [Explore Iraq in NASA Worldview](https://worldview.earthdata.nasa.gov/?v=37,27,51,38&t=2022-05-16)

## What we measured

| Image | CNN time on the Pi | Pixels marked as dust |
|---|---:|---:|
| May 16, 2022 | 4.75 seconds | 106,918 |
| September 1, 2023 | 4.73 seconds | 9,885 |

Timing includes reading a local image and computing its mask. In selected interior patches from two 2025 storms, the system marked all 744 visually labeled dust pixels. Across three harder patches it detected only 69 of 300 likely thin-dust pixels. Clouds can produce false detections near their edges. These small, selected samples do not establish whole-scene accuracy. The output describes visible dust at satellite observation time. Forecasting and measuring ground-level particulate concentration would require separate validation.
