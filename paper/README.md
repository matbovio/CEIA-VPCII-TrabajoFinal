# Paper IEEE

Informe del trabajo final en formato de conferencia IEEE (`IEEEtran`), en español, entre 4 y 6 páginas.

- `main.tex`: el paper. Cada sección tiene comentarios con **qué va**, **de dónde sale** y **en qué estado está**.
  Lo que falta aparece en rojo en el PDF (`\pendiente{...}` y `\pend` en las tablas).
- `referencias.bib`: bibliografía. Verificar cada entrada antes de entregar.
- `figuras/`: imágenes del paper (patentes propias o difuminadas).

## Cómo compilar

Con TeX Live instalado:

```bash
cd paper
latexmk
```

El PDF queda en `build/main.pdf` (fuera de git). En VS Code con LaTeX Workshop compila solo al guardar si se
abre la carpeta `paper/` (la configuración está en `paper/.vscode/settings.json`). También se puede subir la
carpeta a Overleaf tal cual.

Regla del repo: ningún número del paper se escribe a mano. Cada cifra sale de un CSV de resultados y el
comentario de la tabla dice cuál.
