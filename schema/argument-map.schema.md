# Argument map: JSON shape

This is the shape that `scripts/validate_map.py` checks and `scripts/build_argmap_dashboard.py` renders.
A file may hold either of two shapes.

## Shape 1: full run object

```json
{
  "hypothesis": "text of the hypothesis",
  "lenses": [ <lens object>, ... ],
  "map": <map object>
}
```

| Field | Type | Required | Meaning |
|---|---|---|---|
| `hypothesis` | string | no | Same text as `map.hypothesis`; used by the renderer only if the map has none |
| `lenses` | list of lens objects | no | Raw output of each lens; rendered as collapsible cards |
| `map` | map object | yes | The merged map |

A top-level object that has a `map` key is read as shape 1.

## Shape 2: bare map object

The map object on its own, without the lens outputs. The page then has no lens cards.

## The map object

| Field | Type | Required | Meaning |
|---|---|---|---|
| `hypothesis` | non-empty string | yes | The claim being mapped |
| `confidence_tier` | tier | yes | Where the idea stands, see "Tiers" |
| `confidence_rationale` | non-empty string | yes | Why this tier |
| `for_arguments` | list of argument objects | yes (may be empty) | Strongest arguments for |
| `against_arguments` | list of argument objects | yes (may be empty) | Strongest arguments against |
| `historical_analogs` | list of non-empty strings | yes (may be empty) | Precedents |
| `open_questions` | list of non-empty strings | yes (may be empty) | What is still unknown |
| `decisive_experiment` | object | yes | See below |
| `map_summary` | non-empty string | yes | Neutral two or three sentence read of the whole map, no yes/no |
| `verdict` | non-empty string | no | If present, a statement that there is no verdict |
| `pre_calibration_tier` | tier | only when `calibration.tier_changed` is true | Tier proposed by synthesis before the verifier |
| `calibration` | calibration object | no | Output of the verifier step |

### Argument object

| Field | Type | Required |
|---|---|---|
| `point` | non-empty string | yes |
| `quality` | `strong`, `moderate`, `weak` or `theoretical` | yes |
| `source_lens` | non-empty string | yes |

### `decisive_experiment`

| Field | Type | Required |
|---|---|---|
| `description` | non-empty string | yes |
| `why_decisive` | non-empty string | yes |
| `rough_cost` | non-empty string | no |

### Calibration object

| Field | Type | Required | Meaning |
|---|---|---|---|
| `claim_audits` | list of `{claim, support, note}` | yes (may be empty) | `support` is `supported`, `partial` or `unsupported`; `claim` and `note` are non-empty strings |
| `calibrated_tier` | tier | yes | Must equal the map's `confidence_tier` |
| `tier_changed` | boolean | yes | True when the verifier moved the tier |
| `calibration_rationale` | non-empty string | yes | Why this tier, from the evidence |
| `flags` | list of non-empty strings | yes (may be empty) | Unsupported claims, single-lens points, weak-evidence warnings |

## Lens object

| Field | Type | Required |
|---|---|---|
| `lens` | non-empty string | yes |
| `stance_summary` | non-empty string | yes |
| `points` | list of point objects | yes (may be empty) |
| `confidence_note` | non-empty string | yes |

Point object:

| Field | Type | Required |
|---|---|---|
| `claim` | non-empty string | yes |
| `direction` | `for`, `against` or `context` | yes |
| `evidence_quality` | `strong`, `moderate`, `weak`, `theoretical` or `none` | yes |
| `reasoning` | non-empty string | yes |

## Tiers

| Tier | Meaning |
|---|---|
| `established` | Well replicated |
| `emerging` | Some results, little data |
| `speculative` | A hypothesis with almost no data |
| `fringe` | Outside the current consensus |
| `insufficient` | Abstain: not enough evidence to place the idea on the scale |

The first four form a scale. `insufficient` is not a point on it.

## Rules the validator applies

- Enum values match exactly and are lower-case.
- Required strings must not be empty or whitespace only.
- Empty lists are valid.
- Extra keys are allowed and ignored.
- With `calibration` present, `confidence_tier` must equal `calibration.calibrated_tier`.
- With `calibration.tier_changed` true, `pre_calibration_tier` must be present.

The validator checks structure only. It can not tell whether a claim is true or whether a source exists.

A complete example: [`examples/demo-map.json`](../examples/demo-map.json).
