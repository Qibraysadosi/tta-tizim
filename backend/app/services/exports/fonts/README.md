Golos Text (SIL Open Font License 1.1, see OFL.txt): the font of the panel, here as static files for the PDF reports.
Made with fontTools from the four variable woff2 subsets in `frontend/node_modules/@fontsource-variable/golos-text/files`, version 5.3.1:
`instantiateVariableFont` (weight 400 and 600), `Subsetter` (Latin, Cyrillic with ў қ ғ ҳ, punctuation, arrows, currency signs;
no layout tables or hinting), `Merger`. The digits got equal widths (`one.tf`, `four.tf`, `seven.tf`, the others centred), because
reportlab cannot switch on the font's own `tnum` feature. For a new character add it to the subset and build both files again.
