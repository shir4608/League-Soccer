# Horizon Sculpt Foundation 0.5.7
Independent foundation; does not modify or replace Original Anatomy 0.5.6.1.
- Versioned art-direction schema, conservative starting values for Stylized Athletic Realism.
- Eight continuous source-space morph channels with symmetry and unchanged original vertices at zero.
- GLB baking utility adds sixteen signed blend shape targets without replacing original geometry, weights, skeleton, UV or animations.
- Godot DNA controller: validated numeric profiles, original/direction preset, bounded undo/redo, JSON save/load, before/after and blend-shape application.
- CI exercises all 256 range corners against the real source ASE, finite values, symmetry, exact original, boot preservation, and 35 mm safety budget.
Integration after native body is visually validated: bake targets from original_body.glb; copy art_direction.json to res://sculpt/; wire controller into mobile editor and preview. Existing Patch Manager stays in Original Anatomy; DNA profile ZIP adapter, UI, local brush, subdivision, hair fitting, normal morphs, and animation collision/foot checks are next steps, not claimed implemented. Initial ranges are design hypotheses. Position-only morphs can affect lighting; normals to be updated at integration. Four base body types remain planned; current source is male body only.
