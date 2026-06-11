# LlamaFactory Training Env Manifest Check

Generated date: 2026-05-05
Manifest: `environment-llamafactory-train.yml`
Status: `manifest_shape_passed`

## Checks

| Check | Value |
| --- | --- |
| `name` | `llamafactory-train` |
| `name_ok` | `True` |
| `python_specs` | `['python=3.11']` |
| `python_ok` | `True` |
| `has_pip` | `True` |
| `has_editable_llamafactory` | `True` |

## Pip Entries

- `-e ./repos/LlamaFactory`

## Claim Boundary

This validates manifest shape only; it does not create the environment or run training.
