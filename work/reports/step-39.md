STEP 39: Materials, assembly, delivery van and profit: PASS
Delivered:
- Three raw materials combine into six products in an assembler; the shelf is a real buffer and a
  delivery van ships products out of the building for good.
- Every episode and every live frame reports revenue, every cost line and net profit.
- The viewer draws products on real shelf cells, shows the van, colours raw boxes by material and
  leads the Metrics panel with shelf stock, products, shipments and profit; a generated logo
  replaces the CSS mark.
Evidence:
- Nominal seed 7 at 600 ticks: 38 admitted, 17 combined, 17 delivered, 15 shipped, revenue
  13,700, cost 4,254, profit 9,446.
- `work/smoke_materials.py` over every preset: conservation, box list length and staged capacity
  hold on every tick.
- Viewer run at T+0600: profit 9,712, revenue 14,000, cost 4,288, zero console errors.
Decisions:
- D-044 three raw materials, six recipes, output channel and counter conservation.
- D-045 van cycle 90 ticks, load window 8, capacity 6, SHIPPED terminal, economics block.
- D-046 shelf cells, van entity, metrics order, generated logo, `ff-ui-design` skill.
Risks/debt:
- Every product used one amber colour; per-recipe colours landed in step 40 (D-051).
Next: step 40: profitable recipes, episode index and per-recipe viewer.
