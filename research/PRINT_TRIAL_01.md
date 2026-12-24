# First print trial: bracket

File: `trial_01_bracket.3mf`, made with `stl-ready datasets/bracket_broken.stl`. Size about 61 x 40 x 40 mm.

1. Open it in your slicer. Switch slicer supports **off**. Use 0.2 mm layers, a 0.4 mm nozzle and PLA.
2. Look at the layer preview. The columns inside the large hole must start on the hole's floor.
3. Print it. Photograph it before and after removing the supports.
4. Print `datasets/bracket.stl` once more with your slicer's own supports, for comparison.
5. Add one row per print to `print_trials.csv`, failures included. Repeat each at least three times before drawing conclusions.

| Column | What to write |
|---|---|
| success | yes, partly or no |
| removal_seconds | time to remove the supports |
| surface_damage | none, light or heavy, inside the hole |
| actual_mass_g | weight on a scale, supports included |
