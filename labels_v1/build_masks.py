"""Rasterize visually interpreted regions on the original 840 x 660 Aqua grid."""
import json
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
# Coordinates are (x, y) from top left. Regions outside polygons are unknown.
# Each entry contains visible dust cores followed by clearly visible background.
regions = {
    "2022-05-05": (
        [[(467,392),(509,348),(552,345),(558,397),(551,443),(531,498),(465,514),(421,519),(398,489),(450,469)]],
        [[(20,301),(76,310),(109,356),(88,388),(27,367)]]),
    "2022-05-16": (
        [[(529,301),(560,305),(599,326),(617,349),(613,379),(591,432),(594,477),(577,501),(545,524),(505,537),(479,566),(454,573),(439,561),(464,517),(486,468),(493,419),(518,380)]],
        [[(17,295),(53,299),(94,330),(138,363),(124,405),(58,391),(19,357)],
         [(736,514),(785,502),(806,531),(821,589),(782,606),(740,578)]]),
    "2022-05-23": (
        [[(502,403),(540,419),(574,430),(613,447),(632,471),(636,509),(629,544),(607,575),(579,608),(559,618),(544,575),(526,532),(522,490),(506,445)]],
        [[(60,455),(95,463),(122,488),(109,501),(56,493)]]),
    "2022-05-20": ([], [[(662,275),(719,250),(780,266),(804,315),(740,327),(685,309)],
                          [(555,396),(616,370),(663,377),(651,411),(577,426)]]),
    "2022-05-25": ([], [[(265,210),(341,212),(392,234),(412,281),(379,301),(309,282)],
                          [(433,311),(534,316),(596,372),(618,410),(580,422),(494,382),(451,359)],
                          [(630,310),(706,281),(788,306),(797,344),(696,368)]]),
    "2022-06-13": (
        [[(475,265),(503,238),(527,251),(542,291),(538,319),(510,326),(477,299)]],
        [[(54,351),(135,342),(195,381),(206,421),(149,445),(52,414)],
         [(726,514),(776,495),(808,539),(815,607),(759,580)]]),
    "2022-07-03": (
        [[(414,258),(442,251),(477,261),(520,282),(548,299),(550,307),(511,294),(478,281),(445,273),(420,273)]],
        [[(576,191),(620,169),(690,185),(719,232),(655,249),(608,225)],
         [(175,489),(246,481),(278,507),(254,536),(193,537)]]),
    "2022-10-12": ([], [[(285,174),(344,168),(375,201),(400,250),(390,279),(317,263)],
                          [(452,307),(506,292),(563,308),(615,369),(601,409),(535,400),(481,364)],
                          [(550,153),(649,143),(752,203),(758,288),(691,299),(589,242)]]),
}

def build():
    (OUT / "masks").mkdir(exist_ok=True)
    rows = []
    sheet = Image.new("RGB", (840, 4 * 190), "white")
    for i, (day, (dust, background)) in enumerate(regions.items()):
        stem = f"Iraq_Aqua_{day}"
        src = ROOT / "satellite_images" / (stem + ".png")
        dst = OUT / "masks" / (stem + ".png")
        with Image.open(src) as source:
            assert source.size == (840, 660)
            rgb = source.convert("RGB")
            alpha = source.convert("RGBA").getchannel("A")
        mask = Image.new("L", rgb.size, 255)
        draw = ImageDraw.Draw(mask)
        for value, polygons in [(0, background), (1, dust)]:
            for polygon in polygons:
                draw.polygon(polygon, fill=value)
        mask.paste(255, mask=rgb.convert("L").point(lambda v: 255 if v == 0 else 0))
        mask.paste(255, mask=alpha.point(lambda v: 255 if v == 0 else 0))
        mask.save(dst)
        with Image.open(dst) as saved:
            assert saved.size == rgb.size and saved.mode == "L"
            assert saved.tobytes() == mask.tobytes()
            counts = saved.histogram()
            assert counts[0] and counts[255] and bool(counts[1]) == bool(dust)
            assert counts[0] + counts[1] + counts[255] == rgb.width * rgb.height
        rows.append(dict(date=day, image=src.relative_to(ROOT).as_posix(),
                         mask=dst.relative_to(ROOT).as_posix(), split="development",
                         dust_pixels=counts[1], background_pixels=counts[0], ignore_pixels=counts[255]))
        x, y = (i % 2) * 420, (i // 2) * 190
        sheet.paste(rgb.resize((210, 165)), (x, y))
        overlay = rgb.copy()
        for value, color in [(0, "cyan"), (1, "red")]:
            tint = Image.blend(rgb, Image.new("RGB", rgb.size, color), .6)
            overlay.paste(tint, mask=mask.point(lambda p: 255 if p == value else 0))
        sheet.paste(overlay.resize((210, 165)), (x+210, y))
        ImageDraw.Draw(sheet).text((x+4, y+167), day + "   red: dust   cyan: background", fill="black")
    sheet.save(OUT / "review.png")
    (OUT / "pairs.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(len(rows), {k:sum(r[k] for r in rows) for k in ("dust_pixels","background_pixels","ignore_pixels")})

if __name__ == "__main__":
    build()
