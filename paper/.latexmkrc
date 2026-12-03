# Permite compilar tipeando solo `latexmk` dentro de paper/.
# VS Code + LaTeX Workshop no necesita este archivo (ya pasa sus propios flags).
$pdf_mode = 1;
$pdflatex = 'pdflatex -synctex=1 -interaction=nonstopmode -file-line-error %O %S';
$out_dir  = 'build';
