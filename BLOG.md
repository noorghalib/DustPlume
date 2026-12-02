# Can a 1 GB Raspberry Pi spot a dust storm over Iraq?

On May 16, 2022, a pale plume stretched across central and southern Iraq. In the satellite image, its curved southern edge is easy to trace. Farther west, the haze fades into desert of almost the same color. I built DustPlume to see how much of that distinction a small computer could learn.

DustPlume runs on my Raspberry Pi 3 Model B. The Pi checks NASA for recent satellite imagery, downloads a scene covering Iraq, and runs a small convolutional neural network (CNN) on it. The result is a map I can open over Wi-Fi. My favorite part of the Arabic-first dashboard is the comparison slider. I can drag it across a river, a cloud, or the edge of a plume and see exactly where the model marked dust.

I collected imagery across 2022 and 2023. Of the image records, 700 passed the project's quality checks. The deployed CNN learned from **nine partially labeled scenes**. I used AI-assisted visual labels for recognizable dust and background and left uncertain pixels out of training. I trained the model on the laptop and gave the Pi the job it would do every day: process a new image on its own.

On the May 16 storm, the Pi took **4.75 seconds** to produce a mask. On a clearer scene from September 1, 2023, it took **4.73 seconds**. Looking at that second image taught me more than the timing did. Most of the open desert stayed clear, but scattered detections in the northeast followed the edges of clouds.

I checked that weakness on images outside training. The model found all 744 pixels in selected dust patches from two documented 2025 storms, yet found only 69 of 300 pixels in three patches I evaluated as likely thin dust. Those numbers describe the marked patches. They explain why I keep the original image visible alongside each prediction.

The finished prototype checks for imagery hourly and publishes each usable new scene with its acquisition date. It gives me a way to inspect where dust appeared over Iraq during a satellite pass. The most useful improvement would be better recognition of those faint edges, where even a person has to look twice.

**Code and data**

- [DustPlume on GitHub](https://github.com/noorghalib/DustPlume)
- [Two-year Iraq imagery index with individual download links](https://github.com/noorghalib/DustPlume/blob/main/imagery_manifest.jsonl)
- [Project seed labels and image pairs](https://github.com/noorghalib/DustPlume/tree/main/labels_v1)
- [Download the May 16 Aqua image](https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap&LAYERS=MODIS_Aqua_CorrectedReflectance_TrueColor&STYLES=&SRS=EPSG%3A4326&BBOX=37%2C27%2C51%2C38&WIDTH=840&HEIGHT=660&FORMAT=image%2Fpng&TIME=2022-05-16) · [Download a Terra sample](https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap&LAYERS=MODIS_Terra_CorrectedReflectance_TrueColor&STYLES=&SRS=EPSG%3A4326&BBOX=37%2C27%2C51%2C38&WIDTH=840&HEIGHT=660&FORMAT=image%2Fpng&TIME=2022-03-16)
- [NASA's description of the January 2025 storm](https://modis.gsfc.nasa.gov/gallery/individual.php?db_date=2025-02-02) · [May 2025 storm](https://modis.gsfc.nasa.gov/gallery/individual.php?db_date=2025-05-09)

Imagery courtesy of NASA Global Imagery Browse Services (GIBS), part of NASA's Earth Science Data and Information System. [NASA GIBS](https://nasa-gibs.github.io/gibs-api-docs/)
