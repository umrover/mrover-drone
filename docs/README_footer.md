## Documentation

Detailed installation guides, simulation setup, and field operations guides are documented in the Mrover Astro Starlight docs.

## Quick start

```bash
./setup.sh
./build.sh
./scripts/symlink_world.sh mdrs_terrain
```

## Contributing

1. Branch off `main` and make your changes.
2. Run `./build.sh` and `./style.sh --fix` before pushing
3. If you add a new package or key scripts, add a short description for them in `scripts/update_readme.sh` (github actions will automatically update the `README.md`)
