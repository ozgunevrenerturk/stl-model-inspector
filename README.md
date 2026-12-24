# STL Model Inspector

Version 0.38.1 · Developer: Ozgun Evren Erturk

**Broken STL in, print-ready 3MF out.** One click repairs the mesh, finds the best side to print on, adds supports and saves a file your slicer can open. It runs on your own device: no account, no upload.

![A broken bracket is repaired, placed on the bed and given supports](docs/images/demo.gif)

**[Try it in your browser](https://ozgunevrenerturk.github.io/stl-model-inspector/)**, or download the repository and open `web/index.html`.

## What one click does

1. **Repairs** holes, flipped faces, duplicate and collapsed faces.
2. **Turns** the part to the side that needs the least support and stands firmly.
3. **Adds supports**, including inside holes, that do not touch the model surface.
4. **Checks** the size, how much of the overhang the supports reach, and whether surfaces cut through each other. Anything doubtful is marked "check first", never "ready".
5. **Saves one 3MF** (or STL) with the model and supports in place.

## Twelve support designs

Simple, tree, cathedral, snap-off, honeycomb, spiral, gyroid, origami, accordion, ribcage, diamond and hybrid. Click one to see it on your model.

![Tree supports under a shelf, with the design gallery](docs/images/support-designs.png)

The shapes differ in look and in how much material they use. Which one prints best has not been measured yet.

You still slice it in Bambu Studio, OrcaSlicer, PrusaSlicer or Cura, which know your printer and filament. Output is tested by slicing it with PrusaSlicer; the supports have not been tested on physical prints yet. [Tell us how yours went](https://github.com/ozgunevrenerturk/stl-model-inspector/issues).

The same from the command line:

```sh
pip install '.[desktop]'
stl-ready broken.stl ready.3mf --bed 220 220 250 --open
```

`--style tree-network` picks a support design. `--units in` reads a file made in inches. `--open` starts your slicer if one is found. `--no-supports` leaves supports to the slicer. Exit codes: 0 ready, 1 saved but needs checking, 2 no file made.

## Check a file from the command line

```sh
pip install .
stl-inspect --summary datasets/bracket_broken.stl
```

```text
datasets/bracket_broken.stl: Problems found
  5,947 triangles, 1 part(s), size 60 x 40 x 40
  surface area 9164.21, volume unknown (surface is not closed)
  - 49 open edges: the surface has holes
  - 13 edges shared by more than two faces
  - 38 edges where neighbouring faces point in opposite directions
  - 6 duplicate faces
  not checked: self intersections, wall thickness, vertex manifoldness, component orientation, physical printability
```

`--report result.html` also writes a readable report. Without `--summary` you get full JSON.

## Stop broken meshes in CI

The repository is also a GitHub Action. It fails the build when an STL is not watertight:

```yaml
- uses: ozgunevrenerturk/stl-model-inspector@main
  with:
    file: parts/bracket.stl
```

The same rules work locally: `stl-inspect --require-watertight --fail-on-non-manifold --fail-on-degenerate part.stl`

## Desktop app

```sh
pip install '.[desktop]'
stl-inspector-gui
```

On macOS, `./run_mac.sh` sets everything up. Tk must be available in your Python (`python3-tk` on Debian and Ubuntu).

![The support designer with tree supports on a shelf](docs/images/desktop-supports.png)

| Tool | What it does | Status |
|---|---|---|
| **Print ready** | Repair, orientation, supports and 3MF in one step, then opens your slicer | Experimental |
| Inspect, compare, section | Holes, non-manifold edges, flipped, duplicate and zero-area faces, volume, area | Stable |
| Repair | Removes bad faces, fixes orientation, fills flat holes, including holes that touch each other | Experimental |
| Supports | Tapered columns from the bed or standing on the model, checked for collisions | Experimental |
| Split | Cuts by plane or to fit a printer; adds pins or magnet pockets | Experimental |
| Optimize | Reduce, smooth, remesh, thicken, hollow | Experimental |
| Create, convert | Lithophanes, text, SVG, lattices; STL, OBJ, PLY and 3MF | Experimental |

Your original file is never overwritten.

## What it does not promise

A watertight mesh can still fail to print. Checks that did not run are listed as "not checked", never as passed. Supports have not been tested on physical prints. STL files carry no units, so sizes are shown as they are in the file. Details: [scope and limitations](docs/LIMITATIONS.md).

## Development

```sh
pip install -e '.[desktop,dev]'
python -m unittest discover -s tests
```

Good places to start: [product rules](docs/PRODUCT_RULES.md), [starter tasks](docs/STARTER_TASKS.md), [roadmap](ROADMAP.md), [contributing](CONTRIBUTING.md), [support profiles](community/README.md), [changelog](CHANGELOG.md).

## License

[MIT](LICENSE). Made by [Ozgun Evren Erturk](https://ozgunevrenerturk.com/).
