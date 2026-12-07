"""Gera dois modelos VRML de visualização para as pegadas do projeto.

Usa as dimensões externas do SC56-11SRWA e as do cartucho 5 x 20 mm.
Clipes, materiais e segmentos são aproximações gráficas.
"""
from argparse import ArgumentParser
from math import cos, pi, sin
from pathlib import Path


DIRECTORY = Path(__file__).resolve().with_name("modelos3d")
METAL = (0.68, 0.70, 0.73)
DISPLAY_BODY = (0.30, 0.32, 0.34)
DISPLAY_FACE = (0.14, 0.17, 0.19)
DIFFUSER = (0.69, 0.68, 0.65)
CERAMIC = (0.90, 0.87, 0.78)
MODELS = {"DS1": "SC56-11SRWA", "DS2": "SC56-11SRWA", "F1": "F1-Clipes-111-5x20"}


def units(values):
    # O KiCad importa coordenadas VRML em décimos de polegada.
    return " ".join(f"{value / 2.54:.6f}" for value in values)


def shape(center, geometry, color, rotation=None):
    material = " ".join(str(value) for value in color)
    turn = f"  rotation {rotation}\n" if rotation else ""
    return (
        "Transform {\n"
        f"  translation {units(center)}\n"
        f"{turn}"
        f"  children [ Shape {{ appearance Appearance {{ material Material {{ diffuseColor {material} }} }}\n"
        f"    geometry {geometry} }} ]\n"
        "}\n"
    )


def box(center, size, color, angle=0):
    turn = f"0 0 1 {angle:.8g}" if angle else None
    return shape(center, f"Box {{ size {units(size)} }}", color, turn)


def cylinder(center, radius, length, color, axis):
    sides = 36
    points = []
    for axial in (-length / 2, length / 2):
        for index in range(sides):
            theta = 2 * pi * index / sides
            a,b = radius * cos(theta), radius * sin(theta)
            points.append((axial, a, b) if axis=="x" else (a, b, axial))
    faces = [tuple(reversed(range(sides))), tuple(range(sides, 2*sides))]
    for index in range(sides):
        following = (index+1) % sides
        faces.append((index, following, following+sides, index+sides))
    vertices = ",\n      ".join(units(point) for point in points)
    indices = ",\n      ".join(" ".join(str(i) for i in face) + " -1" for face in faces)
    geometry = (f"IndexedFaceSet {{ coord Coordinate {{ point [\n      {vertices}\n    ] }}\n"
                f"    coordIndex [\n      {indices}\n    ] }}")
    return shape(center, geometry, color)


def display():
    shapes = [
        box((0, 0, 4.55), (12.70, 19.05, 6.90), DISPLAY_BODY),
        box((0, 0, 7.91), (12.3, 18.64, .18), DISPLAY_FACE),
    ]
    for y in (-7.62, 7.62):
        for col in range(-2, 3):
            shapes.append(box((col*2.54, y, -1.45), (.50, .50, 5.1), METAL))
    for x, y in ((0.65, 6.45), (-0.2, 0), (-1.05, -6.45)):
        shapes.append(box((x, y, 8.015), (6.15, 1.16, .17), DIFFUSER))
    for x, y in ((-2.78, 3.25), (3.47, 3.25), (-3.63, -3.25), (2.62, -3.25)):
        shapes.append(box((x, y, 8.015), (1.12, 5.22, .17), DIFFUSER, angle=-.145))
    shapes.append(cylinder((4.45, -6.63, 8.015), .72, .17, DIFFUSER, "z"))
    return shapes


def fuse():
    shapes = [
        cylinder((10, 0, 4.40), 2.40, 13.40, CERAMIC, "x"),
        cylinder((1.65, 0, 4.40), 2.50, 3.30, METAL, "x"),
        cylinder((18.35, 0, 4.40), 2.50, 3.30, METAL, "x"),
    ]
    for x in (2.5, 17.5):
        shapes.append(box((x, 0, .6), (5.75, 4.80, .8), METAL))
        for y in (-1.94, 1.94):
            shapes.append(box((x, y, 2.75), (2.8, .55, 4.10), METAL))
    for x in (0, 5, 15, 20):
        shapes.append(box((x, 0, -1.05), (.68, .48, 3.4), METAL))
    return shapes


def attach(board):
    import pcbnew as pcb

    seen = set()
    for footprint in board.GetFootprints():
        ref = footprint.GetReference()
        if ref in MODELS:
            model = pcb.FP_3DMODEL()
            model.m_Filename = "${KIPRJMOD}/modelos3d/" + MODELS[ref] + ".wrl"
            footprint.Models().clear()
            footprint.Add3DModel(model)
            seen.add(ref)
    assert seen == MODELS.keys(), f"Referências ausentes: {MODELS.keys() - seen}"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--placa", type=Path, help="Atualiza os caminhos 3D na placa indicada.")
    args = parser.parse_args()
    DIRECTORY.mkdir(exist_ok=True)
    for name, solids in (("SC56-11SRWA", display()), ("F1-Clipes-111-5x20", fuse())):
        (DIRECTORY / f"{name}.wrl").write_text(
            "#VRML V2.0 utf8\n# Modelo de visualização IFSP criado em modelos_3d.py.\n"
            + "".join(solids), encoding="utf-8"
        )
    if args.placa:
        import pcbnew as pcb

        board = pcb.LoadBoard(str(args.placa))
        attach(board)
        pcb.SaveBoard(str(args.placa), board)


if __name__ == "__main__":
    main()
