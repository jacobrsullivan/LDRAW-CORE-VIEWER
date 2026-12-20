"""Pixel checks for the car frame and the single red starter brick."""
from PIL import Image


def clipped_edges(image):
    if "A" in image.getbands():
        # Firefox can round a fractional element box up to a transparent last
        # row. Measure the edge of the painted canvas, including its last pixel.
        bounds = image.getchannel("A").getbbox()
        if bounds is None:
            raise ValueError("Canvas screenshot is fully transparent")
        image = image.crop(bounds)
    grey = image.convert("L")
    w, h = grey.size
    strips = {"left":(0,0,2,h),"right":(w-2,0,w,h),
              "top":(0,0,w,2),"bottom":(0,h-2,w,h)}
    clipped = []
    for side, box in strips.items():
        sample = grey.crop(box)
        hist = sample.histogram()
        # Allow isolated grid and axis intersections. A contiguous car body or tyre
        # at the crop boundary occupies substantially more pixels.
        if sum(hist[:100]) > max(16, max(sample.size)*.035):
            clipped.append(side)
    return clipped

def starter_mask(canvas):
    """Keep the red geometry silhouette, excluding the toolbar and status area."""
    w, h = canvas.size
    sample = canvas.crop((w // 8, h // 8, 7 * w // 8, 7 * h // 8)).convert("RGB").resize((120, 120))
    mask = Image.new("L", sample.size)
    mask.putdata([255 if r > 65 and r > 1.6 * max(g, b) else 0
                  for r, g, b in sample.get_flattened_data()])
    return mask
