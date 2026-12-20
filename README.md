# FreeCAD-Automatic-BOM
Macro for FreeCAD that automatically builds the bill of materials and fills the title block in TechDraw. Includes ready-made sheet templates (A0 to A4, with title blocks) and a BOM template. Public domain templates, LGPL macro.
Tested with FreeCAD 26.3.0 on Linux.

What it does
Bom_macro.py generates the bill of materials of a TechDraw drawing from the assembly placed on the page, with these columns: Item No., Qty., Description, Individual Dimensions (mm), Material, Weight per Unit (kg), Total Weight (kg).
It also fills in the title block fields: author, date, drawing number, scale, sheet number and total weight.
Fasteners (screws, nuts, washers, set screws, threaded rods) are grouped in a single row with their quantity, and the applicable standard is shown in the dimensions column.

What is in the Template folder
Bom_macro.py: the macro
Distinta00.FCStd: the bill of materials spreadsheet, sized to fit the title blocks (column headers are in Italian and can be changed)
Distinta00.csv: the same bill of materials as a CSV file, to edit the fields
A0_FC.svg, A1_FC.svg, A2_FC.svg, A3_FC.svg, A4_FC.svg, A4_FC_Vert.svg: sheet templates with title blocks
Cartiglio_FC.svg: the title block alone, to adapt with your own logo (e.g. with Inkscape)
LogoFreecad.png: the FreeCAD logo used in the title blocks
Automatic_BillofMaterial.pdf (English) and Distinta_automatica.pdf (Italian): the user guide
LICENSE.txt: the licenses of the package

Requirements
FreeCAD 26.3.0 (not tested on other versions)
Linux (not tested on Windows or macOS: the template path must be written in the format of your operating system)
An assembly created with the built-in Assembly workbench, with materials assigned to the parts
Your name set in FreeCAD: Edit > Preferences > General > Document > "Author Name"
Quick installation
Download this repository (Code > Download the latest zip from the Releases page) and unzip it. Keep the Template folder wherever you like.
Open Bom_macro.py with a text editor and set TEMPLATE_PATH to your folder, for example: TEMPLATE_PATH = "/home/username/Template/Distinta00.FCStd"
In FreeCAD open Macro > Macros..., click "Open Folder" next to the user macros location, and copy Bom_macro.py there.
Quick usage
Open the 3D model and assign the materials to the parts.
In the TechDraw workbench create a new page from one of the .svg templates and insert the views of the assembly.
Select a view in the drawing, then run Bom_macro.py from Macro > Macros...

The full step-by-step guide, with screenshots, is in Template/Automatic_BillofMaterial.pdf. The screenshots show the Italian interface.

License
The macro (Bom_macro.py) is distributed under the GNU LGPL 2.1 or later (LGPL-2.1-or-later), like FreeCAD.
Templates, title blocks, SVG sheets, bill of materials and instructions are dedicated to the public domain under CC0 1.0 Universal: you may copy, modify and distribute them, even commercially, without asking permission and without crediting the author.
Exception: the FreeCAD logo remains the property of FreeCAD and is distributed under its own license; it is not covered by the CC0 dedication.

Author: azzo69, 2026.

Feedback and suggestions are welcome.
