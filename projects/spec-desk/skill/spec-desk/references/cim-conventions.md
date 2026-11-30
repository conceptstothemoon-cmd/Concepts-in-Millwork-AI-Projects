# CIM conventions

## Shop drawings (CMI/CIM drawing conventions)

- Sheet series: M = casework-millwork drawings, P = wall paneling, V = vanity, S = sill, ST = steel, DR = door,
  W = window, T = trim, SC = sink cutout sheets, L = locator plans, INDEX = drawing index.
- Each view title shows the view number, view type, view name, scale, and "RE:" followed by the architect's reference
  (sheet or detail) the view was drawn from, e.g. "ELEVATION - BREAK ROOM 201 1/2" = 1'-0" RE: 3/A-501".
- Room tags show the room name, the architect's room number, and the CIM drawing number.
- Item tags such as 101.01 combine the CIM drawing number, the product number, and the room schedule sequence number.
  They match the estimate's ITEM TO BE PRICED.
- Trim tags (T.00), door, window, panel and sill tags point to CIM schedules for sizes.
- Section, detail and elevation tags are circles with the number on top and the sheet below.
- Hatch legend: diagonal lines = particle board; layered lines = plywood; speckled = solid surface; grain = wood;
  dashed layers = MDF veneer; blank = melamine; speckled diagonal = stone; tight diagonal = metal; crosshatch = tack panel.
- Shop drawings legitimately add fillers, scribes and fit allowances at walls, so small width differences there may be
  intentional (12'-0" on the architect's elevation vs 11'-11 1/2" plus a 1/2" scribe on the shop drawing).
- CIM's redline sets are often AutoCAD plots with no text layer: the sheet number comes from the plot stamp
  (`...\M.01.dwg, <date>`), and reviewer comments are Bluebeam markups.

## Estimates (Innergy / Energy exports)

- The data is usually on a tab named like "Project Spreadsheet", with the header around row 13 under a title block.
- Columns: ROOM, ITEM TO BE PRICED (the item number, e.g. 201.01), DESCRIPTION (the product name), QTY, LENGTH (width),
  HEIGHT, DEPTH, FINISH ID, ARCH ELEV / ARCH PLAN / ARCH DETAIL (architect references), COMMENTS, prices.
- Lines with no item number whose description is a charge (freight, delivery, crating, tax, bond, permit, insurance,
  overhead, profit, markup, contingency, discount, escalation, general conditions, travel, totals) are not products and
  are left out of schedules and Microvellum files. A $0 line with an item number is a real product (owner-furnished,
  install only) and stays. A name with a product word ("Overhead cabinets", "Delivery counter") stays.
- Zero values ("0", "0.00", "0 / ea") and "?" mean "not given": leave the cell blank.

## Microvellum import

- Copy the column layout from a file Microvellum already imports (its header row): `estimate.py --template`.
- Columns are filled by name: Room / Room Number ← room; Product / Product Name / Description ← product; Item / Tag /
  Item Tag / Mark ← item number; Qty / Quantity; Width (or Length); Height; Depth; Material / Core; Finish / Color;
  Comments / Notes ← special conditions and architect references.
- Units: as written (3'-0"), decimal inches (36) or millimetres (914.4). Ask if not stated. 11'-11 1/2" = 143.5 in.

## Millwork sections to look at first

06 20 00 finish carpentry; 06 40 00 / 06 41 00 architectural woodwork and casework (06 41 16 plastic-laminate-faced
cabinets, 06 41 13 wood-veneer-faced); 06 42 00 paneling; 12 36 00 countertops (12 36 61 simulated stone / quartz,
12 36 40 stone, 12 36 53 laboratory); 12 35 00 specialty casework. Requirements for millwork also hide in Division 01
(submittals, mockups, closeout, warranties) and in Division 08 (door hardware) and 09 (finishes).
