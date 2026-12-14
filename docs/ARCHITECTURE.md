# Florp architecture — implementation audit

Updated 14 December 2026. This describes implemented behavior. Measured accuracy and production readiness are tracked as release gates.
The delivery contract is [the production POC plan](PRODUCTION_POC_PLAN.md), covering
[issue #1](https://github.com/BeBarefoot/Florp/issues/1).

## Current runtime and data flow

```mermaid
flowchart LR
  U[PNG / JPEG / WebP / first PDF page] --> B[Blueprint original + preview on disk]
  B --> W[Local extraction subprocess]
  W --> P[PlanModel v2 / PlanRevision]
  P --> E[SVG editor: shared nodes, walls, hosted openings]
  E --> P
  P --> S[SceneRevision: cameras, objects, style]
  P --> M[Shared wall pieces + room meshes]
  S --> M
  M --> C[Fixed camera: RGB preview / RGB24 depth / ID mask]
  C --> J[SceneRenderJob + captured inputs]
  J --> G[Local ComfyUI, Comfy Cloud or fal]
  G --> R[Design image / compare with capture]
```

Next.js 15 / React 19 serves the editor; React Three Fiber 9 / Three.js renders scenes.
FastAPI validates requests with Pydantic; SQLModel persists SQLite records; files
live on local disk. A POSIX workspace lock allows one API or offline backup operation
per SQLite database. `app.local_backup` snapshots the full DB/storage and restores
into a new directory with verified hashes and rebased paths. This is a local, single-user development architecture. It is
not a deployed multi-tenant service. Never expose its current API publicly as-is.

## Source of truth and boundaries

| Concern | Current implementation and contract |
|---|---|
| Phone walkthrough | `/phone` opens the library and tour. `/plan/[id]` handles geometry edits and calibration. The tour can route to a guided floor-zone and camera setup when there are no closed rooms. |
| User workspace | `/blueprint/[id]` re-exports `/plan/[id]`; both use `PlanEditor`. `/blueprint/[id]/legacy` remains separate. |
| Architecture | `app/plan_model.py`: PlanModel v2, image-space shared nodes, wall edges/thickness, wall-hosted openings, derived rooms, stairs, optional outline and room zones. |
| Metric scale | A confirmed reference derives meters per pixel. Without a reference the model clears metric scale. Heights/sills can still be editable assumptions; calibration does not verify architecture. |
| Geometry persistence | `PlanRevision` is append-only, unique per blueprint/revision; expected-revision conflicts return 409. `plan_api.py` validates, derives and stores models. |
| Extraction | `/blueprints/{bid}/plan/extract` invokes `workspace_worker.py` in an isolated subprocess with a 120-second budget. In the running app, a progress UUID selects the durable ExtractionJob path. A single consumer resumes unfinished jobs, checks expected revisions and commits completion with the plan. Requests without a progress ID remain synchronous. Default is local image evidence, structural runs, openings and reconstruction. Optional semantic configuration selects another path. YOLO/Yytsi comparison endpoints are separate research flows, not the default universal engine. |
| Optional fixtures | `fixture_detection.py` is the default local matcher; `FIXTURE_YOLO_WEIGHTS` selects `fixture_weights.py` with trusted local weights. Results require individual review; axis-aligned boxes do not establish orientation. |
| Scene persistence | `SceneRevision` references a plan revision and stores cameras, objects, style and dismissals separately from architectural geometry. Scene saves require calibration. Floor finish presets persist with SceneRevision. The preview and RGB capture use the selected floor color and roughness. |
| 3D | `lib/plan/mesh.ts`, `derive.ts` and `SceneMesh.tsx` derive wall chunks, joins, opening cuts and floors from the same PlanModel. Client edits, Python exports and derived geometry have separate implementations and require parity tests. |
| Furniture | `furnitureCatalog.ts` defines room groups and default sizes in metres. Scene revisions store product kinds, positions, rotations and dimensions. The live viewer and browser GLB export use the same models from `furnitureModels.ts`. Future manufacturer assets should use stable product IDs, metre units, a floor-centred origin and verified dimensions for fit checks. |
| Capture | `SceneMesh.tsx` uses the saved camera at a fixed 1024×768 frame. Outputs include RGB preview, packed RGB24 view-space millimetres and object/structural IDs. `depth.py` converts depth into provider control. Normals are not part of this capture contract. |
| Render jobs | `/blueprints/{bid}/renders` saves scene/plan references, prompt and captured inputs; request keys prevent duplicate requests for identical inputs. The web app sends `Prefer: respond-async`. With worker polling enabled, the API persists control images and returns 202 after moving the job to waiting. A single conditional claim moves it to submitting. Only waiting jobs can dispatch; submitting jobs without receipts require reconciliation. Direct clients without that preference or with the worker disabled submit inline. Backups disable pending submissions on restore. |
| Opening advice | Optional POST to `/blueprints/{bid}/plan/review-assistant` with consent, saved revision, proposed opening ID and observation. Only the opening kind and observation enter the configured chat provider request. The server checks the target before and after the call and returns an action from an allowlist. Only the ordinary editor can apply a decision. |
| Providers | `local_comfy.py` implements loopback ComfyUI SDXL/depth submission/history/results without cloud credentials. `comfy.py` implements Comfy Cloud v2 submission/polling; `providers.py` supplies fal. Server credentials, account credits and available models are required. Tests mock external services. Depth conditions images; it does not guarantee pixel-exact geometry. |
| Other models | Legacy `Layout`, `PlanGraphRevision`, `WorkspaceRevision`, training and deterministic-blueprint services coexist. They must not independently overwrite the homeowner PlanModel. Consolidation/migration is planned, not complete. |

For a local selected-object edit, the API resolves the object ID in the submitted scene revision, crops depth and RGB using the ID mask, and supplies both crops to ComfyUI. The poller composites the returned patch onto the original preview only where that object is visible.

## Verified evidence and limits

Automated tests cover synthetic geometry, extraction regressions and mocked providers. Held-out plan accuracy, physical-device performance and live provider output remain separate validation tasks.

The shared graph, derived rooms, revisions and render pipeline are implemented.
Do not describe them as absent. `PlanReview` stores append-only user acceptance
and reopening receipts bound to an immutable revision and model hash. The API
requires explicit topology/opening/scale checks, confirmed or assumed elevations,
and no detected blocking structural issues. New revisions start as draft. Plan
bundles, GLB exports and render manifests carry review metadata; draft previews
remain possible and are not described as verified. This is user review, not an
independent accuracy certification or evidence that the source was measured correctly.

## Required production changes

1. Keep PlanModel v2 as the homeowner authority. Treat other extraction schemas as
   adapters/proposals with explicit coordinate and provenance conversion.
2. Validate the revision-specific review policy against real plans and independent
   annotations; user acceptance, metric calibration and elevation assumptions remain distinct.
3. Persist upload identity/transforms and model/checkpoint/config provenance through
   extraction, correction, evaluation and export. Audit coverage end to end.
4. Extend local extraction/render jobs for multi-process workers with leases,
   restart reconciliation and provider idempotency. A database row alone does not
   make execution durable. Ambiguous paid submissions need reconciliation, not retries.
5. Before hosted access, add authentication, project authorization, secrets management,
   upload/resource limits, migrations, backup/restore, retention/deletion and telemetry.
   PostgreSQL/object storage are the intended hosted replacements for SQLite/disk;
   local single-user mode may retain its current storage.
6. Keep geometry locks as input/provenance invariants. Add output consistency checks
   and review; never advertise a generative provider as a geometry guarantee.

This direction is coherent for the POC. A framework rewrite or new model training
is not justified before measured failures identify a need. The roadmap specifies
how to prove or reject the current approach.
