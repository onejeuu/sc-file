# Add-ons

Optional tools that work with the files produced by `scfile`. They live outside
the core library and are versioned separately from the `scfile` releases, so
each add-on can evolve at its own pace.

| Add-on | Platform | Description |
| --- | --- | --- |
| [Autorig](blender/autorig) | Blender 4.0+ | Builds control rigs, IK chains and jiggle physics from imported model skeletons. |

## Installing an add-on

Each add-on folder is a self-contained package with its own README and install
instructions. For Blender add-ons, zip the folder so its `__init__.py` sits at
the archive root, then use `Edit > Preferences > Add-ons > Install from Disk`.

## Adding a new add-on

Create a directory per platform and add-on, for example
`addons/blender/<name>/`, include a README with installation instructions, and
add a row to the table above.
