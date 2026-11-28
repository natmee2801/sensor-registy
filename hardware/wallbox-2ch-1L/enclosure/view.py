"""Show the enclosure in VS Code's OCP CAD Viewer (pip install ocp_vscode; extension bernhard-42.ocp-cad-viewer).

Open the viewer (OCP icon in the side bar), then run this file. Edit params.py and re-run to see changes.
"""
from pathlib import Path

from build123d import import_step
from ocp_vscode import show

from base import make_base
from board import load_board
from checks import export_board_step
from lid import make_lid
from stand import make_stand, stand_pose

HERE = Path(__file__).resolve().parent
PCB = HERE.parent / "wallbox-2ch-1L.kicad_pcb"

b = load_board(PCB)
pose = stand_pose(b)
board = import_step(str(export_board_step(PCB, HERE / "build" / "board.step")))
base, lid, stand = make_base(b), make_lid(b), make_stand(b)
show(pose * base, pose * lid, stand, pose * board,
     names=["base", "lid", "stand", "board"],
     colors=["#5b7fa6", "#d9d4c7", "#8a8a8a", "#2f7d4a"], alphas=[1.0, 0.6, 1.0, 1.0])
