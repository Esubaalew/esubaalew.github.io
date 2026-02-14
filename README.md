# Esubalew Chekol - Portfolio

Personal portfolio website built with MkDocs Material.

## About

Software Engineer & MSc AI Student. Building systems that think, learn, and scale.

## Live Site

Visit: [https://esubalew.dev](https://esubalew.dev)

## Build

```bash
pip install -r requirements.txt
python build.py
```

Output is in `dist/`.

## Local preview

Serve the **built** site from `dist/` so routes like `/kidase` and `/kidase/kedase-hawaryat` work:

```bash
python scripts/serve.py
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000). Kidase list: [http://127.0.0.1:8000/kidase/](http://127.0.0.1:8000/kidase/)

## Deploy

The site automatically deploys to GitHub Pages via GitHub Actions on every push to `main`.

## License

Copyright © 2025 Esubalew Chekol

