"""Drive the three-brick fixture by visible pixels and check independent LDraw transforms."""
from io import BytesIO
from time import monotonic
from PIL import Image, ImageFilter
from playwright.sync_api import expect

from catalogue import save
from document_journeys import current_source, disk, record_write, save_named, unique
from document_oracle import compare
from journeys import button, capture, check, choose_scene, count


def locate_colours(image,colours):
    image=image.convert("RGB")
    w,h=image.size
    pixels=image.load()
    masks={name:Image.new("L",(w//2,h//2)) for name in colours}
    canvases={name:mask.load() for name,mask in masks.items()}
    for y in range(h//5,h*4//5,2):
        for x in range(w//12,w*11//12,2):
            r,g,b=pixels[x,y]
            colour=("red" if r>65 and r>1.6*max(g,b) else "blue" if b>65 and b>1.6*r and b>1.3*g else
                    "green" if g>45 and g>1.5*r and g>=.92*b else None)
            if colour in masks:
                canvases[colour][x//2,y//2]=255
    result={}
    for colour,mask in masks.items():
        # Thin world-axis lines have the same colours as the fixtures.
        # Keep points surrounded by a solid patch before choosing a click location.
        interior=mask.filter(ImageFilter.MinFilter(3))
        bounds=interior.getbbox()
        check(bounds,f"No solid area of {colour} brick")
        x0,y0,x1,y1=bounds
        points=[(2*x,2*y) for y in range(y0,y1) for x in range(x0,x1) if interior.getpixel((x,y))]
        check(len(points)>=8,f"No visible area of {colour} brick")
        xs,ys=zip(*points)
        cx,cy=sorted(xs)[len(xs)//2],sorted(ys)[len(ys)//2]
        result[colour]=min(points,key=lambda point:(point[0]-cx)**2+(point[1]-cy)**2)
    return result

def visible_pieces(page,canvas,colours):
    deadline=monotonic()+10
    last={}
    while monotonic()<deadline:
        with Image.open(BytesIO(canvas.screenshot())) as image:
            try:
                current=locate_colours(image,colours)
            except AssertionError:
                current={}
        if current and last and all(abs(current[k][i]-last[k][i])<=2 for k in current for i in (0,1)):
            return current
        last=current
        page.wait_for_timeout(180)
    raise AssertionError("Fixture colour regions did not settle in the viewport")


def transform_source(source, operation, pair):
    # Official 3001 has vertical geometry centre at LDraw y=10. The two centres
    # are equally spaced about x=-15. LDraw Y points down.
    rotations = {"rotate-x": ((1,0,0),(0,0,1),(0,-1,0)),
                 "rotate-y": ((0,0,-1),(0,1,0),(1,0,0)),
                 "rotate-z": ((0,1,0),(-1,0,0),(0,0,1))}
    scale = {"scale-double": 2, "scale-half": .5, "scale-inverse": 1}.get(operation, 1)
    matrix = rotations.get(operation, ((scale,0,0),(0,scale,0),(0,0,scale)))
    pivot = (-15 if pair else -90, 10, 0)
    def apply(vec):
        return [sum(a*b for a,b in zip(row, vec)) for row in matrix]
    output = []
    for line in source.decode().splitlines():
        t = line.split()
        if t[:2] in ([["1","4"],["1","1"]] if pair else [["1","4"]]):
            pos = [float(t[i+2])-pivot[i] for i in range(3)]
            rotation = [list(map(float,t[i:i+3])) for i in (5,8,11)]
            new_pos = [v+c for v,c in zip(apply(pos),pivot)]
            new_rot = zip(*(apply(column) for column in zip(*rotation)))
            numbers = new_pos + [v for row in new_rot for v in row]
            line = " ".join(t[:2] + [f"{n:g}" for n in numbers] + t[14:])
        output.append(line)
    return "\n".join(output).encode()


def interact(page, folder, variant):
    key = variant["key"]
    scene = "mixed.ldr" if key == "geometry" else "triad.ldr"
    choose_scene(page, scene)
    count(page, "Pieces", 2 if key == "geometry" else 3)
    canvas = page.locator(".canvas3d-container canvas")
    colours = ["red","blue"] if key == "geometry" else ["red","blue","green"]
    points = visible_pieces(page, canvas, colours)
    capture(page, folder, "before")
    selection={"scene":scene,"canvas_points":points,"action":key,"gestures":[]}
    save(folder/"selection.json",selection)
    def click(colour, modifiers=None):
        x, y = points[colour]
        canvas.click(position={"x":x,"y":y}, modifiers=modifiers or [])
        selection["gestures"].append({"colour":colour,"point":[x,y],"modifiers":modifiers or [],
                                      "status":page.locator(".status-display").inner_text()})
        save(folder/"selection.json",selection)
    if key == "geometry":
        box = canvas.bounding_box()
        x, y = box["x"]+box["width"]*.5, box["y"]+box["height"]*.72
        page.mouse.move(x,y)
        page.mouse.down()
        page.mouse.move(x+60,y+25,steps=12)
        page.mouse.up()
        visible_pieces(page,canvas,colours)
    else:
        click("red")
        count(page,"Selected",1)
        expect(button(page,"Top")).to_be_enabled()
        pair = key.endswith("-pair")
        if pair or key == "selection-toggle":
            click("blue",["Shift"])
            count(page,"Selected",2)
        if key == "selection-toggle":
            expect(page.locator(".selected-piece-line")).to_have_count(2)
            click("blue",["Shift"])
            count(page,"Selected",1)
            expect(page.locator(".selected-piece-line")).to_have_count(1)
            highlighted=page.evaluate("""() => {
                const model=monaco.editor.getEditors()[0].getModel();
                return model.getAllDecorations()
                    .filter(d => d.options.className === 'selected-piece-line')
                    .map(d => model.getLineContent(d.range.startLineNumber));
            }""")
            selection["remaining_highlight"]=highlighted
            save(folder/"selection.json",selection)
            red_line=next(line for line in disk(page,scene).decode().splitlines() if line.startswith("1 4 "))
            check(len(highlighted)==1 and highlighted[0].split()==red_line.split(),
                  "Editor did not highlight the remaining red placement")
            button(page,"Select All (3)").click()
            count(page,"Selected",3)
            canvas.click(position={"x":12,"y":canvas.bounding_box()["height"]*.7})
            count(page,"Selected",0)
            click("red")
            page.keyboard.press("Escape")
            count(page,"Selected",0)
            expect(button(page,"Top")).to_be_disabled()
        else:
            source = disk(page,scene)
            operation = key.rsplit("-",1)[0]
            expected = transform_source(source,operation,pair)
            if operation.startswith("rotate-"):
                button(page,"Rotate").click()
                button(page,operation[-1].upper()+"+90°").click()
            else:
                button(page,"Scale").click()
                for label in {"scale-double":["2x"],"scale-half":["0.5x"],"scale-inverse":["2x","0.5x"]}[operation]:
                    button(page,label).click()
            capture(page,folder,"after")
            actual = (current_source(page) or "").encode()
            (folder/"editor-after.ldr").write_bytes(actual)
            part_lines = lambda data: b"\n".join(line for line in data.splitlines() if line.startswith(b"1 "))
            verdict = compare(part_lines(expected),part_lines(actual))
            save(folder/"transform.json",verdict)
            dest = unique()
            response = save_named(page,dest)
            record_write(page,folder,scene,source,expected,dest,response)
            check(verdict["matches"], f"Editor transform differs: {verdict}")
    capture(page,folder,"after")
