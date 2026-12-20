# SolidProof

> *Engineering Trust Verification for AI-Generated SketchUp Models*

**AI is getting better at producing 3D models. Engineering needs to know whether those models can actually be trusted.**

When AI assists with bridges, steel structures, or complex assemblies in SketchUp, the greatest risk is not aesthetics — it is **plausible geometry with broken continuity**: parts that look closed individually yet separate across spans, pavement continuity mistaken for structural connection, or intentional expansion joints confused with missing links.

**SolidProof** (skill package: `sketchup-solid-workflow`) is a verification standard and read-only geometry toolkit for **AI engineering trust verification**. It brings disciplined engineering acceptance criteria into AI workflows so engineers can answer one essential question with evidence: **Can this AI-delivered model be trusted?**

## Core Principles

- **Verify geometry, not claims**: Conclusions rely on actual solid geometry and drawing evidence rather than AI summaries, screenshots, or isolated watertightness.
- **Separate defects from uncertainty**: Every interface is classified as pass, break, design clearance, or insufficient evidence. Missing inputs or model anomalies surface explicitly instead of turning into false greens.
- **Constrain AI reasoning order**: Expected structural roles and verification routes are defined from drawings *before* measurements are inspected, preventing spatial coincidences from being retrofitted as intent.
- **Read-only and auditable**: Runs without launching SketchUp, never modifies the source `.skp` file, and binds reports to the model checksum for independent review.

## When to Use It

- Auditing SketchUp engineering models generated, refined, or assembled by AI agents
- Reviewing critical continuities across spans, bearings, transition pieces, and expansion joints
- Establishing an auditable geometric baseline before handover or downstream engineering work

## Quick Start

### Use as an AI Skill
Place the `sketchup-solid-workflow` folder inside your project's `.agents/skills/` directory (or your global skills directory), then invoke it in a new session:

```text
使用 $sketchup-solid-workflow 只读核查模型接续，按构件和位置报告接口实测值、路径结论及未核项。
```

### Runtime & Docs
Built on **Python 3.13**, `numpy`, and `manifold3d`. Supports offline mesh verification as well as direct, read-only `.skp` reading via the local SketchUp C API on 64-bit Windows. See:

- [`SKILL.md`](SKILL.md) — Workflow discipline and acceptance criteria
- [`references/routes.md`](references/routes.md) — Setup, `.skp` reading, and route verification guide
- [`references/inspection.md`](references/inspection.md) — Solid and joint inspection methods
- [`README.md`](README.md) — 中文说明

## Scope & Limitations

SolidProof focuses strictly on **geometric trust verification** for AI-produced models. It does not modify source models and does not replace structural load analysis or professional engineering sign-off.

## License

MIT License
