"""Generate the two-sheet vector PDF for the flanged bushing CAD demo."""

import argparse
from math import atan2, cos, pi, sin
from pathlib import Path

import ezdxf
from reportlab.lib import colors
from reportlab.pdfgen.canvas import Canvas


def create_cad_pdf(out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    pdf = Canvas(str(out), pagesize=(842, 595), pageCompression=1)
    pdf.setTitle("FB-100 Flanged Bushing Assembly")
    pdf.setSubject("CAD drawing with orthographic and exploded isometric views")
    black = colors.HexColor("#161A1E")
    gray = colors.HexColor("#454C52")
    light = colors.HexColor("#EAEDEF")
    rows = [
        ("ITEM", "PART NO", "DESCRIPTION", "QTY", "MATERIAL"),
        ("1", "MP-101", "Mounting plate", "1", "Steel"),
        ("2", "FB-202", "Flanged bushing", "1", "Bronze"),
        ("3", "RR-303", "Retaining ring", "1", "Spring steel"),
    ]
    drawing = ezdxf.new(units=4)
    for layer in ("OBJECT", "DIMENSION", "CENTER", "HIDDEN"):
        drawing.layers.new(layer)
    model = drawing.modelspace()
    styles = {
        "OBJECT": (0.95, []), "DIMENSION": (0.55, []),
        "CENTER": (0.45, [9, 3, 1, 3]), "HIDDEN": (0.50, [4, 2]),
    }

    def note(x, y, value, size=10, bold=False, center=False):
        pdf.setFillColor(black)
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        if center:
            pdf.drawCentredString(x, y, value)
        else:
            pdf.drawString(x, y, value)

    def segment(a, b, layer="OBJECT"):
        model.add_line(a, b, dxfattribs={"layer": layer})

    def outline(points, layer="OBJECT", closed=True):
        model.add_lwpolyline(points, close=closed, dxfattribs={"layer": layer})

    def box(x1, y1, x2, y2, layer="OBJECT"):
        outline([(x1,y1), (x2,y1), (x2,y2), (x1,y2)], layer)

    def circle(x, y, radius, layer="OBJECT"):
        model.add_circle((x,y), radius, dxfattribs={"layer": layer})

    def plot_geometry():
        for entity in list(model):
            width, dash = styles[entity.dxf.layer]
            pdf.setStrokeColor(black if entity.dxf.layer == "OBJECT" else gray)
            pdf.setLineWidth(width)
            pdf.setDash(dash)
            if entity.dxftype() == "LINE":
                a, b = entity.dxf.start, entity.dxf.end
                pdf.line(a.x, a.y, b.x, b.y)
            elif entity.dxftype() == "CIRCLE":
                center = entity.dxf.center
                pdf.circle(center.x, center.y, entity.dxf.radius)
            else:
                points = list(entity.get_points("xy"))
                path = pdf.beginPath()
                path.moveTo(*points[0])
                for point in points[1:]:
                    path.lineTo(*point)
                if entity.closed:
                    path.close()
                pdf.drawPath(path)
            model.delete_entity(entity)
        pdf.setDash()

    def sheet(title, number):
        box(22, 22, 820, 573, "DIMENSION")
        segment((22, 519), (820, 519), "DIMENSION")
        note(40, 539, title, 21, True)
        box(22, 22, 820, 69, "DIMENSION")
        for x in (260, 468, 566, 654, 724):
            segment((x, 22), (x, 69), "DIMENSION")
        footer = (
            (34, "ASSEMBLY", "Flanged bushing"),
            (271, "DRAWING NO.", "FB-100"),
            (480, "UNITS", "mm"),
            (578, "SCALE", "NTS"),
            (666, "REVISION", "A"),
            (736, "SHEET", f"{number} / 2"),
        )
        for x, label, value in footer:
            note(x, 53, label, 8)
            note(x, 34, value, 12, True)

    def arrow(tip, toward):
        angle = atan2(toward[1]-tip[1], toward[0]-tip[0])
        for delta in (-0.40, 0.40):
            segment(tip, (tip[0]+7*cos(angle+delta), tip[1]+7*sin(angle+delta)), "DIMENSION")

    def horizontal_dim(left, right, edge, y, value):
        for x in (left,right):
            segment((x,edge+4), (x,y+5), "DIMENSION")
        middle = (left+right)/2
        segment((left,y), (middle-13,y), "DIMENSION")
        segment((middle+13,y), (right,y), "DIMENSION")
        arrow((left,y),(right,y))
        arrow((right,y),(left,y))
        note(middle,y-3,value,10,center=True)

    def leader(anchor, elbow, end, label):
        outline([anchor, elbow, end], "DIMENSION", closed=False)
        arrow(anchor, elbow)
        note(end[0]+5, end[1]-3, label)

    def balloon(anchor, elbow, center, item):
        end = (center[0]-12, center[1])
        outline([anchor, elbow, end], "DIMENSION", closed=False)
        arrow(anchor, elbow)
        circle(*center, 12, "DIMENSION")
        note(center[0], center[1]-3.7, str(item), 11, True, True)

    sheet("Orthographic assembly drawing", 1)
    cx, cy = 255, 333
    left, right, bottom, top = 135, 375, 233, 433
    box(left,bottom,right,top)
    for x in (155,355):
        for y in (253,413):
            circle(x,y,8)
            segment((x-13,y),(x+13,y),"CENTER")
            segment((x,y-13),(x,y+13),"CENTER")
    circle(cx,cy,44)
    circle(cx,cy,20)
    segment((cx-57,cy),(cx+57,cy),"CENTER")
    segment((cx,cy-57),(cx,cy+57),"CENTER")
    horizontal_dim(left,right,top,462,"120")
    for y in (bottom,top):
        segment((90,y),(left-4,y),"DIMENSION")
    segment((96,bottom),(96,cy-12),"DIMENSION")
    segment((96,cy+12),(96,top),"DIMENSION")
    arrow((96,bottom),(96,top))
    arrow((96,top),(96,bottom))
    note(96,cy-3,"100",10,center=True)
    leader((161,419),(181,442),(197,442),"4x Ø8 THRU")
    leader((285,365),(326,391),(349,391),"Ø44")
    leader((269,319),(313,294),(349,294),"Ø20")
    note(cx, 209, "FRONT VIEW", 10, True, True)
    plate_front, plate_back = 144, 128
    box(left,plate_back,right,plate_front)
    box(cx-44,plate_front,cx+44,plate_front+8)
    box(cx-30,plate_back-16,cx+30,plate_back)
    for x in (cx-20,cx+20):
        segment((x,112),(x,152),"HIDDEN")
    for x in (cx-30,cx+30):
        segment((x,128),(x,144),"HIDDEN")
    segment((cx,102),(cx,162),"CENTER")
    leader((375,135),(396,114),(414,114),"8 THK")
    note(cx, 91, "TOP VIEW", 10, True, True)

    note(474,455,"PARTS LIST",12,True)
    xs = (474,517,576,682,719,803)
    table_top, row_h = 434, 25
    pdf.setFillColor(light)
    pdf.rect(xs[0],table_top-row_h,xs[-1]-xs[0],row_h,fill=1,stroke=0)
    for i in range(5):
        y = table_top-i*row_h
        segment((xs[0],y),(xs[-1],y),"DIMENSION")
    for x in xs:
        segment((x,table_top),(x,table_top-4*row_h),"DIMENSION")
    for index, row in enumerate(rows):
        for x,value in zip(xs,row):
            note(x+5,table_top-16-index*row_h,value,9,bold=index==0)
    note(474,290,"ASSEMBLY NOTES",11,True)
    note(474,270,"Mounting plate: 120 x 100 x 8 mm.")
    note(474,253,"Bushing flange: Ø44 mm. Bore: Ø20 mm.")
    note(474,236,"Four Ø8 mm holes on a 100 x 80 mm pattern.")
    note(474,219,"See sheet 2 for assembly order.")
    note(474,112,"Demonstration drawing",10,True)
    plot_geometry()
    pdf.showPage()

    sheet("Exploded isometric assembly", 2)
    origin_x,origin_y = 320,257
    def project(x,y,z):
        return (origin_x+(x-y)*1.72, origin_y+(x+y)*0.99+z*1.98)

    def loop(r,z,x=0,y=0,start=0,stop=2*pi,closed=True):
        outline([project(x+r*cos(start+(stop-start)*i/72),y+r*sin(start+(stop-start)*i/72),z)
                 for i in range(73)], closed=closed)

    def cylinder_side(radius,bottom,top):
        for t in (-pi/4,3*pi/4):
            segment(project(radius*cos(t),radius*sin(t),bottom),project(radius*cos(t),radius*sin(t),top))
        loop(radius,bottom,start=3*pi/4,stop=7*pi/4,closed=False)

    corners = [(-60,-50),(60,-50),(60,50),(-60,50)]
    outline([project(x,y,0) for x,y in corners])
    front = [corners[3],corners[0],corners[1]]
    outline([project(x,y,-8) for x,y in front], closed=False)
    for x,y in front:
        segment(project(x,y,-8),project(x,y,0))
    for x in (-50,50):
        for y in (-40,40):
            loop(4,0,x,y)
    loop(15,0)

    cylinder_side(15,73,96)
    cylinder_side(22,96,100)
    loop(22,100)
    loop(10,100)

    loop(18,-80,start=-pi/2+0.15,stop=3*pi/2-0.15,closed=False)
    loop(13,-80,start=-pi/2+0.20,stop=3*pi/2-0.20,closed=False)
    for sign in (-1,1):
        segment(project(sign*18*sin(0.15),-18*cos(0.15),-80),
                project(sign*13*sin(0.20),-13*cos(0.20),-80))
    for z1,z2 in ((-88,-86),(-73,-13),(3,66),(113,122)):
        segment(project(0,0,z1),project(0,0,z2),"CENTER")
    balloon(project(40,-50,0),(552,235),(591,235),1)
    balloon(project(20,-9,100),(539,458),(591,458),2)
    balloon(project(14,-10,-80),(538,108),(591,108),3)
    note(613,454,"Flanged bushing",12,True)
    note(613,231,"Mounting plate",12,True)
    note(613,104,"Retaining ring",12,True)
    note(54,474,"Item numbers match the parts list on sheet 1.",10)
    plot_geometry()
    pdf.showPage()
    pdf.save()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("samples/flanged_bushing_cad_drawing.pdf"),
        help="Output path for the two-sheet PDF",
    )
    args = parser.parse_args()
    create_cad_pdf(args.output)
    print(args.output.resolve())


if __name__ == "__main__":
    main()
